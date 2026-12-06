"""Impide abrir el programa dos veces a la vez sobre la misma base de datos.

Con dos ventanas abiertas cada una ve los datos como estaban al cargarlos, y se puede
facturar dos veces el mismo trabajo. Por eso, al arrancar, el programa bloquea un
fichero junto a la base de datos (``taller.db.lock``) y lo mantiene bloqueado
mientras está abierto. Si otra copia intenta arrancar y el fichero ya está
bloqueado, se avisa y no se abre.

El bloqueo lo gestiona el sistema operativo: si el programa se cierra de golpe (se
cuelga, se apaga el equipo...) el bloqueo desaparece solo y se puede volver a abrir
con normalidad. No hay que borrar nada a mano.

Funciona también si la carpeta de datos está en una unidad de red compartida: el
segundo equipo verá el aviso con el nombre del equipo que lo tiene abierto.
"""
from __future__ import annotations

import datetime as _dt
import errno
import logging
import os
import socket
import time
from pathlib import Path

logger = logging.getLogger(__name__)

# En Windows el bloqueo se pone sobre un byte lejos del principio del fichero: un
# byte bloqueado no se puede leer desde otro proceso, y así el texto informativo
# (equipo y hora de apertura), que va al principio, sigue siendo legible.
_POSICION_BLOQUEO = 1 << 20
_BYTES_INFO = 4096

# Errores que significan "otro proceso ya lo tiene bloqueado". Cualquier otro error
# (sistema de ficheros sin soporte de bloqueos, carpeta sin permisos...) no debe
# impedir trabajar: se registra y el programa se abre igualmente.
_ERRNO_OCUPADO = {errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK,
                  getattr(errno, "EDEADLOCK", errno.EDEADLK), errno.EDEADLK}

_fd_retenido: int | None = None


def ruta_bloqueo(ruta_db: Path) -> Path:
    """Fichero de bloqueo de una base de datos concreta (va a su lado)."""
    ruta_db = Path(ruta_db)
    return ruta_db.with_name(ruta_db.name + ".lock")


def _bloquear_fd(fd: int) -> None:
    """Bloquea sin esperar; lanza OSError si otro proceso ya lo tiene."""
    if os.name == "nt":
        import msvcrt
        os.lseek(fd, _POSICION_BLOQUEO, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _desbloquear_fd(fd: int) -> None:
    if os.name == "nt":
        import msvcrt
        os.lseek(fd, _POSICION_BLOQUEO, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_UN)


def _intentar(ruta: Path) -> bool | None:
    """True si se consigue el bloqueo, False si otra copia lo tiene, None si el
    bloqueo no se puede usar en esta carpeta (se deja abrir el programa)."""
    global _fd_retenido
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        # os.open crea el descriptor no heredable: un reinicio con os.execv (el del
        # actualizador, en Linux) lo cierra y suelta el bloqueo para la copia nueva.
        fd = os.open(ruta, os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o644)
    except OSError:
        logger.warning("No se puede crear el fichero de bloqueo %s", ruta, exc_info=True)
        return None
    try:
        _bloquear_fd(fd)
    except OSError as e:
        os.close(fd)
        if e.errno in _ERRNO_OCUPADO:
            return False
        logger.warning("No se puede bloquear %s; se abre sin control de instancia "
                       "única", ruta, exc_info=True)
        return None

    info = (f"{socket.gethostname()}\n{os.getpid()}\n"
            f"{_dt.datetime.now().isoformat(timespec='seconds')}\n")
    try:
        os.ftruncate(fd, 0)
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, info.encode("utf-8"))
    except OSError:
        pass  # la información es solo para el aviso; el bloqueo ya está puesto
    _fd_retenido = fd
    return True


def bloquear(ruta: Path, espera: float = 0.0) -> bool:
    """Intenta quedarse con el bloqueo; devuelve False si hay otra copia abierta.

    ``espera`` (segundos) reintenta durante ese tiempo antes de rendirse: cubre el
    reinicio tras una actualización, en el que la copia vieja tarda un instante en
    terminar de cerrarse.

    El bloqueo se mantiene hasta llamar a :func:`liberar` o hasta que el proceso
    termine (de la forma que sea).
    """
    if _fd_retenido is not None:
        return True
    limite = time.monotonic() + max(0.0, espera)
    while True:
        if _intentar(Path(ruta)) is not False:
            return True
        if time.monotonic() >= limite:
            return False
        time.sleep(0.2)


def liberar() -> None:
    """Suelta el bloqueo (por ejemplo, justo antes de reiniciar tras actualizar)."""
    global _fd_retenido
    fd, _fd_retenido = _fd_retenido, None
    if fd is None:
        return
    try:
        _desbloquear_fd(fd)
    except OSError:
        pass
    try:
        os.close(fd)
    except OSError:
        pass


def info_ocupante(ruta: Path) -> dict | None:
    """Equipo, PID y hora de apertura de la copia que tiene el bloqueo, si se sabe."""
    try:
        with open(ruta, "rb", buffering=0) as f:
            texto = f.read(_BYTES_INFO).decode("utf-8", "replace")
    except OSError:
        return None
    partes = texto.splitlines()
    if len(partes) < 3:
        return None
    try:
        desde = _dt.datetime.fromisoformat(partes[2].strip())
    except ValueError:
        desde = None
    return {"equipo": partes[0].strip(), "pid": partes[1].strip(), "desde": desde}


def mensaje_ocupado(ruta: Path, nombre_app: str) -> str:
    """Texto del aviso que ve quien intenta abrir una segunda copia."""
    info = info_ocupante(ruta)
    donde = "en este equipo"
    if info and info["equipo"] and info["equipo"].lower() != socket.gethostname().lower():
        donde = f"en el equipo «{info['equipo']}»"
    cuando = ""
    if info and info["desde"]:
        d = info["desde"]
        if d.date() == _dt.date.today():
            cuando = f" desde las {d:%H:%M}"
        else:
            cuando = f" desde el {d:%d/%m/%Y} a las {d:%H:%M}"
    return (
        f"{nombre_app} ya está abierto {donde}{cuando}.\n\n"
        "No se puede abrir dos veces a la vez: con dos ventanas se podría facturar "
        "dos veces el mismo trabajo.\n\n"
        "Busca la ventana que ya está abierta en la barra de tareas. Si de verdad no "
        "hay ninguna, espera unos segundos y vuelve a intentarlo."
    )

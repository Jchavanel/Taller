"""Prueba de humo sin interfaz gráfica: crea datos, calcula totales y genera un PDF."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

tmp = Path(tempfile.mkdtemp())
os.environ["TALLER_DATA_DIR"] = str(tmp)
os.environ["TALLER_DB"] = str(tmp / "test.db")

from taller import domain  # noqa: E402
from taller.database import Database  # noqa: E402
from taller.pdf_export import (  # noqa: E402
    generar_ficha_cliente,
    generar_historial_vehiculo,
    generar_pdf,
)
from taller.repository import Repository  # noqa: E402


def test_totales_agrupa_por_iva():
    lineas = [
        domain.LineaCalc(cantidad=2, precio=100, iva_pct=21),
        domain.LineaCalc(cantidad=1, precio=50, iva_pct=10),
        domain.LineaCalc(cantidad=1, precio=100, descuento_pct=10, iva_pct=21),
    ]
    t = domain.calcular_totales(lineas)
    assert t.base == 340.0            # 200 + 50 + 90
    assert t.desglose[21.0] == (290.0, 60.9)
    assert t.desglose[10.0] == (50.0, 5.0)
    assert t.cuota_iva == 65.9
    assert t.total == 405.9


def test_redondeo_decimal():
    # 105.50 al 21 % = 22.155 -> con redondeo comercial (mitad arriba) = 22.16
    lc = [domain.LineaCalc(cantidad=1.5, precio=40, iva_pct=21),
          domain.LineaCalc(cantidad=1, precio=45.5, iva_pct=21)]
    t = domain.calcular_totales(lc)
    assert t.base == 105.5
    assert t.cuota_iva == 22.16          # antes daba 22.15 con float
    assert t.total == 127.66
    # el anticipo siempre suma el total exacto
    a, p = domain.importe_anticipo(267.51, 50)
    assert a + p == 267.51


def test_cambio_de_anio_renumera():
    db = Database()
    repo = Repository(db)
    cid = repo.save_cliente({"nombre": "Año SL"})
    pid = repo.crear_documento({"tipo": domain.PRESUPUESTO, "fecha": "2026-06-01",
                                "cliente_id": cid},
                               [{"descripcion": "x", "cantidad": 1, "precio": 10, "iva_pct": 7}])
    assert repo.get_documento(pid)["numero"].startswith("PRE-2026-")
    repo.actualizar_documento(pid, {"tipo": domain.PRESUPUESTO, "fecha": "2027-01-10",
                                    "cliente_id": cid, "estado": "abierto"},
                              [{"descripcion": "x", "cantidad": 1, "precio": 10, "iva_pct": 7}])
    assert repo.get_documento(pid)["numero"].startswith("PRE-2027-")
    assert repo.get_documento(pid)["anio"] == 2027

    # una factura NO cambia de año
    fid = repo.crear_documento({"tipo": domain.FACTURA, "fecha": "2026-06-01",
                                "cliente_id": cid},
                               [{"descripcion": "x", "cantidad": 1, "precio": 10, "iva_pct": 7}])
    repo.actualizar_documento(fid, {"tipo": domain.FACTURA, "fecha": "2027-03-01",
                                    "cliente_id": cid, "estado": "abierto"},
                              [{"descripcion": "x", "cantidad": 1, "precio": 10, "iva_pct": 7}])
    assert repo.get_documento(fid)["anio"] == 2026
    assert repo.get_documento(fid)["fecha"].startswith("2026")


def test_pdf_escapa_texto_del_usuario():
    try:
        import pymupdf
    except ImportError:
        return
    db = Database()
    repo = Repository(db)
    cid = repo.save_cliente({"nombre": 'Talleres <A&B> "Motor"'})
    vid = repo.save_vehiculo({"cliente_id": cid, "matricula": "1<2>3", "marca": "A & B"})
    did = repo.crear_documento(
        {"tipo": domain.PRESUPUESTO, "cliente_id": cid, "vehiculo_id": vid,
         "observaciones": "Revisar <EGR> & filtro"},
        [{"descripcion": "Tornillo M6 < M8 & tuerca <b>reforzada</b>", "cantidad": 1,
          "precio": 10, "iva_pct": 7}])
    pdf = generar_pdf(repo.get_documento(did), repo.get_lineas(did), repo.get_cliente(cid),
                      repo.get_vehiculo(vid), repo.get_empresa(), destino=tmp / "esc.pdf")
    texto = " ".join(pymupdf.open(str(pdf))[0].get_text().split())
    assert "Tornillo M6 < M8 & tuerca <b>reforzada</b>" in texto  # literal, no interpretado
    assert "A & B" in texto


def test_totales_descuento_general():
    lineas = [domain.LineaCalc(cantidad=1, precio=1000, iva_pct=21)]
    t = domain.calcular_totales(lineas, descuento_general_pct=10)
    assert t.base == 900.0
    assert t.cuota_iva == 189.0
    assert t.total == 1089.0


def test_flujo_completo_y_pdf():
    db = Database()
    repo = Repository(db)
    repo.save_empresa({
        "nombre": "Taller Pruebas SL", "nif": "B00000000", "direccion": "C/ Falsa 1",
        "cp": "28001", "poblacion": "Madrid", "provincia": "Madrid",
        "telefono": "600000000", "email": "taller@ejemplo.es", "iban": "ES00 0000",
        "iva_defecto": 21.0, "logo_path": "", "pie_documento": "Gracias por su confianza",
    })
    cid = repo.save_cliente({"nombre": "Juan Pérez", "nif": "12345678Z",
                             "telefono": "611223344", "poblacion": "Getafe"})
    vid = repo.save_vehiculo({"cliente_id": cid, "matricula": "1234ABC",
                              "marca": "Seat", "modelo": "León", "kms": 90000})

    lineas = [
        {"tipo": "mano_obra", "descripcion": "Cambio de aceite y filtros",
         "cantidad": 1.5, "precio": 40, "iva_pct": 21},
        {"tipo": "material", "descripcion": "Aceite 5W30 (5L)",
         "cantidad": 1, "precio": 45.5, "iva_pct": 21},
    ]
    pre_id = repo.crear_documento(
        {"tipo": domain.PRESUPUESTO, "cliente_id": cid, "vehiculo_id": vid, "kms": 90000},
        lineas,
    )
    doc = repo.get_documento(pre_id)
    assert doc["numero"].startswith("PRE-")
    assert doc["total"] == round((60 + 45.5) * 1.21, 2)

    ot_id = repo.convertir_documento(pre_id, domain.ORDEN)
    assert repo.get_documento(ot_id)["numero"].startswith("OT-")
    assert repo.get_documento(pre_id)["estado"] == "aprobado"

    alb_id = repo.convertir_documento(ot_id, domain.ALBARAN)
    fac_id = repo.convertir_documento(alb_id, domain.FACTURA)
    fac = repo.get_documento(fac_id)
    assert fac["numero"].startswith("FAC-")

    # numeración correlativa
    fac2_id = repo.crear_documento({"tipo": domain.FACTURA, "cliente_id": cid},
                                   [{"descripcion": "Diagnóstico", "cantidad": 1,
                                     "precio": 30, "iva_pct": 21}])
    assert repo.get_documento(fac2_id)["secuencia"] == fac["secuencia"] + 1

    salida = generar_pdf(
        fac, repo.get_lineas(fac_id), repo.get_cliente(cid),
        repo.get_vehiculo(vid), repo.get_empresa(), destino=tmp / "factura.pdf",
    )
    assert salida.is_file() and salida.stat().st_size > 1000


def test_cliente_con_vehiculos_y_ficha():
    db = Database()
    repo = Repository(db)
    empresa = repo.get_empresa()
    cid = repo.guardar_cliente_con_vehiculos(
        {"nombre": "María López", "nif": "99999999R", "telefono": "600111222"},
        [
            {"matricula": "1111AAA", "marca": "Seat", "modelo": "Ibiza", "kms": 80000},
            {"matricula": "2222BBB", "marca": "Ford", "modelo": "Focus", "kms": 40000},
        ],
    )
    vehiculos = repo.list_vehiculos(cliente_id=cid)
    assert {v["matricula"] for v in vehiculos} == {"1111AAA", "2222BBB"}

    # editar: quitar el primero, añadir uno nuevo, cambiar kms del que queda
    quedan = [dict(v) for v in vehiculos if v["matricula"] == "2222BBB"]
    quedan[0]["kms"] = 45000
    quedan.append({"matricula": "3333CCC", "marca": "Kia", "modelo": "Ceed", "kms": 5000})
    borrar = [v["id"] for v in vehiculos if v["matricula"] == "1111AAA"]
    repo.guardar_cliente_con_vehiculos({"id": cid, "nombre": "María López"}, quedan, borrar)

    vehiculos2 = repo.list_vehiculos(cliente_id=cid)
    assert {v["matricula"] for v in vehiculos2} == {"2222BBB", "3333CCC"}
    assert next(v["kms"] for v in vehiculos2 if v["matricula"] == "2222BBB") == 45000

    salida = generar_ficha_cliente(repo.get_cliente(cid), vehiculos2, empresa,
                                   destino=tmp / "ficha.pdf")
    assert salida.is_file() and salida.stat().st_size > 1000


def test_formato_taller_igic_y_anticipo():
    from taller.seed import precargar_taller

    db = Database()
    repo = Repository(db)
    precargar_taller(repo)
    e = repo.get_empresa()
    assert e["nombre"] == "Taller Europa Jor S.L."
    assert e["impuesto_nombre"] == "IGIC"
    assert e["anticipo_pct"] == 50.0
    assert e["cond_presupuesto"] and "50 %" in e["cond_presupuesto"]

    cid = repo.save_cliente({"nombre": "Cliente IGIC"})
    vid = repo.save_vehiculo({"cliente_id": cid, "matricula": "0000AAA", "marca": "Opel"})
    pid = repo.crear_documento(
        {"tipo": domain.PRESUPUESTO, "cliente_id": cid, "vehiculo_id": vid,
         "validez_dias": 15, "fecha_entrada": "2026-08-28"},
        [{"descripcion": "Embrague", "cantidad": 1, "precio": 500, "iva_pct": 7}],
    )
    doc = repo.get_documento(pid)
    assert doc["validez_dias"] == 15 and doc["fecha_entrada"] == "2026-08-28"

    ant, pend = domain.importe_anticipo(doc["total"], 50)
    assert ant + pend == doc["total"]

    salida = generar_pdf(doc, repo.get_lineas(pid), repo.get_cliente(cid),
                         repo.get_vehiculo(vid), repo.get_empresa(), destino=tmp / "fmt.pdf")
    assert salida.is_file() and salida.stat().st_size > 2000
    try:
        import pymupdf
    except ImportError:
        print("  (pymupdf no instalado: se omite la comprobación del texto del PDF)")
        return
    texto = " ".join(pymupdf.open(str(salida))[0].get_text().split())
    assert "IGIC 7 %" in texto
    assert "ANTICIPO 50 %" in texto and "PENDIENTE" in texto
    assert "50 % DE ANTICIPO" in texto
    assert "IBAN ES59 0182 5046 4602 0162 1452" in texto
    assert "CLIENTE - Conforme y autorizado" in texto
    assert "FORMA DE PAGO" in texto

    # la factura no lleva anticipo ni firmas
    facid = repo.crear_documento({"tipo": domain.FACTURA, "cliente_id": cid,
                                  "vehiculo_id": vid},
                                 [{"descripcion": "x", "cantidad": 1, "precio": 10,
                                   "iva_pct": 7}])
    fac_pdf = generar_pdf(repo.get_documento(facid), repo.get_lineas(facid),
                          repo.get_cliente(cid), repo.get_vehiculo(vid),
                          repo.get_empresa(), destino=tmp / "fac.pdf")
    ftxt = " ".join(pymupdf.open(str(fac_pdf))[0].get_text().split())
    assert "ANTICIPO" not in ftxt and "Firma:" not in ftxt
    assert "TOTAL FACTURA" in ftxt
    # el IBAN también va en la factura (cuenta corriente para pagar por transferencia)
    assert "IBAN ES59 0182 5046 4602 0162 1452" in ftxt


def test_aplicar_impuesto_a_articulos():
    from taller.seed import cargar_articulos_ejemplo

    db = Database()
    repo = Repository(db)
    base = {"nombre": "T", "nif": "", "direccion": "", "cp": "", "poblacion": "",
            "provincia": "", "telefono": "", "email": "", "iban": "", "logo_path": "",
            "pie_documento": ""}
    # simula el caso del usuario: artículos cargados con IVA 21 antiguo
    repo.save_empresa({**base, "impuesto_nombre": "IVA", "iva_defecto": 21.0})
    cargar_articulos_ejemplo(repo)
    arts = repo.list_articulos(solo_activos=False)
    assert arts and all(a["iva_pct"] == 21.0 for a in arts)

    repo.save_empresa({**base, "impuesto_nombre": "IGIC", "iva_defecto": 7.0})
    assert repo.contar_articulos_con_iva_distinto(7.0) == len(arts)
    cambiados = repo.aplicar_impuesto_a_articulos(7.0)
    assert cambiados == len(arts)
    assert all(a["iva_pct"] == 7.0 for a in repo.list_articulos(solo_activos=False))
    assert repo.contar_articulos_con_iva_distinto(7.0) == 0
    # ejecutar de nuevo no cambia nada
    assert repo.aplicar_impuesto_a_articulos(7.0) == 0


def test_correo_plantillas_y_mensaje():
    from taller import email_envio as mail

    # ofuscación reversible
    assert mail.desofuscar(mail.ofuscar("secreta123")) == "secreta123"
    assert mail.ofuscar("") == ""
    assert not mail.ofuscar("x").startswith("b64:b64:")  # no doble prefijo
    assert mail.ofuscar(mail.ofuscar("x")) == mail.ofuscar("x")

    db = Database()
    repo = Repository(db)
    repo.save_empresa({
        "nombre": "Taller X", "telefono": "600", "nif": "", "direccion": "", "cp": "",
        "poblacion": "", "provincia": "", "email": "", "iban": "", "iva_defecto": 7.0,
        "logo_path": "", "pie_documento": "",
        "smtp_host": "smtp.example.com", "smtp_port": 587, "smtp_seguridad": "starttls",
        "smtp_usuario": "taller@example.com", "smtp_password": mail.ofuscar("pw"),
        "smtp_remitente": "taller@example.com",
        "email_asunto": "{tipo} {numero}", "email_cuerpo": "Hola {cliente}, adjunto {numero}.",
    })
    cfg = mail.ConfigCorreo.desde_empresa(repo.get_empresa())
    assert cfg.configurado
    assert cfg.password == "pw"

    cid = repo.save_cliente({"nombre": "Ana", "email": "ana@correo.es"})
    vid = repo.save_vehiculo({"cliente_id": cid, "matricula": "1234ABC"})
    did = repo.crear_documento(
        {"tipo": domain.PRESUPUESTO, "cliente_id": cid, "vehiculo_id": vid},
        [{"descripcion": "x", "cantidad": 1, "precio": 100, "iva_pct": 7}])
    doc = repo.get_documento(did)
    ctx = mail.contexto_documento(doc, repo.get_cliente(cid), repo.get_vehiculo(vid),
                                  repo.get_empresa())
    asunto = mail.aplicar_plantilla(cfg.asunto, ctx)
    cuerpo = mail.aplicar_plantilla(cfg.cuerpo, ctx)
    assert asunto == f"Presupuesto {doc['numero']}"
    assert "Hola Ana" in cuerpo and doc["numero"] in cuerpo

    pdf = generar_pdf(doc, repo.get_lineas(did), repo.get_cliente(cid),
                      repo.get_vehiculo(vid), repo.get_empresa(), destino=tmp / "corr.pdf")
    msg = mail.construir_mensaje(cfg, ["ana@correo.es"], asunto, cuerpo, [pdf])
    assert msg["To"] == "ana@correo.es"
    assert msg["Subject"] == asunto
    adjuntos = [p for p in msg.iter_attachments()]
    assert len(adjuntos) == 1
    assert adjuntos[0].get_filename() == "corr.pdf"
    assert adjuntos[0].get_content_type() == "application/pdf"

    # plantilla con marcador inexistente -> se deja tal cual, sin reventar
    assert mail.aplicar_plantilla("hola {desconocido}", ctx) == "hola {desconocido}"


def test_documentos_en_curso_y_calendario():
    db = Database()
    repo = Repository(db)
    cid = repo.save_cliente({"nombre": "Curso SL"})
    vid = repo.save_vehiculo({"cliente_id": cid, "matricula": "5555EEE"})
    lin = [{"descripcion": "x", "cantidad": 1, "precio": 100, "iva_pct": 7}]

    p1 = repo.crear_documento({"tipo": domain.PRESUPUESTO, "cliente_id": cid,
                               "vehiculo_id": vid, "fecha": "2026-05-10"}, lin)
    p2 = repo.crear_documento({"tipo": domain.PRESUPUESTO, "cliente_id": cid,
                               "vehiculo_id": vid, "fecha": "2026-05-10"}, lin)
    # p2 -> orden -> albarán -> factura  (deja de estar "en curso")
    o2 = repo.convertir_documento(p2, domain.ORDEN)
    a2 = repo.convertir_documento(o2, domain.ALBARAN)
    f2 = repo.convertir_documento(a2, domain.FACTURA)

    en_curso = repo.list_documentos(en_curso=True)
    nums = {d["numero"] for d in en_curso}
    # p1 (presupuesto abierto) sí; p2 (aprobado) no; o2 (finalizado) no; a2/f2 no
    assert repo.get_documento(p1)["numero"] in nums
    assert repo.get_documento(p2)["numero"] not in nums
    assert repo.get_documento(o2)["numero"] not in nums
    assert all(d["tipo"] in ("presupuesto", "orden") for d in en_curso)

    # una orden nueva sin terminar SÍ aparece
    o3 = repo.crear_documento({"tipo": domain.ORDEN, "cliente_id": cid,
                               "vehiculo_id": vid}, lin)
    assert repo.get_documento(o3)["numero"] in {d["numero"] for d in
                                               repo.list_documentos(en_curso=True)}

    # calendario: los convertidos toman la fecha de hoy, no la del original
    deldia = repo.documentos_de_fecha("2026-05-10")
    assert len(deldia) == 2  # p1 y p2
    marcas = repo.fechas_con_documentos(2026, 5)
    assert "2026-05-10" in marcas and marcas["2026-05-10"]["n"] == 2
    # la factura f2 está en la fecha de hoy
    import datetime
    hoy = datetime.date.today().isoformat()
    hoy_docs = {d["numero"] for d in repo.documentos_de_fecha(hoy)}
    assert repo.get_documento(f2)["numero"] in hoy_docs


def test_borrado_seguro_y_anulacion():
    db = Database()
    repo = Repository(db)
    cid = repo.save_cliente({"nombre": "Seguro SL"})
    vid = repo.save_vehiculo({"cliente_id": cid, "matricula": "9999XXX"})
    lin = [{"descripcion": "x", "cantidad": 1, "precio": 100, "iva_pct": 7}]

    # borrar un presupuesto YA convertido no debe fallar (referencia origen_id)
    pid = repo.crear_documento({"tipo": domain.PRESUPUESTO, "cliente_id": cid,
                                "vehiculo_id": vid}, lin)
    oid = repo.convertir_documento(pid, domain.ORDEN)
    repo.delete_documento(pid)  # antes lanzaba IntegrityError
    assert repo.get_documento(pid) is None
    assert repo.get_documento(oid) is not None
    assert repo.get_documento(oid)["origen_id"] is None  # se limpió la referencia

    # una factura NO se borra
    fid = repo.crear_documento({"tipo": domain.FACTURA, "cliente_id": cid,
                                "vehiculo_id": vid}, lin)
    numero_fac = repo.get_documento(fid)["numero"]
    try:
        repo.delete_documento(fid)
        raise AssertionError("debería haber impedido borrar la factura")
    except ValueError:
        pass
    assert repo.get_documento(fid) is not None

    # anular conserva el documento y su número
    repo.anular_documento(fid, "error en importe")
    anulada = repo.get_documento(fid)
    assert anulada["estado"] == "anulado"
    assert anulada["numero"] == numero_fac
    assert "ANULADO" in anulada["observaciones"] and "error en importe" in anulada["observaciones"]
    assert repo.documento_bloqueado(anulada) is True

    # el número de la siguiente factura NO reutiliza el de la anulada
    fid2 = repo.crear_documento({"tipo": domain.FACTURA, "cliente_id": cid}, lin)
    assert repo.get_documento(fid2)["secuencia"] == anulada["secuencia"] + 1

    # el PDF de una factura anulada se genera y lleva la marca
    pdf = generar_pdf(anulada, repo.get_lineas(fid), repo.get_cliente(cid),
                      repo.get_vehiculo(vid), repo.get_empresa(), destino=tmp / "anul.pdf")
    assert pdf.is_file() and pdf.stat().st_size > 2000


def test_copias_de_seguridad():
    # DB aislada para este test (restaurar necesita cerrar todas las conexiones)
    sub = Path(tempfile.mkdtemp())
    os.environ["TALLER_DATA_DIR"] = str(sub)
    os.environ["TALLER_DB"] = str(sub / "test.db")
    try:
        from taller import backup

        db = Database()
        Repository(db).save_cliente({"nombre": "Con copia"})
        c1 = backup.hacer_copia(db, forzar=True)
        assert c1 and c1.is_file() and c1.stat().st_size > 0
        assert backup.hacer_copia(db, forzar=False) is None  # ya hay copia de hoy
        c2 = backup.hacer_copia(db, forzar=True)
        assert c2 and c2 != c1
        assert len(backup.listar_copias()) >= 2

        # --- copia en carpeta externa (USB) ---
        repo = Repository(db)
        externa = Path(tempfile.mkdtemp())
        backup.set_carpeta_externa(repo, externa)
        assert backup.carpeta_externa(repo) == externa
        c3 = backup.hacer_copia(db, forzar=True)
        ok, msg = backup.replicar_externa(c3, repo)
        assert ok, msg
        assert (externa / "taller-copias" / c3.name).is_file()

        # carpeta externa no disponible -> no rompe, avisa
        backup.set_carpeta_externa(repo, externa / "no-existe-pendrive")
        ok2, msg2 = backup.replicar_externa(c3, repo)
        assert not ok2 and "disponible" in msg2
        backup.set_carpeta_externa(repo, None)

        # exportar copia puntual a una ruta cualquiera
        suelto = Path(tempfile.mkdtemp()) / "copia-manual.db"
        p = backup.exportar_copia(suelto, db)
        assert p.is_file() and p.stat().st_size > 0

        Repository(db).save_cliente({"nombre": "Añadido después"})
        n_antes = Repository(db).estadisticas()["clientes"]
        backup.restaurar(c1, db)  # cierra db
        db2 = Database()
        assert Repository(db2).estadisticas()["clientes"] == n_antes - 1
        db2.close()
    finally:
        os.environ["TALLER_DATA_DIR"] = str(tmp)
        os.environ["TALLER_DB"] = str(tmp / "test.db")


def test_historial_vehiculo():
    db = Database()
    repo = Repository(db)
    cid = repo.save_cliente({"nombre": "Historial SL"})
    vid = repo.save_vehiculo({"cliente_id": cid, "matricula": "7777ZZZ",
                              "marca": "VW", "modelo": "Golf", "kms": 120000})

    # Orden de trabajo -> aparece en el historial automáticamente
    ot = repo.crear_documento(
        {"tipo": domain.ORDEN, "cliente_id": cid, "vehiculo_id": vid, "kms": 120000},
        [{"descripcion": "Cambio de embrague", "cantidad": 1, "precio": 600, "iva_pct": 21}],
    )
    hist = repo.historial_vehiculo(vid)
    assert len(hist) == 1
    assert hist[0]["origen"] == "documento"
    assert "Cambio de embrague" in hist[0]["detalle"]

    # Intervención manual con próxima revisión
    iid = repo.save_intervencion({
        "vehiculo_id": vid, "fecha": "2026-01-15", "kms": 118000, "tipo": "mantenimiento",
        "titulo": "Revisión de 118.000 km", "detalle": "Aceite, filtros, frenos revisados",
        "prox_fecha": "2027-01-15", "prox_kms": 133000,
    })
    hist = repo.historial_vehiculo(vid)
    assert len(hist) == 2
    assert hist[0]["fecha"] >= hist[1]["fecha"]  # orden descendente

    prox = repo.proxima_revision(vid)
    assert prox["prox_kms"] == 133000

    # Prefill desde documento
    datos = repo.intervencion_desde_documento(ot)
    assert datos["vehiculo_id"] == vid
    assert "Cambio de embrague" in datos["detalle"]
    repo.save_intervencion(datos)
    hist = repo.historial_vehiculo(vid)
    # la OT ya está representada por su intervención vinculada -> no se duplica
    assert sum(1 for e in hist if e["origen"] == "documento" and e["id"] == ot) == 0

    repo.delete_intervencion(iid)
    # queda solo la intervención derivada de la OT (la OT sigue sin duplicarse)
    hist = repo.historial_vehiculo(vid)
    assert len(hist) == 1 and hist[0]["origen"] == "intervencion"

    salida = generar_historial_vehiculo(
        repo.get_vehiculo(vid), repo.get_cliente(cid),
        repo.historial_vehiculo(vid), repo.get_empresa(), destino=tmp / "historial.pdf",
    )
    assert salida.is_file() and salida.stat().st_size > 1000


def test_actualizaciones_comparar_versiones():
    from taller import actualizaciones as a
    assert a._version_tupla("v1.11.0") == (1, 11, 0)
    assert a._version_tupla("1.9.10") < a._version_tupla("1.10.0")
    assert a.hay_version_nueva("1.11.1", actual="1.11.0")
    assert a.hay_version_nueva("1.11.0", actual="1.10.9")
    assert not a.hay_version_nueva("1.11.0", actual="1.11.0")
    assert not a.hay_version_nueva("1.10.0", actual="1.11.0")
    assert a.modo_instalacion() in ("appimage", "congelado", "git", "fuente")


def test_generar_manifiesto_latest_json():
    import json

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    import generar_latest_json as g

    paquete = tmp / "taller-coches-9.9.9.tar.gz"
    paquete.write_bytes(b"contenido de prueba")
    salida = tmp / "latest.json"
    rc = g.main([
        "--version", "9.9.9", "--repo", "usuario/taller-coches",
        "--fuente", str(paquete), "--notas", "Notas de prueba",
        "--salida", str(salida),
    ])
    assert rc == 0
    m = json.loads(salida.read_text(encoding="utf-8"))
    assert m["version"] == "9.9.9"
    assert m["fuente"]["url"].endswith("v9.9.9/taller-coches-9.9.9.tar.gz")
    assert len(m["fuente"]["sha256"]) == 64
    assert g.sha256(paquete) == m["fuente"]["sha256"]


def test_verifactu_fase1():
    from taller import verifactu

    db = Database()
    repo = Repository(db)
    linea = [{"descripcion": "Reparación", "cantidad": 1, "precio": 100, "iva_pct": 7}]

    # huella determinista, 64 hex mayúsculas
    campos = {"nif_emisor": "B1", "serie_numero": "FAC-2026-0001",
              "fecha_expedicion": "01-06-2026", "tipo_factura": "F1",
              "cuota_total": "7.00", "importe_total": "107.00",
              "timestamp": "2026-06-01T12:00:00+02:00"}
    h = verifactu.huella_alta(campos, "")
    assert len(h) == 64 and h == h.upper()
    assert verifactu.huella_alta(campos, "") == h
    assert verifactu.huella_alta(campos, "X") != h        # encadena con la anterior

    cid = repo.save_cliente({"nombre": "VF SL"})
    try:
        # desactivado: no se registra nada
        repo.save_empresa({"nombre": "T", "nif": "B22438311",
                           "verifactu_modo": "desactivado"})
        f0 = repo.crear_documento({"tipo": domain.FACTURA, "fecha": "2026-05-01",
                                   "cliente_id": cid}, linea)
        assert verifactu.registro_de_documento(repo, f0) is None

        # activado: cada factura genera su registro encadenado
        repo.save_empresa({"nombre": "T", "nif": "B22438311",
                           "verifactu_modo": "verifactu"})
        f1 = repo.crear_documento({"tipo": domain.FACTURA, "fecha": "2026-06-01",
                                   "cliente_id": cid}, linea)
        f2 = repo.crear_documento({"tipo": domain.FACTURA, "fecha": "2026-06-02",
                                   "cliente_id": cid}, linea)
        r1 = verifactu.registro_de_documento(repo, f1)
        r2 = verifactu.registro_de_documento(repo, f2)
        assert r1["tipo_registro"] == "alta" and r1["huella_anterior"] == ""
        assert r2["huella_anterior"] == r1["huella"]
        assert verifactu.verificar_cadena(db) == []

        repo.anular_documento(f1, "prueba")
        assert db.query_one("SELECT COUNT(*) AS n FROM registro_facturacion "
                            "WHERE tipo_registro = 'anulacion'")["n"] == 1
        assert verifactu.verificar_cadena(db) == []

        db.execute("UPDATE registro_facturacion SET importe_total = '9.99' WHERE id = ?",
                   (r1["id"],))
        db.commit()
        assert verifactu.verificar_cadena(db)             # detecta la manipulación

        assert verifactu.url_qr("B1", "FAC-2026-0001", "2026-06-01", 107).startswith(
            "https://www2.agenciatributaria.gob.es/")
    finally:
        repo.save_empresa({"verifactu_modo": "desactivado"})


def test_verifactu_fase2_xml_y_cola():
    import xml.etree.ElementTree as ET

    from taller import verifactu, verifactu_envio, verifactu_xml

    db = Database()
    repo = Repository(db)
    try:
        repo.save_empresa({"nombre": "Taller Europa Jor S.L.", "nif": "B22438311",
                           "impuesto_nombre": "IGIC", "iva_defecto": 7,
                           "verifactu_modo": "preproduccion"})
        cid = repo.save_cliente({"nombre": "Ana", "nif": "12345678Z"})
        f = repo.crear_documento(
            {"tipo": domain.FACTURA, "fecha": "2026-06-01", "cliente_id": cid},
            [{"descripcion": "Reparación", "cantidad": 1, "precio": 200, "iva_pct": 7}])
        reg = verifactu.registro_de_documento(repo, f)
        assert reg["estado_envio"] == "pendiente"

        el = verifactu_envio._elemento_registro(repo, reg, repo.get_empresa())
        mensaje = verifactu_xml.mensaje_regfactu(repo.get_empresa(), [el])
        sobre = verifactu_xml.sobre_soap(mensaje)
        raiz = ET.fromstring(sobre)
        nombres = {t.tag.rsplit("}", 1)[-1] for t in raiz.iter()}
        for req in ("RegFactuSistemaFacturacion", "RegistroAlta", "IDFactura",
                    "NumSerieFactura", "Desglose", "CuotaTotal", "ImporteTotal",
                    "Encadenamiento", "SistemaInformatico", "Huella"):
            assert req in nombres, req
        assert b"200.00" in sobre and reg["serie_numero"].encode() in sobre

        # RegistroAlta y descendientes van en el namespace SuministroInformacion
        NS_SUM = verifactu_xml._NS_SUM
        alta = next(t for t in raiz.iter() if t.tag == f"{{{NS_SUM}}}RegistroAlta")
        assert alta.find(f"{{{NS_SUM}}}Huella") is not None

        # valida contra los XSD oficiales de la AEAT (si xmlschema está instalado)
        errores = verifactu_xml.validar(mensaje)
        assert errores in (None, []), errores

        # previsualización sin enviar (diagnóstico)
        prev = verifactu_envio.previsualizar(repo, f)
        assert not prev["error"] and "RegistroAlta" in prev["xml"]
        assert prev["validacion"] in (None, [])

        # anulación: también válida y con los nombres *Anulada
        repo.anular_documento(f, "prueba")
        ranul = db.query_one("SELECT * FROM registro_facturacion WHERE documento_id = ? "
                             "AND tipo_registro = 'anulacion'", (f,))
        el_an = verifactu_envio._elemento_registro(repo, ranul, repo.get_empresa())
        msg_an = verifactu_xml.mensaje_regfactu(repo.get_empresa(), [el_an])
        assert verifactu_xml.validar(msg_an) in (None, [])
        assert f"{{{NS_SUM}}}IDEmisorFacturaAnulada" in {
            t.tag for t in ET.fromstring(verifactu_xml.xml_str(msg_an)).iter()}

        # sin certificado -> no se envía, queda en cola
        r = verifactu_envio.enviar_pendientes(repo)
        assert r["enviados"] == 0 and "certificado" in r["error"].lower()

        # parseo de una respuesta de la AEAT
        resp = (b"<x><CSV>ABC123</CSV><EstadoEnvio>Correcto</EstadoEnvio>"
                b"<RespuestaLinea><NumSerieFactura>N1</NumSerieFactura>"
                b"<EstadoRegistro>Correcto</EstadoRegistro></RespuestaLinea></x>")
        d = verifactu_envio.parsear_respuesta(resp)
        assert d["csv"] == "ABC123" and d["lineas"][0]["estado"] == "Correcto"

        # contraseña del certificado (fallback b64)
        guardado = verifactu_envio._mail.ofuscar("secreto")
        assert verifactu_envio._leer_pw(guardado) == "secreto"
    finally:
        repo.save_empresa({"verifactu_modo": "desactivado"})


def test_capitalizar_y_corrector():
    from taller.ui.campos import titular
    assert titular("josé garcía de la cruz") == "José García De La Cruz"
    assert titular("c/. la centrífuga, 62") == "C/. La Centrífuga, 62"
    # inicial en mayúscula y el resto en minúscula, escriba como escriba el usuario
    assert titular("BMW SERIE 3") == "Bmw Serie 3"
    assert titular("bmw serie 3") == "Bmw Serie 3"
    assert titular("BmW SeRiE 3") == "Bmw Serie 3"

    try:
        import spylls  # noqa: F401
    except ImportError:
        return
    from taller.ui import corrector
    assert corrector.disponible()
    for bien in ("reparación", "frenos", "pastillas", "averiado", "ruedas", "discos",
                 "amortiguadores", "distribución", "cárter", "silentblock"):
        assert not corrector.esta_mal(bien), bien
    for mal in ("camion", "vehiculo", "reparcion", "mecanico", "asdfgh"):
        assert corrector.esta_mal(mal), mal
    assert not corrector.esta_mal("ABS")                       # siglas: se ignoran
    assert corrector.sugerencias("camion")[0] == "camión"      # tilde primero
    assert corrector.sugerencias("Camion")[0] == "Camión"      # respeta mayúscula


def test_normalizar_texto_datos_existentes():
    db = Database()
    repo = Repository(db)
    cid = repo.save_cliente({"nombre": "cliente", "poblacion": "las palmas"})
    vid = repo.save_vehiculo({"cliente_id": cid, "matricula": "1234NRM",
                              "marca": "seat", "modelo": "ibiza", "color": "rojo"})
    aid = repo.save_articulo({"codigo": "X1", "descripcion": "cambio de aceite",
                              "tipo": "material", "precio": 10, "iva_pct": 7})
    # simula datos "sucios" guardados antes de tener la normalización automática, y
    # borra la marca de "ya normalizado" para simular una base de datos antigua
    db.execute("UPDATE cliente SET nombre='JUAN PEREZ', poblacion='las palmas' "
              "WHERE id=?", (cid,))
    db.execute("UPDATE vehiculo SET marca='seat', modelo='IBIZA sport' WHERE id=?", (vid,))
    db.execute("UPDATE articulo SET descripcion='cambio DE aceite' WHERE id=?", (aid,))
    db.execute("DELETE FROM meta WHERE clave = 'normalizado_texto_v1'")
    db.commit()

    db._normalizar_texto_una_vez()

    cli = repo.get_cliente(cid)
    assert cli["nombre"] == "Juan Perez" and cli["poblacion"] == "Las Palmas"
    veh = repo.get_vehiculo(vid)
    assert veh["marca"] == "SEAT"                 # la marca, siempre en mayúsculas
    assert veh["modelo"] == "Ibiza Sport"
    art = repo.get_articulo(aid)
    assert art["descripcion"] == "Cambio De Aceite"

    # ya normalizada: no se vuelve a tocar (evita reescribir en cada arranque)
    db.execute("UPDATE cliente SET nombre = 'mario' WHERE id = ?", (cid,))
    db.commit()
    db._normalizar_texto_una_vez()
    assert repo.get_cliente(cid)["nombre"] == "mario"


def test_orden_problema_sin_lineas():
    db = Database()
    repo = Repository(db)
    cid = repo.save_cliente({"nombre": "Averías SL"})

    # se puede guardar una orden con el problema del vehículo y SIN líneas todavía
    oid = repo.crear_documento(
        {"tipo": domain.ORDEN, "cliente_id": cid,
         "problema": "Ruido metálico al frenar por delante"}, [])
    ot = repo.get_documento(oid)
    assert ot["problema"] == "Ruido metálico al frenar por delante"
    assert ot["total"] == 0.0
    assert repo.get_lineas(oid) == []

    # se completa más tarde con las líneas de la reparación, sin perder el problema
    repo.actualizar_documento(
        oid, {"tipo": domain.ORDEN, "cliente_id": cid,
             "problema": "Ruido metálico al frenar por delante", "estado": "en curso"},
        [{"descripcion": "Pastillas de freno", "cantidad": 1, "precio": 40, "iva_pct": 7}])
    ot2 = repo.get_documento(oid)
    assert ot2["problema"] == "Ruido metálico al frenar por delante"
    assert ot2["total"] > 0

    # un presupuesto no lleva este campo (queda vacío)
    pid = repo.crear_documento({"tipo": domain.PRESUPUESTO, "cliente_id": cid},
                               [{"descripcion": "x", "cantidad": 1, "precio": 10, "iva_pct": 7}])
    assert repo.get_documento(pid)["problema"] == ""


def test_kms_ida_y_vuelta_vehiculo():
    db = Database()
    repo = Repository(db)
    cid = repo.save_cliente({"nombre": "Km SL"})
    vid = repo.save_vehiculo({"cliente_id": cid, "matricula": "0000KM",
                              "marca": "VW", "modelo": "Polo", "kms": 100000})
    linea = [{"descripcion": "x", "cantidad": 1, "precio": 10, "iva_pct": 7}]

    # al crear un documento con más km, la ficha del vehículo se actualiza
    d1 = repo.crear_documento(
        {"tipo": domain.ORDEN, "cliente_id": cid, "vehiculo_id": vid, "kms": 103500}, linea)
    assert repo.get_vehiculo(vid)["kms"] == 103500

    # con menos km NO baja el cuentakilómetros de la ficha
    repo.crear_documento(
        {"tipo": domain.PRESUPUESTO, "cliente_id": cid, "vehiculo_id": vid, "kms": 90000},
        linea)
    assert repo.get_vehiculo(vid)["kms"] == 103500

    # al editar un documento subiendo los km, también
    repo.actualizar_documento(d1, {"tipo": domain.ORDEN, "cliente_id": cid,
                                   "vehiculo_id": vid, "kms": 105000,
                                   "estado": "abierto"}, linea)
    assert repo.get_vehiculo(vid)["kms"] == 105000


def test_factura_anticipo_y_final():
    db = Database()
    repo = Repository(db)
    cid = repo.save_cliente({"nombre": "Anticipos SL"})

    # presupuesto de 200 base + 14 IGIC = 214
    pid = repo.crear_documento(
        {"tipo": domain.PRESUPUESTO, "fecha": "2026-05-01", "cliente_id": cid},
        [{"descripcion": "Reparación", "cantidad": 1, "precio": 200, "iva_pct": 7}])
    pre = repo.get_documento(pid)
    assert (pre["base"], pre["cuota_iva"], pre["total"]) == (200.0, 14.0, 214.0)

    # factura de anticipo del 50%
    a_id = repo.crear_factura_anticipo(pid, 50)
    ant = repo.get_documento(a_id)
    assert ant["tipo"] == "factura" and ant["factura_tipo"] == "anticipo"
    assert ant["anticipo_pct"] == 50.0
    assert (ant["base"], ant["cuota_iva"], ant["total"]) == (100.0, 7.0, 107.0)
    assert ant["numero"].startswith("FAC-2026-")

    # no se puede facturar dos veces el anticipo del mismo presupuesto
    try:
        repo.crear_factura_anticipo(pid, 30)
        assert False
    except ValueError:
        pass

    # factura final: todo el trabajo menos el anticipo ya facturado
    f_id = repo.crear_factura_final(a_id)
    fin = repo.get_documento(f_id)
    assert fin["factura_tipo"] == "final"
    assert (fin["base"], fin["cuota_iva"], fin["total"]) == (100.0, 7.0, 107.0)
    # las dos facturas suman el total del presupuesto
    assert round(ant["total"] + fin["total"], 2) == pre["total"]
    # la final deja constancia del anticipo deducido
    lineas_fin = repo.get_lineas(f_id)
    assert any(l["precio"] < 0 and ant["numero"] in l["descripcion"] for l in lineas_fin)

    try:
        repo.crear_factura_final(a_id)   # ya tiene su final
        assert False
    except ValueError:
        pass
    try:
        repo.crear_factura_anticipo(f_id, 50)   # no es un presupuesto
        assert False
    except ValueError:
        pass


def test_factura_anticipo_por_importe():
    db = Database()
    repo = Repository(db)
    cid = repo.save_cliente({"nombre": "Anticipo importe SL"})

    # presupuesto de 200 base + 14 IGIC = 214
    pid = repo.crear_documento(
        {"tipo": domain.PRESUPUESTO, "fecha": "2026-05-01", "cliente_id": cid},
        [{"descripcion": "Reparación", "cantidad": 1, "precio": 200, "iva_pct": 7}])
    pre = repo.get_documento(pid)

    # el cliente deja 80 € en vez del 50% (107 €) por defecto
    a_id = repo.crear_factura_anticipo(pid, importe=80)
    ant = repo.get_documento(a_id)
    assert ant["total"] == 80.0
    assert round(ant["anticipo_pct"], 2) == round(80 / 214 * 100, 2)
    assert "80,00" in repo.get_lineas(a_id)[0]["descripcion"]

    # la final deduce exactamente esos 80 € del total
    f_id = repo.crear_factura_final(a_id)
    fin = repo.get_documento(f_id)
    assert round(ant["total"] + fin["total"], 2) == pre["total"]

    # importe fuera de rango
    cid2 = repo.save_cliente({"nombre": "Anticipo importe SL 2"})
    pid2 = repo.crear_documento(
        {"tipo": domain.PRESUPUESTO, "cliente_id": cid2},
        [{"descripcion": "x", "cantidad": 1, "precio": 100, "iva_pct": 7}])
    try:
        repo.crear_factura_anticipo(pid2, importe=1000)
        assert False
    except ValueError:
        pass


def test_factura_anticipo_con_descuento_general():
    db = Database()
    repo = Repository(db)
    cid = repo.save_cliente({"nombre": "Dto SL"})
    pid = repo.crear_documento(
        {"tipo": domain.PRESUPUESTO, "fecha": "2026-05-01", "cliente_id": cid,
         "descuento_pct": 10},
        [{"descripcion": "Trabajo", "cantidad": 1, "precio": 200, "iva_pct": 7}])
    pre = repo.get_documento(pid)                       # base 180, cuota 12.6, total 192.6
    a = repo.get_documento(repo.crear_factura_anticipo(pid, 50))
    f = repo.get_documento(repo.crear_factura_final(
        repo.db.query_one("SELECT id FROM documento WHERE origen_id=? AND factura_tipo='anticipo'",
                          (pid,))["id"]))
    assert round(a["total"] + f["total"], 2) == pre["total"]


def test_factura_correo_automatico_con_encuesta():
    from taller import email_envio as mail

    db = Database()
    repo = Repository(db)
    try:
        repo.save_empresa({
            "nombre": "Taller Europa Jor", "nif": "B22438311",
            "telefono": "928000000", "resenas_url": "https://g.page/r/ABC",
            "factura_email_automatico": 1, "email_cuerpo": "", "email_asunto": "",
            "smtp_host": "smtp.test", "smtp_usuario": "taller@test",
            "smtp_remitente": "taller@test",
        })
        cid = repo.save_cliente({"nombre": "Cliente", "email": "cliente@correo.es"})
        fid = repo.crear_documento(
            {"tipo": domain.FACTURA, "cliente_id": cid},
            [{"descripcion": "Rep", "cantidad": 1, "precio": 100, "iva_pct": 7}])

        prep = mail.preparar_correo_factura(repo, fid)
        assert isinstance(prep, dict)
        assert prep["email"] == "cliente@correo.es"
        assert "https://g.page/r/ABC" in prep["cuerpo"]      # encuesta incluida
        assert prep["pdf"].is_file()

        # una vez marcada como enviada, no se vuelve a preparar
        repo.marcar_factura_email_enviada(fid)
        assert repo.get_documento(fid)["factura_email_enviada"]
        assert mail.preparar_correo_factura(repo, fid) == "ya_enviada"

        # cliente sin correo
        cid2 = repo.save_cliente({"nombre": "SinCorreo"})
        fid2 = repo.crear_documento(
            {"tipo": domain.FACTURA, "cliente_id": cid2},
            [{"descripcion": "x", "cantidad": 1, "precio": 10, "iva_pct": 7}])
        assert mail.preparar_correo_factura(repo, fid2) == "sin_correo_cliente"

        # presupuesto: no es factura
        pid = repo.crear_documento(
            {"tipo": domain.PRESUPUESTO, "cliente_id": cid},
            [{"descripcion": "x", "cantidad": 1, "precio": 10, "iva_pct": 7}])
        assert mail.preparar_correo_factura(repo, pid) == "no_es_factura"

        # si la plantilla ya trae {resenas_url}, no se añade el bloque extra
        repo.save_empresa({"email_cuerpo": "Hola {cliente}. Reseña: {resenas_url}. Fin."})
        fid3 = repo.crear_documento(
            {"tipo": domain.FACTURA, "cliente_id": cid},
            [{"descripcion": "x", "cantidad": 1, "precio": 10, "iva_pct": 7}])
        cuerpo = mail.preparar_correo_factura(repo, fid3)["cuerpo"]
        assert cuerpo.count("https://g.page/r/ABC") == 1 and "lleva un minuto" not in cuerpo

        # desactivado
        repo.save_empresa({"factura_email_automatico": 0})
        assert mail.preparar_correo_factura(repo, fid3) == "desactivado"

        # sin SMTP: no configurado
        repo.save_empresa({"factura_email_automatico": 1, "smtp_host": "",
                           "smtp_usuario": "", "smtp_remitente": ""})
        fid4 = repo.crear_documento(
            {"tipo": domain.FACTURA, "cliente_id": cid},
            [{"descripcion": "x", "cantidad": 1, "precio": 10, "iva_pct": 7}])
        assert mail.preparar_correo_factura(repo, fid4) == "sin_configurar"
    finally:
        repo.save_empresa({"factura_email_automatico": 1, "smtp_host": "",
                           "smtp_usuario": "", "smtp_remitente": "",
                           "email_cuerpo": "", "resenas_url": ""})


def test_facturas_de_fecha_para_gestoria():
    db = Database()
    repo = Repository(db)
    repo.save_empresa({"nombre": "Taller Europa Jor", "nif": "B22438311",
                       "email_gestoria": "gestoria@ejemplo.com"})
    assert repo.get_empresa()["email_gestoria"] == "gestoria@ejemplo.com"

    cid = repo.save_cliente({"nombre": "Cliente Día"})
    linea = [{"descripcion": "x", "cantidad": 1, "precio": 100, "iva_pct": 7}]
    dia = "2026-07-15"
    f1 = repo.crear_documento({"tipo": domain.FACTURA, "fecha": dia, "cliente_id": cid}, linea)
    f2 = repo.crear_documento({"tipo": domain.FACTURA, "fecha": dia, "cliente_id": cid}, linea)
    repo.crear_documento({"tipo": domain.PRESUPUESTO, "fecha": dia, "cliente_id": cid}, linea)
    repo.crear_documento({"tipo": domain.ALBARAN, "fecha": dia, "cliente_id": cid}, linea)
    repo.crear_documento({"tipo": domain.FACTURA, "fecha": "2026-07-16", "cliente_id": cid}, linea)

    facturas = repo.facturas_de_fecha(dia)
    assert {r["id"] for r in facturas} == {f1, f2}          # solo facturas, solo ese día
    assert all(r["tipo"] == "factura" for r in facturas)


def test_factura_estado_emitida_y_bloqueo():
    db = Database()
    repo = Repository(db)
    cid = repo.save_cliente({"nombre": "Estados SL"})
    linea = [{"descripcion": "x", "cantidad": 1, "precio": 10, "iva_pct": 7}]

    # una factura nueva nunca queda "abierto": está emitida ("facturado")
    fid = repo.crear_documento(
        {"tipo": domain.FACTURA, "fecha": "2026-06-01", "cliente_id": cid,
         "estado": "abierto"}, linea)
    assert repo.get_documento(fid)["estado"] == "facturado"
    assert not repo.documento_bloqueado(repo.get_documento(fid))  # emitida: editable

    # marcarla como cobrada -> queda bloqueada
    repo.actualizar_documento(fid, {"tipo": domain.FACTURA, "fecha": "2026-06-01",
                                    "cliente_id": cid, "estado": "cobrado"}, linea)
    doc = repo.get_documento(fid)
    assert doc["estado"] == "cobrado"
    assert repo.documento_bloqueado(doc)

    # un presupuesto sí puede estar "abierto"
    pid = repo.crear_documento({"tipo": domain.PRESUPUESTO, "fecha": "2026-06-01",
                                "cliente_id": cid}, linea)
    assert repo.get_documento(pid)["estado"] == "abierto"

    # convertir un presupuesto en factura -> la factura sale emitida
    ot = repo.convertir_documento(pid, domain.ORDEN)
    f2 = repo.convertir_documento(ot, domain.FACTURA)
    assert repo.get_documento(f2)["estado"] == "facturado"

    assert domain.normalizar_estado_factura("abierto") == "facturado"
    assert domain.normalizar_estado_factura("anulado") == "anulado"


def test_articulo_canon_reciclaje():
    db = Database()
    repo = Repository(db)
    aid = repo.save_articulo({
        "codigo": "MAT-ACE", "descripcion": "Aceite motor 5W30 (litro)",
        "tipo": "material", "precio": 9.5, "iva_pct": 7, "activo": 1,
        "canon_reciclaje": 0.06, "canon_descripcion": "Canon SIGAUS",
    })
    a = repo.get_articulo(aid)
    assert abs(a["canon_reciclaje"] - 0.06) < 1e-9
    assert a["canon_descripcion"] == "Canon SIGAUS"

    cid = repo.save_cliente({"nombre": "Aceites SL"})
    # como monta el editor: 2 líneas, la segunda es el canon (misma cantidad)
    fid = repo.crear_documento(
        {"tipo": domain.FACTURA, "fecha": "2026-06-01", "cliente_id": cid},
        [
            {"descripcion": "Aceite motor 5W30", "cantidad": 4, "precio": 9.5, "iva_pct": 7},
            {"descripcion": "Canon SIGAUS — Aceite motor 5W30", "cantidad": 4,
             "precio": 0.06, "iva_pct": 7, "es_canon": True},
        ])
    lineas = repo.get_lineas(fid)
    assert len(lineas) == 2
    assert lineas[0]["es_canon"] == 0 and lineas[1]["es_canon"] == 1
    doc = repo.get_documento(fid)
    assert doc["base"] == 38.24                      # 4*9.5 + 4*0.06
    assert doc["total"] == domain._r2(38.24 * 1.07)  # 40.92

    # al convertir a otro documento, la marca de canon se conserva
    p = repo.crear_documento(
        {"tipo": domain.PRESUPUESTO, "fecha": "2026-06-01", "cliente_id": cid},
        [{"descripcion": "Aceite", "cantidad": 2, "precio": 9.5, "iva_pct": 7},
         {"descripcion": "Canon", "cantidad": 2, "precio": 0.06, "iva_pct": 7,
          "es_canon": True}])
    ot = repo.convertir_documento(p, domain.ORDEN)
    assert repo.get_lineas(ot)[1]["es_canon"] == 1


def test_whatsapp_enlace_y_plantilla():
    from urllib.parse import unquote

    from taller import whatsapp as wa

    assert wa.normalizar_telefono("928 149 521") == "34928149521"
    assert wa.normalizar_telefono("638317126") == "34638317126"
    assert wa.normalizar_telefono("+34 638 317 126") == "34638317126"
    assert wa.normalizar_telefono("0034 638317126") == "34638317126"
    assert wa.normalizar_telefono("638317126", prefijo="351") == "351638317126"
    assert wa.normalizar_telefono("") is None
    assert wa.normalizar_telefono("123") is None

    db = Database()
    repo = Repository(db)
    repo.save_empresa({"nombre": "Taller Europa Jor", "resenas_url": "https://g.page/r/abc",
                       "whatsapp_plantilla": "", "whatsapp_prefijo": "34"})
    cid = repo.save_cliente({"nombre": "Ana Pérez", "telefono": "638 317 126"})
    fid = repo.crear_documento(
        {"tipo": domain.FACTURA, "fecha": "2026-06-01", "cliente_id": cid},
        [{"descripcion": "x", "cantidad": 1, "precio": 100, "iva_pct": 7}])
    doc = repo.get_documento(fid)
    emp = repo.get_empresa()

    ctx = wa.contexto_factura(doc, repo.get_cliente(cid), emp)
    texto = wa.aplicar_plantilla(wa.plantilla_por_defecto(), ctx)
    assert "Ana Pérez" in texto and "https://g.page/r/abc" in texto and doc["numero"] in texto

    enlace = wa.construir_enlace("638 317 126", texto, emp["whatsapp_prefijo"])
    assert enlace.startswith("https://wa.me/34638317126?text=")
    assert "g.page/r/abc" in unquote(enlace)


def test_numeracion_inicial_correlativa():
    db = Database()
    repo = Repository(db)
    cid = repo.save_cliente({"nombre": "Migración SL"})
    linea = [{"descripcion": "x", "cantidad": 1, "precio": 10, "iva_pct": 7}]

    # el taller ya emitió 560 facturas fuera del programa este año
    repo.set_numeracion_inicial(domain.FACTURA, 2026, 561)
    assert repo.proximo_numero(domain.FACTURA, 2026) == 561

    f1 = repo.crear_documento({"tipo": domain.FACTURA, "fecha": "2026-06-01",
                               "cliente_id": cid}, linea)
    assert repo.get_documento(f1)["numero"] == "FAC-2026-0561"

    f2 = repo.crear_documento({"tipo": domain.FACTURA, "fecha": "2026-06-02",
                               "cliente_id": cid}, linea)
    assert repo.get_documento(f2)["numero"] == "FAC-2026-0562"    # sigue correlativo

    # no se puede fijar por debajo de lo ya emitido
    try:
        repo.set_numeracion_inicial(domain.FACTURA, 2026, 100)
        assert False, "debería rechazar un número inferior al emitido"
    except ValueError:
        pass

    # se puede saltar hacia arriba (emitió más en papel) y sigue desde ahí
    repo.set_numeracion_inicial(domain.FACTURA, 2026, 600)
    f3 = repo.crear_documento({"tipo": domain.FACTURA, "fecha": "2026-06-03",
                               "cliente_id": cid}, linea)
    assert repo.get_documento(f3)["numero"] == "FAC-2026-0600"

    # otros tipos no se ven afectados por el ajuste de facturas
    esperado = repo.proximo_numero(domain.PRESUPUESTO, 2026)
    assert esperado < 500
    p1 = repo.crear_documento({"tipo": domain.PRESUPUESTO, "fecha": "2026-06-01",
                               "cliente_id": cid}, linea)
    assert repo.get_documento(p1)["numero"] == f"PRE-2026-{esperado:04d}"


def _firmar_licencia(priv, **campos):
    import base64 as _b64
    import json as _json
    d = {"cliente": "Cli", "nif": "", "emitida": "2026-01-01",
         "expira": "2099-01-01", "maquinas": None, "plan": "completo", "notas": ""}
    d.update(campos)
    payload = _json.dumps(d, sort_keys=True, separators=(",", ":")).encode()
    firma = priv.sign(payload)
    b = lambda x: _b64.urlsafe_b64encode(x).rstrip(b"=").decode()
    return b(payload) + "." + b(firma)


def test_licencia_firma_estados_y_prueba():
    import datetime as _dt

    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    from taller import licencia

    priv = Ed25519PrivateKey.generate()
    pub_hex = priv.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()

    orig = licencia.CLAVE_PUBLICA_HEX
    licencia.CLAVE_PUBLICA_HEX = pub_hex
    try:
        db = Database()
        repo = Repository(db)

        def limpiar():
            for k in ("licencia_token", "prueba_inicio", "licencia_fecha_max"):
                db.execute("DELETE FROM meta WHERE clave = ?", (k,))
            db.commit()
            (licencia._ruta_fichero()).unlink(missing_ok=True)

        # licencia válida
        limpiar()
        tok = _firmar_licencia(priv, cliente="Taller Uno",
                               expira=(_dt.date.today() + _dt.timedelta(days=200)).isoformat())
        lic = licencia.guardar_token(repo, tok)
        assert lic.cliente == "Taller Uno"
        e = licencia.evaluar(repo)
        assert e.codigo == "activa" and e.puede_operar

        # a punto de caducar
        limpiar()
        db.execute("INSERT INTO meta VALUES ('licencia_token', ?)",
                   (_firmar_licencia(priv, expira=(_dt.date.today() + _dt.timedelta(days=5)).isoformat()),))
        db.commit()
        assert licencia.evaluar(repo).codigo == "por_caducar"

        # caducada -> bloqueo
        limpiar()
        db.execute("INSERT INTO meta VALUES ('licencia_token', ?)",
                   (_firmar_licencia(priv, expira="2020-01-01"),))
        db.commit()
        e = licencia.evaluar(repo)
        assert e.codigo == "caducada" and not e.puede_operar

        # firma manipulada -> inválida
        limpiar()
        malo = _firmar_licencia(priv)[:-4] + "AAAA"
        db.execute("INSERT INTO meta VALUES ('licencia_token', ?)", (malo,))
        db.commit()
        assert not licencia.evaluar(repo).puede_operar

        # atada a otra máquina
        limpiar()
        db.execute("INSERT INTO meta VALUES ('licencia_token', ?)",
                   (_firmar_licencia(priv, maquinas=["equipo-inexistente"]),))
        db.commit()
        assert licencia.evaluar(repo).codigo == "otra_maquina"

        # prueba: nueva instalación
        limpiar()
        assert licencia.evaluar(repo).codigo == "prueba"
        # prueba agotada
        db.execute("UPDATE meta SET valor = ? WHERE clave = 'prueba_inicio'",
                   ((_dt.date.today() - _dt.timedelta(days=40)).isoformat(),))
        db.execute("DELETE FROM meta WHERE clave = 'licencia_fecha_max'")
        db.commit()
        e = licencia.evaluar(repo)
        assert e.codigo == "prueba_fin" and not e.puede_operar

        limpiar()
    finally:
        licencia.CLAVE_PUBLICA_HEX = orig


def test_licencia_desactivada_sin_clave():
    from taller import licencia
    orig = licencia.CLAVE_PUBLICA_HEX
    licencia.CLAVE_PUBLICA_HEX = ""      # sin clave -> control de licencia inactivo
    try:
        e = licencia.evaluar(Repository(Database()))
        assert e.codigo == "desactivada" and e.puede_operar
        assert licencia.puede_operar() is True
    finally:
        licencia.CLAVE_PUBLICA_HEX = orig


def test_no_se_factura_dos_veces_el_mismo_trabajo():
    db = Database()
    repo = Repository(db)
    cid = repo.save_cliente({"nombre": "Doble Factura SL"})
    lin = [{"descripcion": "Reparación", "cantidad": 1, "precio": 200, "iva_pct": 7}]

    def falla(fn, *args, contiene=""):
        try:
            fn(*args)
        except ValueError as e:
            assert contiene in str(e), str(e)
            return
        raise AssertionError(f"{fn.__name__}{args} debía fallar")

    # presupuesto -> orden -> albarán -> factura
    p = repo.crear_documento({"tipo": domain.PRESUPUESTO, "cliente_id": cid}, lin)
    o = repo.convertir_documento(p, domain.ORDEN)
    a = repo.convertir_documento(o, domain.ALBARAN)
    f = repo.convertir_documento(a, domain.FACTURA)
    num_f = repo.get_documento(f)["numero"]
    # ni el albarán otra vez, ni la orden ni el presupuesto por otro camino
    falla(repo.convertir_documento, a, domain.FACTURA, contiene=num_f)
    falla(repo.convertir_documento, o, domain.FACTURA, contiene=num_f)
    falla(repo.convertir_documento, p, domain.FACTURA, contiene=num_f)
    falla(repo.crear_factura_anticipo, p, 50, contiene=num_f)
    # convertir en otros tipos sigue permitido
    repo.convertir_documento(o, domain.ALBARAN)
    # si se anula la factura, el trabajo se puede volver a facturar (una vez)
    repo.anular_documento(f, "Error en el importe")
    f2 = repo.convertir_documento(a, domain.FACTURA)
    falla(repo.convertir_documento, o, domain.FACTURA,
          contiene=repo.get_documento(f2)["numero"])
    assert [x["id"] for x in repo.facturas_del_trabajo(p)] == [f2]

    # con factura de anticipo, el resto va por la factura final, no por conversión
    p2 = repo.crear_documento({"tipo": domain.PRESUPUESTO, "cliente_id": cid}, lin)
    fa = repo.crear_factura_anticipo(p2, 50)
    o2 = repo.convertir_documento(p2, domain.ORDEN)
    falla(repo.convertir_documento, o2, domain.FACTURA, contiene="Factura final")
    falla(repo.convertir_documento, p2, domain.FACTURA, contiene="anticipo")
    ff = repo.crear_factura_final(fa)
    assert repo.get_documento(ff)["factura_tipo"] == "final"
    falla(repo.convertir_documento, o2, domain.FACTURA, contiene="ya está facturado")

    # documentos de trabajos distintos no se estorban
    p3 = repo.crear_documento({"tipo": domain.PRESUPUESTO, "cliente_id": cid}, lin)
    assert repo.facturas_del_trabajo(p3) == []
    repo.convertir_documento(p3, domain.FACTURA)


def test_instancia_unica():
    import subprocess

    from taller import instancia

    raiz = Path(__file__).resolve().parent.parent
    ruta = instancia.ruta_bloqueo(tmp / "instancia.db")
    assert ruta.name == "instancia.db.lock"
    # proceso aparte que intenta abrir; si lo consigue, dice LISTO y espera
    # (imprime su PID real: en Windows el python.exe de un venv es un lanzador que
    # arranca el intérprete como proceso hijo, así que Popen.pid no es el que bloquea)
    codigo = (
        "import os, sys, time\n"
        f"sys.path.insert(0, {str(raiz)!r})\n"
        "from taller import instancia\n"
        f"ok = instancia.bloquear({str(ruta)!r})\n"
        "print(f'LISTO {os.getpid()}' if ok else 'OCUPADO', flush=True)\n"
        "if ok and len(sys.argv) > 1: time.sleep(60)\n"
    )

    def otra_copia(esperar=False):
        args = [sys.executable, "-c", codigo] + (["esperar"] if esperar else [])
        return subprocess.Popen(args, stdout=subprocess.PIPE, text=True)

    try:
        # 1) con el programa abierto, una segunda copia no puede abrir
        assert instancia.bloquear(ruta)
        assert instancia.bloquear(ruta)            # volver a pedirlo no falla
        p = otra_copia()
        assert p.communicate(timeout=60)[0].strip() == "OCUPADO"
        info = instancia.info_ocupante(ruta)
        assert info and info["pid"] == str(os.getpid())
        msg = instancia.mensaje_ocupado(ruta, "Taller de Coches")
        assert "ya está abierto en este equipo desde las" in msg

        # 2) al cerrarlo, la otra copia sí abre
        instancia.liberar()
        p = otra_copia()
        assert p.communicate(timeout=60)[0].startswith("LISTO")

        # 3) si la copia abierta se cierra de golpe, el bloqueo no se queda colgado
        import signal
        p = otra_copia(esperar=True)
        pid_real = None
        try:
            linea = p.stdout.readline().split()
            assert linea[0] == "LISTO", linea
            pid_real = int(linea[1])
            assert not instancia.bloquear(ruta)    # está abierta en el otro proceso
            assert instancia.info_ocupante(ruta)["pid"] == str(pid_real)
            os.kill(pid_real, signal.SIGTERM)      # "se cuelga y se cierra a lo bruto"
        finally:
            p.kill()
            p.wait(timeout=30)
            p.stdout.close()
        assert instancia.bloquear(ruta, espera=5)
    finally:
        instancia.liberar()


if __name__ == "__main__":
    for nombre, fn in list(globals().items()):
        if nombre.startswith("test_") and callable(fn):
            fn()
            print(f"OK  {nombre}")
    print("\nTodas las pruebas pasaron.")

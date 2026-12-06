# Taller de Coches

Aplicación de escritorio para la gestión de un taller de automoción. Funciona en local,
con base de datos en un único fichero SQLite (sin nube, sin servidor).

Permite llevar clientes, vehículos y un catálogo de artículos y servicios, y generar el
circuito completo de documentos:

**Presupuesto → Orden de trabajo → Albarán → Factura**

Cada documento se puede convertir en el siguiente con un clic (copiando cliente, vehículo
y líneas) y exportar a **PDF**.

## Pestañas

- **Documentos** — muestra por defecto solo el **trabajo en curso**: presupuestos
  pendientes de aceptar (para pasarlos a orden) y órdenes de trabajo sin terminar. En
  cuanto un presupuesto se convierte en orden, o una orden se termina/factura, desaparece
  de esta lista. El desplegable permite ver también «Todos» o un tipo concreto.
- **Calendario** — se elige un día y se ven todos los documentos de esa fecha (sobre todo
  **facturas**), con el total facturado del día. Los días con documentos aparecen
  resaltados (ámbar si hay factura, rosa si no). Doble clic para abrir. Botón **«Enviar
  facturas del día a la gestoría…»**: genera el PDF de **cada factura** de ese día (solo
  facturas) y las manda en **un solo correo** a la gestoría, con el desglose y los totales.
- **Clientes**, **Vehículos**, **Artículos y servicios** — como antes.

Las facturas antiguas se consultan en el **Calendario** o en el **historial del
vehículo**, no en la pestaña Documentos.

## Formato de los documentos

Los PDF reproducen el modelo del taller: logo y datos fiscales en la cabecera, franja
roja, título con Nº / Fecha / Validez, bloques **DATOS DEL CLIENTE** (3×2) y **DATOS DEL
VEHÍCULO** (4×2), tabla **TRABAJOS, PIEZAS Y MATERIALES**, recuadro de totales a la
derecha (Base / impuesto / TOTAL / anticipo), bloque **AUTORIZACIÓN Y OBSERVACIONES**,
recuadros de firma cliente / taller y, al pie, las barras de **FORMA DE PAGO** con el
IBAN destacado en rojo.

- **Impuesto configurable**: IVA / IGIC / IPSI y tipo por defecto (en *Datos de mi taller*).
  Para Canarias viene **IGIC 7 %**.
- **Anticipo**: en presupuestos y órdenes se muestra el bloque de anticipo (50 % por
  defecto, configurable; 0 = sin bloque) con el desglose *anticipo / pendiente*.
- **Cada tipo muestra lo suyo**: «Validez … días» solo en presupuesto; firmas en
  presupuesto, orden y albarán (en albarán, «Recibí conforme»); la factura no lleva
  anticipo ni firmas.
- **Textos de condiciones** editables por tipo de documento en *Datos de mi taller*
  (botón «Restaurar textos por defecto» para volver a los de fábrica).
- Campos de la orden: **fecha de entrada** y **entrega prevista** del vehículo.
- **Kilómetros**: al elegir el vehículo en un presupuesto, orden o factura, el campo *Kms*
  se rellena con los de la ficha del vehículo; al guardar, si has puesto más, se
  actualizan en la ficha (nunca bajan). El documento conserva los km que tenía ese día.

Al abrir la aplicación por primera vez con la base de datos vacía, si existe
`taller/resources/preconfig.json` se ofrecen esos datos y su logo. Se pueden cambiar en
*Datos de mi taller*.

La pestaña **Clientes** es una vista maestro-detalle: a la izquierda buscas y a la derecha
ves la **ficha completa** del cliente (datos personales, resumen de documentos y la tabla
de **todos sus vehículos**). Desde la ficha añades, editas o quitas vehículos y puedes
**imprimir la ficha en PDF**. Al dar de alta un cliente se le registran sus vehículos en
el mismo formulario; a partir del segundo coche simplemente pulsas *Añadir vehículo* otra
vez y queda asociado a su ficha.

## Configuración inicial

La configuración de un taller concreto (nombre, CIF, IBAN, IGIC…) se lee de
**`taller/resources/preconfig.json`** al primer arranque con la base de datos vacía. Ese
fichero **no se sube al repositorio** (lleva datos fiscales): parte de
`taller/resources/preconfig.example.json`, cópialo como `preconfig.json` y rellénalo, o
simplemente rellena los datos en *Archivo → Datos de mi taller* la primera vez.

## Licencia

El programa lleva un **control de licencia offline** (para su comercialización privada):

- Instalación nueva: **30 días de prueba**.
- Al caducar la prueba o la licencia → **modo consulta**: se puede ver, imprimir y
  exportar, pero no crear ni modificar. **Archivo → Licencia…** para activar una licencia.
- Se distribuye **desactivado** (`CLAVE_PUBLICA_HEX` vacía en
  [`taller/licencia.py`](taller/licencia.py)); se activa al generar el par de claves.
- Puesta en marcha y emisión de licencias: [`docs/LICENCIAS.md`](docs/LICENCIAS.md).

## Actualizaciones automáticas

La aplicación puede actualizarse sola desde **GitHub Releases**, sin llevar nada en un
pendrive:

- Al arrancar comprueba una vez al día si hay una versión nueva. También manualmente en
  **Ayuda → Buscar actualizaciones…**.
- Si la hay, muestra las notas y, si aceptas, **descarga el paquete, comprueba su huella
  SHA-256, lo instala y reinicia** la aplicación. La base de datos (`datos/`) no se toca
  y se hace una copia de seguridad antes.
- Funciona tanto con el **AppImage** (se sustituye el propio fichero) como con la
  instalación de código (`install.sh` / `run.sh`). Una copia clonada con git avisa de que
  se actualice con `git pull`.

**Puesta en marcha (una vez):** edita la constante `REPO` en
[`taller/actualizaciones.py`](taller/actualizaciones.py) con tu `usuario/repositorio` de
GitHub (o exporta `TALLER_UPDATE_REPO`). Para publicar cada versión, ver
[`PUBLICAR.md`](PUBLICAR.md).

## Aspecto

Interfaz con **paleta cálida** (cremas y arenas con el rojo del taller como acento),
pantalla de carga al arrancar y **tema claro / oscuro / automático** (según el sistema),
en **Ver → Tema**. La elección se guarda.

## Historial del vehículo

Cada vehículo lleva un **historial de intervenciones**: cuando el cliente vuelve al taller
ves de un vistazo todo lo que se le ha hecho al coche, con fecha y kilómetros.

- El historial **incluye automáticamente** todas las **órdenes de trabajo** y **facturas**
  del vehículo (con el detalle de los trabajos de cada una).
- Puedes añadir **intervenciones manuales** (revisiones, diagnósticos, trabajos en
  garantía, cambios de neumáticos…) con su texto libre.
- Desde cualquier documento: botón **Añadir al historial** → crea la intervención ya
  rellenada con los trabajos de ese documento.
- Cada intervención puede llevar una **próxima revisión** programada (por fecha y/o por
  kilómetros); el historial la muestra destacada.
- Botón **Imprimir historial (PDF)** para entregárselo al cliente o guardarlo.

Se abre haciendo **doble clic en el vehículo**, tanto en la ficha del cliente como en la
pestaña **Vehículos** (o con el botón *Historial del vehículo* / *Ver historial*). El alta
y la edición de vehículos se hacen con los botones correspondientes; el doble clic va
directo al historial, que es lo que más se consulta. También desde el editor de un
documento → *Historial*.

---

## Requisitos

- Linux (probado en Ubuntu / Debian). También funciona en Windows y macOS.
- Python 3.10 o superior.
- Paquetes del sistema:

  ```bash
  # Debian / Ubuntu
  sudo apt update
  sudo apt install python3 python3-venv python3-pip \
      libxcb-cursor0 libxcb-xinerama0 libxkbcommon-x11-0 libegl1 libcups2
  # Fedora
  sudo dnf install python3 xcb-util-cursor libxkbcommon-x11 mesa-libEGL cups-libs
  ```

  (`libcups2` / `cups-libs` lo necesita la impresión).

  (las últimas librerías las necesita la interfaz gráfica de Qt/PySide6).

## Instalación en Linux

1. Copia la carpeta `taller-coches/` al equipo Linux (por USB, `scp`, descarga…).
2. En una terminal, dentro de esa carpeta:

   ```bash
   chmod +x install.sh run.sh uninstall.sh
   ./install.sh
   ```

El instalador:

- comprueba la versión de Python y las librerías de Qt,
- crea un entorno virtual en `.venv/` con las dependencias (PySide6 y reportlab),
- añade el lanzador **«Taller de Coches»** al menú de aplicaciones,
- crea el comando `taller-coches` en `~/.local/bin`.

Para desinstalar: `./uninstall.sh` (no borra la carpeta `datos/`).

### Sin instalar nada en el sistema

```bash
./run.sh          # crea el entorno la primera vez y arranca la app
```

### AppImage — instalación con doble clic (recomendado para el taller)

Para no tener que instalar nada en los equipos del taller, genera **una vez, en
cualquier equipo Linux**, un AppImage:

```bash
./build_appimage.sh            # produce dist/Taller-de-Coches-x86_64.AppImage
```

Después, en cada equipo del taller: **copiar ese único fichero** y **doble clic** (si el
gestor de archivos no lo permite, botón derecho → *Propiedades → Permitir ejecutar como
programa*).

**Para que aparezca en el menú de aplicaciones como un programa más** (icono + lanzador),
ejecuta una vez:

```bash
./instalar_appimage.sh ~/Descargas/Taller-de-Coches-x86_64.AppImage
```

Deja el AppImage en `~/.local/bin/`, extrae el icono y crea la entrada de menú «Taller de
Coches». Para quitarlo: `./instalar_appimage.sh --desinstalar` (no borra los datos).

Los datos se guardan en `~/.local/share/taller-coches/`.

> En Ubuntu 24.04+ puede pedir `sudo apt install libfuse2t64` la primera vez
> (`libfuse2` en 22.04).

### Ejecutable independiente (carpeta)

```bash
./build_standalone.sh          # produce dist/taller-coches
```

Un ejecutable único (necesita las mismas librerías del sistema que el AppImage no
requiere). Los datos se guardan en `datos/` junto al ejecutable.

### Arranque

- Menú de aplicaciones → **Taller de Coches**, o
- Terminal → `taller-coches`, o
- sin instalar nada en el sistema: `./run.sh` (crea el entorno la primera vez).

## Uso en Windows / macOS (o manual en Linux)

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows:  .venv\Scripts\activate

pip install -r requirements.txt
python -m taller
```

---

## Primeros pasos

1. **Archivo → Datos de mi taller**: nombre, NIF/CIF, dirección, IBAN, logo y pie de
   página que aparecerán en los documentos.
2. **Archivo → Cargar artículos y servicios de ejemplo** (opcional): añade un catálogo
   típico de taller (horas de mano de obra, cambio de aceite, frenos, aceites, etc.)
   que luego puedes editar. Los artículos nuevos toman el **impuesto por defecto** de
   *Datos de mi taller* (IGIC 7% en Canarias). Para cambiar el de los artículos que ya
   tienes: pestaña **Artículos y servicios → «Aplicar [impuesto] a todos»**, o al
   cambiar el impuesto en *Datos de mi taller* la aplicación te ofrece hacerlo.

   **Impuesto de reciclaje (canon).** Un artículo (típicamente el aceite) puede llevar un
   **canon por unidad** (p. ej. 0,06 €/litro, SIGAUS). Al marcarlo en la ficha del
   artículo, cada vez que lo añadas a un documento aparece en **dos líneas**: el producto
   y, debajo, el canon. En esta segunda línea solo se puede editar la **cantidad**: por
   defecto sigue sola a la cantidad del producto de arriba (si cambias los litros de
   aceite, el canon se ajusta), pero en cuanto la editas a mano queda fijada a ese valor
   y ya no vuelve a seguir a la línea de arriba. Así, si el cliente trae su propio aceite,
   pones el precio del aceite a 0 € y escribes a mano los litros reales en la línea del
   canon, que se sigue cobrando. Si quitas el producto, el canon se quita también. Ambas
   líneas salen en el PDF.
3. Pestaña **Clientes** → *Nuevo cliente*. En la misma ficha, con **Añadir vehículo**,
   le registras uno o varios coches sin salir del formulario. **Todos los campos del
   cliente son obligatorios** (menos *Notas*); no deja guardar si falta alguno.
   Los campos de texto (nombre, dirección, población, modelo, descripciones…) ponen
   **la inicial de cada palabra en mayúscula y el resto en minúscula** automáticamente
   al escribir, escribas como escribas (todo mayúsculas, todo minúsculas o mezclado).
   La **marca del vehículo** es la excepción: siempre se pone toda en mayúsculas
   (p. ej. «SEAT», «BMW»). Este mismo ajuste se aplicó una vez, automáticamente, a los
   clientes, vehículos y artículos que ya hubiera guardados de antes.
   Los cuadros de texto largo (Observaciones, Notas, detalle del historial) llevan
   **corrector ortográfico de español**: subraya en rojo lo que no reconoce (palabras mal
   escritas o **sin tilde**: *camion* → sugiere *camión*) y con el **botón derecho** ofrece
   correcciones o «Añadir al diccionario». No cambia nada solo. Usa el diccionario de
   español de LibreOffice/RLA (incluido) mediante `spylls`.
4. Pestaña **Documentos** → *Nuevo presupuesto*. Añade líneas desde el catálogo
   («Añadir artículo») o escríbelas a mano («Añadir línea libre»). Los totales y el
   desglose de IVA se calculan solos.

   La **orden de trabajo** tiene además un cuadro **«Problema del vehículo / motivo
   de la visita»**, para apuntar lo que cuenta el cliente o lo que hay que revisar,
   de modo que el mecánico sepa qué solventar aunque todavía no se sepan las piezas
   o la mano de obra. Por eso una orden se puede guardar **solo con el problema**,
   sin ninguna línea (a diferencia de los demás documentos, que sí exigen al menos
   una línea). El problema sale destacado en el PDF, antes de la tabla de trabajos.
6. Con el documento seleccionado:
   - **Imprimir…**: abre una **vista previa** desde la que se elige impresora, se ajusta
     el zoom/páginas y se imprime directamente (o «Imprimir a PDF»).
   - **Guardar PDF**: guarda el PDF en `datos/documentos/` y lo abre.
   - **Convertir…**: presupuesto → orden de trabajo → albarán → factura.

   El editor de un documento tiene además los botones **Guardar y enviar por correo…** y
   **Guardar e imprimir…** para hacerlo todo en un paso. La ficha del cliente y el
   historial del vehículo tienen su propio botón **Imprimir…**.

## Envío por correo electrónico

**Archivo → Configurar correo electrónico**: servidor SMTP, usuario, contraseña y las
plantillas de asunto y cuerpo (con marcadores `{numero}`, `{cliente}`, `{matricula}`,
`{total}`…). Botón **Probar conexión** para comprobar que funciona.

- Ajustes automáticos para **Gmail, Outlook/Office 365, Yahoo, iCloud, Zoho, IONOS y OVH**.
- **Otro (configuración manual)**: escribe a mano servidor, puerto y tipo de cifrado de
  cualquier proveedor.
- **Guardar proveedor…**: guarda esos datos con un nombre para reutilizarlos; aparecen en
  la lista marcados como «(guardado)» y se pueden eliminar. Se guardan en
  `datos/proveedores_correo.json`.

> Con **Gmail** y **Outlook** hay que usar una **contraseña de aplicación** (no la de la
> cuenta) y tener activada la verificación en dos pasos. La contraseña se guarda en el
> **llavero del sistema** (`keyring`) si está disponible; si no, ofuscada en la base de
> datos local.

Luego, con un documento seleccionado: **Enviar por correo…** genera el PDF, lo adjunta y
abre una ventana con el destinatario (rellenado con el email del cliente), asunto y
mensaje, todo editable antes de enviar.

**Factura al cliente automáticamente.** En *Datos de mi taller* (junto al enlace de
reseñas) está la opción **«Enviar la factura al correo del cliente automáticamente al
emitirla»** (activada por defecto). Con ella, al emitir una factura —o al guardarla y
reimprimirla si aún no se había enviado— el programa manda **solo, sin preguntar**, un
correo al cliente con el **PDF adjunto** y, al final del mensaje, la **encuesta de
satisfacción** (el enlace de reseñas). Así el cliente tiene la factura en papel y en
digital en el mismo momento. Cada factura se envía **una sola vez**; si no hay correo
del cliente o el SMTP no está configurado, se avisa en la barra de estado y la factura
se puede enviar a mano. Si prefieres controlar tú cada envío, desactiva la casilla.

**Facturas del día a la gestoría.** En *Datos de mi taller* se indica el **Email de la
gestoría**. En la pestaña **Calendario**, con un día seleccionado, el botón *Enviar
facturas del día a la gestoría…* recopila **solo las facturas** de esa fecha, genera un
PDF de cada una y abre el correo con todas adjuntas, el listado (número, cliente, importe,
estado) y los totales (facturado y cobrado). Presupuestos, órdenes y albaranes **no** se
incluyen.

## WhatsApp de agradecimiento y reseñas de Google

En **Archivo → Datos de mi taller → WhatsApp de agradecimiento y reseñas**:

- **Enlace de reseñas (Google)**: el enlace corto de tu ficha de Google Empresa
  («Perfil de empresa → Pedir reseñas»), del tipo `https://g.page/r/…`.
- **Mensaje de agradecimiento** y **Mensaje al enviar la factura**: dos plantillas
  editables con marcadores `{cliente}`, `{numero}`, `{total}`, `{taller}`, `{telefono}`,
  `{resenas_url}`.
- **Prefijo país** (34 para España) y casilla **«Ofrecer enviar WhatsApp al emitir una
  factura»**.

En el **editor de una factura**, los botones de abajo incluyen:

- **Enviar factura por WhatsApp…**: genera el PDF, abre la carpeta que lo contiene y abre
  WhatsApp con el mensaje que informa de que se adjunta la factura + el enlace de reseñas.
  Como WhatsApp no permite adjuntar archivos por enlace, **arrastras el PDF al chat**.
- **Enviar WhatsApp de agradecimiento…**: solo el mensaje de agradecimiento con el enlace
  de reseñas, sin adjunto.

También, al **emitir una factura**, si la casilla está activada, se ofrece el WhatsApp de
agradecimiento automáticamente (y en *Documentos → Más → Enviar WhatsApp…*).

> No usa la API de pago de WhatsApp Business: es un enlace `wa.me`. Necesitas WhatsApp
> instalado o WhatsApp Web con la sesión iniciada. Por esa vía no se pueden adjuntar
> ficheros de forma automática.

## Numeración

Cada tipo de documento lleva su propia serie anual correlativa:

| Documento         | Formato          |
|-------------------|------------------|
| Presupuesto       | `PRE-2026-0001`  |
| Orden de trabajo  | `OT-2026-0001`   |
| Albarán           | `ALB-2026-0001`  |
| Factura           | `FAC-2026-0001`  |

El número se asigna al guardar y no se reutiliza.

**Continuar una numeración existente**: si el taller ya venía emitiendo documentos con
otro sistema (por ejemplo, 560 facturas este año), en **Archivo → Numeración de
documentos…** se indica desde qué número sigue cada serie (p. ej. factura 561). El
programa continúa correlativo a partir de ahí; si más adelante se emite un número mayor,
sigue desde ese último. No permite poner un número igual o inferior a uno ya emitido.

## Dónde se guardan los datos

Todo se guarda en la carpeta **`datos/` dentro de la propia carpeta del programa**:

```
taller-coches/
  datos/
    taller.db              ← base de datos
    taller.db.lock         ← marca que el programa está abierto (no borrar)
    logo.png
    registro.log           ← registro de errores
    documentos/            ← PDF generados (presupuestos, facturas, fichas, historiales)
    copias/                ← copias de seguridad automáticas
```

- **Archivo → Abrir carpeta de datos…** abre `datos/`.
- Si el programa está en una ruta sin permiso de escritura, usa como alternativa la
  carpeta de datos del usuario del sistema (`%APPDATA%\taller-coches` / `~/.local/share`).
- Al actualizar desde una versión anterior, los datos que estuvieran en la carpeta del
  sistema se **copian automáticamente** a `datos/` al arrancar (se conserva el original).
- **Solo se puede abrir una vez a la vez.** Si el programa ya está abierto (en este
  equipo o, con la carpeta de datos en red, en otro), una segunda copia muestra un aviso
  con el equipo y la hora de apertura y no se abre: con dos ventanas se podía facturar
  dos veces el mismo trabajo. El bloqueo lo lleva el sistema operativo sobre
  `taller.db.lock`, así que si el programa se cierra de golpe (cuelgue, apagón) se suelta
  solo y no hay que borrar nada.

Al generar un PDF, la aplicación intenta abrirlo con el lector predeterminado. Si el
equipo no tiene ningún lector de PDF asociado (o la asociación está rota), abre la
carpeta que contiene el documento y muestra su ruta, en lugar de dar un error de
Windows.

### Copia de seguridad

La aplicación hace una **copia automática al arrancar** (una al día), en
`datos/copias/taller-AAAA-MM-DD-HHMMSS.db`, y conserva las últimas 20. En
**Archivo → Copias de seguridad**:

- **Copia de seguridad ahora**: fuerza una copia inmediata.
- **Guardar copia en… (USB / disco externo)**: elige dónde guardar una copia puntual
  (un pendrive, otro disco, una carpeta de red…).
- **Carpeta de copia automática (USB)**: elige una carpeta externa; a partir de ahí,
  **cada copia** (la diaria y las manuales) se guarda también ahí en cuanto el pendrive o
  disco esté conectado. Si no está disponible, la copia local se hace igualmente y queda
  anotado en el registro. «No» la desactiva.
- **Restaurar copia de seguridad**: sustituye la base de datos por una copia anterior
  (antes guarda el estado actual). Puedes elegir una copia del equipo o de un pendrive.
  La aplicación se cierra; vuelve a abrirla.

Así la copia no depende de un solo equipo. Para llevarte todo, también puedes copiar la
carpeta `datos/` entera.

Se puede forzar otra ubicación con variables de entorno:

```bash
TALLER_DATA_DIR=/media/usb/taller-datos   taller-coches   # carpeta completa
TALLER_DB=/media/usb/taller.db            taller-coches   # solo el fichero de BD
```

---

## Facturas

- Una factura, al guardarla, queda **emitida** (estado **Emitida**): **nunca** se queda en
  «abierto». Su estado solo puede ser **Emitida** o **Cobrada**.
- **Un trabajo solo se factura una vez.** Al convertir en factura (o emitir una factura de
  anticipo) se revisa toda la cadena presupuesto → orden → albarán: si ya hay una factura
  vigente de ese trabajo, se avisa con su número y no se crea otra. Para rehacerla, se
  anula la existente y se vuelve a convertir. Con anticipo, el resto se factura con
  *Factura final del anticipo…*, no convirtiendo el documento.
- Aunque una factura esté **cobrada** (bloqueada, solo lectura), sí se puede **enviar por
  correo**, **enviar la factura por WhatsApp** y **enviar el WhatsApp de agradecimiento**
  desde su editor (esos botones no la modifican). Solo se bloquea *Guardar*.

### Facturas de anticipo (parciales)

Cuando el taller cobra un anticipo antes de empezar (p. ej. el 50 %), la ley obliga a
emitir una **factura de ese anticipo con su impuesto** y, al terminar, la **factura final**
por el total deduciendo lo ya facturado.

- Sobre un **presupuesto**: *Documentos → Más → Factura de anticipo…* → indicas el
  **importe en euros** (por defecto el % configurado en Datos de mi taller, pero se puede
  cambiar por la cantidad real que haya dejado el cliente; el diálogo muestra a cuánto
  % equivale y cuánto queda pendiente) → se emite una factura por ese importe, repartido
  proporcionalmente entre los tipos impositivos (IGIC incluido).
- Sobre esa **factura de anticipo**: *Documentos → Más → Factura final del anticipo…* →
  se emite la factura final con **todo el trabajo del presupuesto** y una línea negativa
  que **deduce el anticipo ya facturado**; el cliente paga el resto. Las dos facturas
  suman exactamente el total del presupuesto, con los impuestos correctos.
- Ambas son facturas correlativas normales; en la lista se marcan como «· anticipo» / «·
  final» y llevan una nota automática en observaciones.
- Al marcarla **Cobrada** y guardar (pide confirmación), la factura queda **bloqueada**:
  se abre en **solo lectura** y no se puede modificar. Para corregirla se emite una
  factura rectificativa.
- Las facturas **no se pueden eliminar** (se perdería su número). Se **anulan**:
  *Documentos → Más → Anular…*. La factura anulada se conserva íntegra, mantiene su
  número, se registra el motivo y el PDF sale con la marca **ANULADO**.
- Los números de factura **nunca se reutilizan**.
- Al crear una factura, la pestaña Documentos cambia a la vista «Factura» para que la veas
  (las facturas no aparecen en «En curso»; se consultan también en **Calendario**).

## VeriFactu (facturación antifraude)

Módulo **VeriFactu** en fase 1, **desactivado por defecto**. Se activa en
*Datos de mi taller → VeriFactu* (`Desactivado` / `VERI*FACTU`). Con él activo:

- cada **factura** emitida genera un registro con **huella SHA-256 encadenada**;
- **anular** una factura genera su registro de anulación encadenado;
- la factura sale con el **código QR** de cotejo de la AEAT y la leyenda **VERI\*FACTU**;
- se lleva un **registro de eventos** (arranque, cierre, cambios, cada registro).
- *Archivo → VeriFactu: estado del registro…* comprueba la **integridad de la cadena**.

Modos (en *Datos de mi taller → VeriFactu*):

- **Local** — registro + huella + QR, sin enviar nada (para ir probando).
- **Preproducción** — además, **envía** los registros al **entorno de pruebas** de la
  AEAT con el **certificado del taller** (.p12/.pfx); botón *Probar conexión*.
- **Producción** — envío real.

Los registros que no se pueden enviar quedan en cola y se reintentan al arrancar o desde
*Archivo → VeriFactu: enviar registros pendientes*.

> El código del envío a la AEAT (XML + servicio web) está montado pero **hay que validarlo
> contra los esquemas XSD oficiales y probarlo contra preproducción** antes de usarlo:
> ver la lista en [`docs/VERIFACTU.md`](docs/VERIFACTU.md). Actívalo solo cuando tu asesor
> lo indique. Fecha objetivo: **julio de 2027**. Canarias entra por VeriFactu, no por
> TicketBAI.

## Estructura del proyecto

```
taller/
  database.py        Esquema y conexión SQLite
  domain.py          Tipos de documento, cálculo de totales, numeración
  repository.py      Acceso a datos (CRUD y conversión de documentos)
  pdf_export.py      Generación de PDF (reportlab)
  seed.py            Catálogo de artículos de ejemplo
  paths.py           Rutas de datos (XDG)
  actualizaciones.py Comprobación e instalación de actualizaciones (GitHub Releases)
  licencia.py        Control de licencia offline (firma Ed25519)
  ui/
    main_window.py   Ventana principal y menús
    actualizador.py  Diálogos y descarga en segundo plano de actualizaciones
    licencia_dialog.py  Diálogo Archivo → Licencia
    tabs.py          Pestañas de documentos, clientes, vehículos y artículos
    dialogs.py       Altas/edición de cliente, vehículo, artículo, taller e intervención
    documento_editor.py  Editor de documento con líneas y totales en vivo
    historial.py     Historial de intervenciones y trabajos por vehículo
tests/
  test_smoke.py      Pruebas sin interfaz (lógica + generación de PDF)
```

## Pruebas

```bash
python tests/test_smoke.py
```

Comprueban cálculos de impuesto, numeración, el flujo presupuesto→factura, la ficha de
cliente, el historial y la generación de los PDF. La comprobación del *texto* dentro del
PDF necesita `pymupdf` (opcional: `pip install pymupdf`); si no está, esa parte se omite.

## Componentes de terceros

El corrector ortográfico usa el **diccionario de español de LibreOffice / proyecto RLA**
(Santiago Bosio y colaboradores), incluido en `taller/resources/diccionario/` bajo triple
licencia GNU GPL-3.0+, GNU LGPL-3.0+ o MPL-1.1+ (ver el fichero `license` de esa carpeta),
leído con la biblioteca `spylls` (Hunspell en Python puro, MIT).

# VeriFactu — alcance y plan

> **Estado: Fase 1 y Fase 2 hechas y probadas de verdad contra el entorno de
> preproducción de la AEAT** (2026-09-17), con el certificado real del taller.
> Sigue **desactivado por defecto** en cualquier instalación nueva. Fecha objetivo
> para pasar a producción: **julio de 2027**. Modalidad: **VERI\*FACTU** (envío a la
> AEAT). Falta: confirmar los códigos IGIC con el asesor si hiciera falta, y que
> confirme la fecha límite y la declaración responsable antes de pasar a producción.

## Estado actual (Fase 1, v1.23.0)

- Módulo [`taller/verifactu.py`](../taller/verifactu.py). Se activa en
  *Datos de mi taller → VeriFactu* (`Desactivado` / `VERI*FACTU`). Por defecto,
  desactivado: el programa funciona igual que antes.
- Con VeriFactu activo:
  - cada factura emitida genera un **registro de alta** en `registro_facturacion` con
    **huella SHA-256 encadenada** (campo `Huella` = hash del registro anterior);
  - anular una factura genera un **registro de anulación** encadenado;
  - la factura sale en PDF con el **código QR** de cotejo de la AEAT y la leyenda
    **VERI\*FACTU**;
  - se registran **eventos** (arranque, cierre, cambio de configuración, cada registro)
    en la tabla `evento`.
- *Archivo → VeriFactu: estado del registro…* muestra el modo, el nº de registros, el
  resultado de **verificar la integridad de la cadena** de huellas y los últimos eventos.
- **Todavía NO se envía nada a la AEAT** (eso es la Fase 2).

⚠️ La composición exacta de la huella (`verifactu.huella_alta` / `huella_anulacion`), los
tipos de factura y las URL de cotejo están tomados de la Orden HAC/1177/2024, pero **hay
que validarlos campo a campo contra la documentación vigente de la AEAT y su entorno de
preproducción antes de la Fase 2/3**. Las funciones están aisladas para poder ajustarlas
sin tocar el resto.

## Contexto

- Base legal: Ley 11/2021 antifraude → RD 1007/2023 (Reglamento VeriFactu) →
  Orden HAC/1177/2024 (especificación técnica: formato de registro, huella, XML, eventos).
- **Canarias → VeriFactu** (los registros van a la AEAT aunque el impuesto sea IGIC).
  TicketBAI es solo País Vasco y Navarra.
- Este software es de desarrollo propio para un único taller → el taller asume la
  **declaración responsable** de cumplimiento.

## Modalidad elegida (provisional): VERI\*FACTU (envío a la AEAT)

Menos riesgo de incumplimiento que el modo local firmado. Cada registro se remite a la
AEAT por servicio web en el momento de emitir la factura.

## Requisitos

1. **Registro de facturación** por cada alta y cada anulación de factura, con campos
   normalizados (NIF emisor, serie+número, fecha, desglose por tipo, total, tipo de
   sistema, identificación del software: nombre, versión, NIF del desarrollador).
2. **Huella SHA-256 encadenada**: cada registro incluye el hash del anterior.
3. **Marca de tiempo** de cada registro.
4. **Código QR** en la factura (PDF e impresa) con enlace a la sede de la AEAT + leyenda
   "Factura verificable en la sede electrónica de la AEAT" / "VERI\*FACTU".
5. **Registro de eventos**: arranque, cierre, cambios de configuración, incidencias.
6. **Envío por servicio web** (XML/SOAP) con **certificado electrónico** del emisor;
   cola offline con reintentos si no hay conexión.

## Lo que ya está resuelto en el software

- Numeración correlativa por serie y año, sin reutilizar números.
- Facturas no borrables, solo anulables (motivo + marca ANULADO).
- Dinero con `Decimal` y redondeo fiscal; desglose por tipo impositivo.
- Esquema SQLite versionado con migraciones (`taller/database.py`).

## Plan por fases

### Fase 1 — base local (no depende de la AEAT ni del certificado) — ✅ HECHA
- ✅ Tablas `registro_facturacion` y `evento` (SCHEMA 11).
- ✅ Cálculo de la huella (`verifactu.huella_alta` / `huella_anulacion`) — pendiente de
  validar cada campo contra la AEAT.
- ✅ Encadenado al crear/anular una factura (`repository.crear_documento` /
  `anular_documento`).
- ✅ QR + leyenda en `pdf_export.py` (solo facturas, solo con VeriFactu activo).
- ✅ Registro de eventos (arranque, cierre, config, cada registro) + `verificar_cadena`.
- ✅ *Datos de mi taller → VeriFactu* y *Archivo → VeriFactu: estado del registro…*.

### Fase 2 — integración AEAT en pruebas — 🟡 XML VALIDADO, FALTA LA PRUEBA REAL
- ✅ Generación del XML `RegFactuSistemaFacturacion` (alta/anulación) en
  [`taller/verifactu_xml.py`], **validado contra los XSD oficiales** de la AEAT
  (`SuministroLR.xsd` + `SuministroInformacion.xsd`, IDVersion 1.0), que se guardan en
  [`taller/resources/verifactu_xsd/`].
- ✅ Espacios de nombres correctos: `RegistroAlta` / `RegistroAnulacion` y todos sus hijos
  en `SuministroInformacion`; solo `RegFactuSistemaFacturacion` / `Cabecera` /
  `RegistroFactura` en `SuministroLR`.
- ✅ Endpoints y `SOAPAction` (vacío) confirmados con `SistemaFacturacion.wsdl`.
- ✅ Validación XSD en local antes de enviar (biblioteca `xmlschema`, opcional).
- ✅ *Archivo → VeriFactu: ver el XML de una factura (diagnóstico)…* — genera el
  mensaje sin enviarlo, para que el asesor lo revise.
- ✅ Cliente del servicio web con **certificado de cliente** (.p12/.pfx) en
  [`taller/verifactu_envio.py`] — conexión TLS, sin firma XAdES (modalidad VERI\*FACTU).
- ✅ Cola: `registro_facturacion.estado_envio` + `csv`, `respuesta`, `enviado_en`,
  `intentos` (SCHEMA 12). Envío automático al emitir/anular y al arrancar, más
  *Archivo → VeriFactu: enviar registros pendientes*.
- ✅ Config en *Datos de mi taller → VeriFactu*: modo, certificado + contraseña,
  **Probar conexión**.
- ✅ Parseo de la respuesta (EstadoEnvio, CSV, estado por registro).

**✅ Prueba real hecha (2026-09-17)**, con el certificado `.p12` real del taller contra
`https://prewww1.aeat.es/wlpl/TIKE-CONT/ws/SistemaFacturacion/VerifactuSOAP`:

- Conexión TLS con el certificado: correcta.
- Envío SOAP de un registro de alta real (`FAC-2026-0007`): la AEAT lo procesó y
  devolvió CSV (`A-8TBAWB7EGBJU3P`) — el envío llega y se interpreta bien.
- Encontrados y corregidos dos fallos gracias a la prueba real:
  1. El **NIF** se guarda en *Datos de mi taller* tal cual lo escribe el usuario
     (p. ej. `B-22438311`, con guion), pero los XSD de la AEAT exigen exactamente
     9 caracteres sin separadores. Ahora se limpia (`verifactu.limpiar_nif`) tanto
     al calcular/guardar un registro nuevo como al generar el XML (para que los ya
     guardados sin limpiar también salgan bien). Antes de este arreglo, la
     validación XSD local ya lo habría avisado si se hubiera probado con el
     asistente de diagnóstico — que también salió limpio en cuanto se corrigió.
  2. Una vez limpio el NIF en el XML, la AEAT rechazó la huella del primer envío
     porque esa huella concreta se había calculado *antes* del arreglo (con el NIF
     sucio). La AEAT devuelve en el error la cadena exacta que espera para
     calcular la huella — se comprobó a mano que nuestra fórmula (orden de campos,
     SHA-256 en hexadecimal mayúsculas) coincide exactamente con lo que exige la
     AEAT; el problema era solo el valor de entrada, no la fórmula.
  3. Reenviar el mismo número de factura ya aceptado devuelve `Incorrecto 3000
     Registro de facturación duplicado` — esperable y correcto: la AEAT ya tenía
     ese número registrado desde el primer intento. Para otra prueba de extremo a
     extremo limpia (sin avisos) hace falta un número de factura que no se haya
     enviado antes.

**PENDIENTE antes de pasar a producción:**
1. Confirmar los códigos **IGIC**: `ClaveRegimen` (ahora `01`) y `CalificacionOperacion`
   (ahora `S1`) con el asesor — la prueba real no dio ningún error sobre estos
   campos, pero conviene una confirmación explícita antes de operar en real.
2. Confirmar si el software necesita **declaración responsable** presentada antes de
   operar en real, y la fecha límite (asesor).

### Fase 3 — producción
- Carga y gestión del certificado electrónico (PIN, aviso de caducidad).
- Registro de eventos completo.
- Validación final y paso a producción.
- Documentación para la declaración responsable.

## Notas de implementación

- Mantener todo esto **desactivado por defecto** hasta Fase 3, con un ajuste en
  *Datos de mi taller* → "Facturación VeriFactu" (desactivado / preproducción / producción).
- No romper la numeración ni el flujo actual de facturas mientras se desarrolla.
- Las facturas emitidas antes de activar VeriFactu quedan como están (no se re-registran).

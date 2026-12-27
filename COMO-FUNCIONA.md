# Cómo funciona

Este documento sigue un comprobante desde que cae en la carpeta `entrada/` hasta que queda en el Excel, y explica
por qué cada pieza está hecha así.

## 1. El problema

Una empresa recibe cientos de facturas y boletas al mes: PDF del sistema del proveedor, escaneos y fotos tomadas con
el celular. Alguien las transcribe a mano. Un modelo de visión puede leerlas, pero **se equivoca a veces y no avisa**:
un 3 leído como 8 en un monto se ve igual de seguro que una lectura perfecta.

La idea central del proyecto: **el modelo lee, el código verifica**. Un comprobante peruano trae redundancia
(el RUC tiene dígito verificador, el total debe ser la suma de lo anterior) y esa redundancia permite detectar casi
todos los errores de lectura sin saber cuál es el valor correcto.

## 2. Recorrido de un archivo

```text
entrada/C0007.pdf
  │  n8n (cada minuto): lee los archivos de entrada/ y los envía uno por uno
  ▼
POST /api/comprobantes  (multipart, campo "archivo")
  │  1. extensión permitida y tamaño ≤ 10 MB                        → 415 / 413
  │  2. huella SHA-256: ¿ya se cargó?                               → 409 comprobante-duplicado
  │  3. abrir: PDF → primera página a imagen (pypdfium2); foto → girar según EXIF
  │  4. reducir a 1600 px de lado mayor y enviar a Ollama con el esquema JSON
  │  5. normalizar formatos (fechas, montos "1.234,56", RUC con espacios)
  │  6. reglas → lista de observaciones
  │  7. (opcional) segunda lectura si no hubo observaciones
  │  8. guardar: imagen en disco, datos + lo que leyó el modelo + observaciones en PostgreSQL
  ▼
201 {estado: VALIDADO | REVISAR, observaciones: [...]}
  │
  ▼  n8n: VALIDADO → procesados/ · REVISAR → revisar/ · error 5xx → se queda en entrada/ y se reintenta
salida/comprobantes.xlsx  (se regenera con el CSV de la API en cada ejecución)
```

## 3. La lectura (`services/extraccion.py`, `services/prompts.py`)

- **Salida estructurada.** Ollama recibe un JSON Schema en `format`: el modelo no puede responder texto libre ni
  inventar claves. Todos los campos son obligatorios pero aceptan `null`: así el modelo dice "no lo veo" en vez de inventar.
- **Las instrucciones piden copiar, no calcular.** "Copia los montos tal como están impresos; no los recalcules".
  Si el modelo corrigiera un total mal impreso, el error del proveedor pasaría desapercibido.
- **Temperatura 0** y `num_ctx` 8192 (la imagen ocupa ≈2000 tokens).
- **Normalización, no corrección** (`services/normalizacion.py`). Convierte formatos (`16/10/2026` → `2026-10-16`,
  `S/ 1,234.50` → `1234.5`; si el modelo copia `F001-00062809` en la serie, queda `F001`, y en el número, `00062809`).
  Nunca cambia un valor por otro:
  si la fecha no existe, queda tal cual y la regla la marca.

## 4. Reglas de validación

Viven en `services/validacion.py`. Si alguna falla, el comprobante va a `REVISAR` con una observación por problema
(`{campo, codigo, mensaje}`), que la pantalla muestra junto al campo.

| Código | Qué comprueba |
|---|---|
| `campo-faltante` | Tipo, serie, número, fecha de emisión, RUC y razón social del emisor, moneda y total no pueden faltar |
| `ruc-invalido` | El RUC del emisor tiene 11 dígitos, prefijo válido (10, 15, 16, 17, 20) y dígito verificador correcto (módulo 11) |
| `documento-cliente-invalido` | Factura: RUC válido del cliente. Boleta: DNI de 8 dígitos, RUC válido o vacío ("clientes varios") |
| `serie-invalida` | 4 caracteres: F… para facturas, B… para boletas |
| `numero-invalido` | De 1 a 8 dígitos |
| `fecha-invalida` | Fecha real; la emisión no puede ser futura; el vencimiento, hasta un año después de hoy |
| `vencimiento-anterior` | El vencimiento no puede ser anterior a la emisión |
| `sin-items` / `item-incompleto` | Al menos un ítem, y cada uno con cantidad, valor unitario e importe |
| `importe-item` | cantidad × valor unitario = importe |
| `suma-items` | Suma de importes = op. gravada |
| `igv-no-cuadra` | IGV = 18 % de la op. gravada |
| `total-no-cuadra` | Op. gravada + IGV = total |
| `lecturas-distintas` | Las lecturas de los dos modelos no coinciden (ver sección 5) |
| `varias-paginas` | El PDF tiene más de una página: solo se lee la primera |
| `imagen-apaisada` | La imagen es más ancha que alta (1.25×): puede estar girada o traer dos comprobantes |

Las sumas aceptan 2 céntimos de diferencia (`TOLERANCIA_SOLES`) por redondeos del proveedor.

**Lo que las reglas no pueden ver.** Un error en un texto ("millar" leído "milar"), en una fecha que sigue siendo
posible o en un número de comprobante que sigue teniendo 8 dígitos no rompe ninguna suma. Son los **errores silenciosos**:
el comprobante se valida solo con un dato mal. Para eso está la segunda lectura.

## 5. Segunda lectura

Si la primera lectura (`qwen2.5vl:7b`) pasa todas las reglas, **otro modelo** (`SEGUNDA_LECTURA_MODELO`,
`qwen3-vl:8b-instruct`) lee la misma imagen y se comparan las dos campo por campo: textos sin tildes ni puntos
("S.A.C." = "SAC"), números sin ceros a la izquierda ("00062809" = "62809") y montos como números. Si difieren, va a
revisión con `lecturas-distintas` y la lista de campos.

- **Por qué otro modelo y no el mismo dos veces.** Con temperatura 0, el mismo modelo repite el mismo error. Se probó
  leer de nuevo con la imagen a 1200 px: atrapó 1 de 2 errores pero generó 9 falsas alarmas (a menor resolución lee
  peor). Dos modelos distintos fallan en sitios distintos: en las evals, uno leyó "milar" donde decía "millar" y el otro
  "balanza" donde decía "palanca", y nunca coincidieron en el error.
- Se queda la primera lectura: la segunda solo sirve para dudar.
- Lo que ya va a `REVISAR` no se relee: lo verá una persona de todos modos.
- Cuesta ≈1.8× el tiempo de lo que se valida solo y algo más de comprobantes a revisión. A cambio, lo que se valida
  solo es confiable (ver [evals/README.md](evals/README.md)). Con `SEGUNDA_LECTURA_MODELO=` (vacío) se desactiva.

## 6. Estados

```text
                ┌──────────── corrección que cuadra ───────────┐
   carga ──▶ VALIDADO ◀──────────────────────────────▶ REVISAR ┘
                │  aprobar             aprobar  │
                ▼                               ▼
             APROBADO ──"quitar aprobación"──▶ (VALIDADO o REVISAR según sus observaciones)
   cualquiera ──anular──▶ ANULADO ──reactivar──▶ (VALIDADO o REVISAR)
```

- No hay DELETE: anular es reversible y queda la historia.
- Corregir (`PATCH /{id}`) guarda cada campo cambiado en `correcciones` (valor anterior y nuevo) y vuelve a validar.
  Un APROBADO corregido sigue APROBADO.
- `datos_modelo` guarda lo que respondió el modelo sin tocar: sirve para auditar y para medir cuánto se corrige.

## 7. n8n (`n8n/flujo-comprobantes.json`)

| Nodo | Qué hace |
|---|---|
| Cada minuto | Disparador por tiempo. Un vigilante de carpetas no recibe eventos en volúmenes de Docker Desktop en Windows. |
| Leer archivos de entrada | `/archivos/entrada/*.{pdf,png,jpg,jpeg,webp}` |
| Enviar al extractor | `POST http://api:8000/api/comprobantes`, uno a la vez, sin cortar el flujo si la API responde error |
| Decidir carpeta | VALIDADO o APROBADO → `procesados`; REVISAR o rechazado → `revisar`; duplicado → según el estado del que ya estaba; 5xx o sin respuesta → no se mueve. El archivo movido se llama `<id>-<nombre>` para que dos con el mismo nombre no se pisen |

**Lotes grandes.** n8n revisa la carpeta cada minuto y un lote puede tardar más, así que la ejecución siguiente vuelve a mandar los archivos que siguen en `entrada/`. La API reconoce el archivo por su huella: si ya se está leyendo, la copia espera a que termine y responde 409 duplicado, sin pasar otra vez por el modelo. Sin esto, en una prueba con 13 PDF hubo 15 lecturas repetidas por cada 7 comprobantes guardados.
| Mover archivo | Un solo comando (`cp` + `rm`) para todos los archivos |
| Descargar resumen CSV → Leer CSV → Ordenar columnas → Convertir a Excel → Guardar Excel | `salida/comprobantes.xlsx` |

"Execute Command" viene desactivado en n8n 2.x; el compose lo habilita con `NODES_EXCLUDE` (dejando fuera solo el
vigilante de carpetas) y limita el acceso a archivos a `/archivos`.

## Seguridad: qué se desconfía

El archivo, su nombre y todo lo que "lee" el modelo son entradas ajenas:

- El archivo se guarda con su huella SHA-256 como nombre; el nombre original solo se muestra, nunca forma una ruta.
- Solo se decodifican PNG, JPEG, WEBP y PDF, con un tope de 120 megapíxeles (bombas de descompresión).
  Del PDF se renderiza la primera página al tamaño que ve el modelo, de a un PDF a la vez (PDFium no admite hilos).
- Lo que responde el modelo se guarda sin límites de largo (para poder corregirlo), quitando solo lo que la base
  no admite (bytes nulos, infinitos). Lo que envía una persona sí tiene límites (`DatosIn`).
- En el CSV, las celdas que empiezan con `= + - @` llevan un apóstrofo delante para que Excel no las ejecute.
- El front se sirve con CSP y sin permitir que lo enmarquen. La API no tiene usuarios ni contraseña:
  los puertos del compose solo escuchan en `127.0.0.1`.

## 8. Los datos de prueba (`scripts/generar_comprobantes.py`)

No se usan comprobantes reales. El generador crea facturas (65 %) y boletas (35 %) con:

- Emisores y clientes inventados con RUC de dígito verificador correcto; DNI o "clientes varios" en boletas.
- 1 a 8 ítems de un catálogo, soles (85 %) o dólares, IGV 18 %, monto en letras.
- Dos diseños de página y varias fuentes, para que el modelo no memorice una plantilla.
- **Tres niveles**: limpio (PDF o PNG), escaneado (gris, ruido, leve giro) y foto (perspectiva, sombra, JPEG).
- **Un 10 % inconsistente a propósito**: IGV o total mal impresos. El sistema debe mandarlos a revisión.
- Junto a cada archivo, un `.json` con la respuesta correcta: así se mide sin revisar a mano.

## 9. Cómo se mide

`evals/evaluar.py` pasa cada comprobante por el mismo pipeline de la API (sin base de datos) y compara con la respuesta
correcta. Métricas:

| Métrica | Qué responde |
|---|---|
| Precisión por campo | De todos los campos leídos, ¿cuántos están bien? |
| Docs exactos | ¿Cuántos comprobantes salieron sin ningún error? |
| Automatizados | ¿Cuántos se validaron solos (sin intervención)? |
| **Errores silenciosos** | Validados solos **con algún dato mal**. Es la métrica que importa: nadie los revisará. |
| Confiabilidad de lo validado | De lo que se validó solo, ¿qué fracción está perfecta? |
| Falsas alarmas | Leídos perfectos, pero enviados a revisión |
| Inconsistentes detectados | De los que traían montos mal impresos, ¿cuántos fueron a revisión? |

Hay dos conjuntos: **ajuste** (60, para decidir cambios) y **reserva** (150, otra semilla, solo para la medición
final). Resultados y aprendizajes en [evals/README.md](evals/README.md).

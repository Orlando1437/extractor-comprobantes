# 🧾 extractor-comprobantes

[![CI](https://github.com/Orlando1437/extractor-comprobantes/actions/workflows/ci.yml/badge.svg)](https://github.com/Orlando1437/extractor-comprobantes/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-shadcn%2Fui-61DAFB?logo=react&logoColor=black)
![n8n](https://img.shields.io/badge/n8n-automatización-EA4B71?logo=n8n&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-qwen2.5vl%20%2B%20qwen3--vl-000000?logo=ollama&logoColor=white)

**De la foto de una factura a datos listos para contabilidad, sin escribir a mano.** Un modelo de visión local lee
facturas y boletas electrónicas peruanas (PDF, escaneo o foto con el celular). El código **no confía en el modelo**:
comprueba el dígito verificador del RUC, que los ítems sumen, que el IGV sea el 18 % y que el total cuadre. Lo que cuadra
se valida solo; lo que no, va a una bandeja donde una persona lo corrige mirando la imagen al lado.

> *Invoice extraction with a local vision LLM (Ollama, structured JSON output) plus deterministic validation rules
> (RUC check digit, line sums, 18 % VAT, totals). n8n watches a folder, a React/shadcn screen handles the review queue.
> FastAPI + PostgreSQL. Measured with its own evals on synthetic Peruvian invoices.*

![Demo: la bandeja con los comprobantes leídos, el filtro de los que hay que revisar y el detalle donde la regla explica por qué el total no cuadra](docs/img/demo.gif)

*Comprobante de prueba con el total mal impreso a propósito: leído en 19 s y enviado a revisar por la regla del total.*

```text
 entrada/F001-00062809.pdf ──n8n──▶ API ──▶ qwen2.5vl:7b ──▶ reglas ──▶ qwen3-vl confirma ──┬─▶ VALIDADO → procesados/   + salida/comprobantes.xlsx
                                                                                           └─▶ REVISAR  → revisar/      + bandeja de revisión
                                                                                                 "Op. gravada + IGV = 13 038.52, pero el total dice 13 039.52."
```

Todos los comprobantes son **ficticios** (empresas, RUC y montos inventados por `scripts/generar_comprobantes.py`)
y llevan la marca "DOCUMENTO FICTICIO".

---

## ✨ Qué hace

- **Lee facturas y boletas** en PDF, PNG, JPG o WEBP con un modelo de visión local (Ollama, salida JSON con esquema).
- **Valida con reglas, no con el modelo**: RUC (dígito verificador), DNI/RUC del cliente, serie F/B, fechas,
  importe de cada ítem, suma de ítems, IGV 18 % y total. Las sumas las hace el código: el modelo solo copia.
- **Segunda lectura con otro modelo**: lo que pasó todas las reglas lo vuelve a leer `qwen3-vl:8b-instruct`; si las dos
  lecturas no coinciden en algún campo, va a revisión. Atrapa los errores que ninguna suma detecta (una palabra mal leída):
  dos modelos distintos rara vez se equivocan en lo mismo.
- **Bandeja de revisión** (React + shadcn/ui): la imagen al lado del formulario, los campos con problema resaltados,
  "el modelo leyó" frente a lo corregido, historial de correcciones, aprobar, anular y exportar CSV.
- **Automatización con n8n**: deja archivos en `entrada/`; cada minuto se envían a la API, se mueven a `procesados/`
  o `revisar/` y se actualiza `salida/comprobantes.xlsx`.
- **Sin duplicados**: el mismo archivo (huella SHA-256) no se carga dos veces.
- **Medido**: [evals/](evals/README.md) con 210 comprobantes generados con su respuesta correcta, en tres niveles de
  dificultad (limpio, escaneado, foto) y un 10 % con montos mal impresos a propósito.

## 📊 Resultados

Medido en **150 comprobantes de reserva** (nunca usados para ajustar), un tercio fotos y escaneos:

| | Campos bien leídos | Se validan solos | Validados con algún error | Inconsistentes detectados |
|---|---|---|---|---|
| Una lectura (qwen2.5vl:7b) | 99.58 % | 92.7 % | **18 de 139** | 10/10 |
| **Con segunda lectura (qwen3-vl confirma)** | 99.58 % | 77.3 % | **0 de 116** | 10/10 |

- **Lo que se valida solo está bien**: 0 errores en 116 (y 0 en 45 del conjunto de ajuste). El resto va a la bandeja,
  donde una persona lo revisa con la imagen al lado y los campos dudosos marcados.
- Las reglas atrapan todo lo numérico (montos, RUC, fechas); la segunda lectura atrapa los textos mal leídos.
- 18 s por comprobante (mediana) con los dos modelos en una RTX 5060 Ti de 16 GB.
- Con 116 casos sin error, la cota del error real es < 2.6 % (no un 99.9 % demostrado): ver [evals/README.md](evals/README.md#medición-final-reserva-150-comprobantes-nunca-usados-para-ajustar).

Detalle, comparación de modelos y qué aprendí: [evals/README.md](evals/README.md).

## 🏗️ Arquitectura

```text
 carpeta entrada/ ──▶ n8n (:5679) ──multipart──▶ FastAPI (:8045) ──imagen + esquema JSON──▶ Ollama qwen2.5vl:7b (GPU)
                        │                          │  normalización → reglas → segunda lectura (qwen3-vl) → VALIDADO / REVISAR
 React + shadcn (:5176) ┼──────────REST───────────▶│
                        │                          └──▶ PostgreSQL (:5435)  comprobantes, lo que leyó el modelo, correcciones
                        └──▶ procesados/ · revisar/ · salida/comprobantes.xlsx
```

Explicación paso a paso en [COMO-FUNCIONA.md](COMO-FUNCIONA.md).

## 🚀 Levantarlo

Requisitos: Docker y un Ollama con `qwen2.5vl:7b` y `qwen3-vl:8b-instruct` (≈12 GB de VRAM los dos; con 8 GB,
desactivar la segunda lectura con `SEGUNDA_LECTURA_MODELO=`). Por defecto usa el Ollama del proyecto
[rag-api-ollama](https://github.com/Orlando1437/rag-api-ollama) (`:11435`, con GPU); para otro, cambiar `OLLAMA_URL`.

```bash
cp .env.example .env                                  # cambiar DB_PASSWORD
docker compose up -d --build
docker exec rag-ollama ollama pull qwen2.5vl:7b       # si aún no están
docker exec rag-ollama ollama pull qwen3-vl:8b-instruct

# flujo de n8n (una vez)
docker exec extractor-n8n n8n import:workflow --input=/flujos/flujo-comprobantes.json
docker exec extractor-n8n n8n publish:workflow --id=flujoComprobante
docker restart extractor-n8n

# comprobantes de prueba (el generador usa Pillow y numpy)
pip install pillow numpy
python scripts/generar_comprobantes.py --cantidad 20 --salida datos/comprobantes/demo
cp datos/comprobantes/demo/*.pdf entrada/             # en un minuto pasan a procesados/ o revisar/
```

En Git Bash (Windows), anteponer `MSYS_NO_PATHCONV=1` a los `docker exec` para que no convierta `/flujos` en una ruta de Windows.

| Servicio | URL |
|---|---|
| Bandeja de revisión | http://localhost:5176 |
| API (docs) | http://localhost:8045/docs |
| Health | http://localhost:8045/health (base, Ollama y segunda lectura) |
| n8n | http://localhost:5679 |

Los puertos solo escuchan en `127.0.0.1`: la API no pide contraseña, así que no se abre a la red local.

## 📡 Endpoints

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/health` | Estado de la base, de Ollama y del modelo de la segunda lectura |
| POST | `/api/comprobantes` | Sube un archivo (`archivo`, multipart) → lo lee, valida y guarda |
| GET | `/api/comprobantes` | Lista paginada (`estado`, `buscar`; los anulados no salen salvo que se pidan) |
| GET | `/api/comprobantes/resumen` | Cantidad por estado y total aceptado por moneda |
| GET | `/api/comprobantes/exportar` | CSV (con BOM, abre bien en Excel) |
| GET | `/api/comprobantes/{id}` | Detalle: datos, lo que leyó el modelo, observaciones y correcciones |
| GET | `/api/comprobantes/{id}/imagen` | La imagen (los PDF se devuelven como PNG) |
| PATCH | `/api/comprobantes/{id}` | Guarda una corrección (se registra campo por campo) y vuelve a validar |
| PATCH | `/api/comprobantes/{id}/estado` | `APROBADO`, `ANULADO` o `REVISAR` (no hay DELETE) |

Contrato completo en [docs/contrato-api.md](docs/contrato-api.md); errores RFC 9457 en [docs/errores.md](docs/errores.md).

## ⚙️ Configuración (variables de la API)

| Variable | Por defecto | Para qué |
|---|---|---|
| `OLLAMA_URL` / `OLLAMA_MODELO` | `http://host.docker.internal:11435` / `qwen2.5vl:7b` | Modelo de visión |
| `OLLAMA_TIMEOUT_SEGUNDOS` | `180` | Tiempo máximo por lectura |
| `IMAGEN_MAX_LADO` | `1600` | Píxeles del lado mayor que ve el modelo |
| `SEGUNDA_LECTURA_MODELO` | `qwen3-vl:8b-instruct` en el compose | Modelo que confirma lo que se validaría solo (vacío = desactivada) |
| `TOLERANCIA_SOLES` | `0.02` | Diferencia aceptada en sumas por redondeo |
| `ARCHIVOS_MAX_MB` | `10` | Tamaño máximo por archivo |

## 🧱 Estructura

```text
service/src/app/    FastAPI: clients (ollama), services (extraccion, imagen, prompts, normalizacion, validacion,
                    comprobante_service), routers, models, schemas, exceptions   + migraciones Alembic
front/              React + Vite + TypeScript + Tailwind v4 + shadcn/ui (bandeja, detalle con imagen, modo claro/oscuro)
n8n/                Flujo: carpeta de entrada → API → procesados / revisar + Excel
evals/              Evaluación (métricas por campo, errores silenciosos, reporte HTML)
scripts/            Generador de comprobantes ficticios (limpio, escaneado, foto)
docs/               Contrato de la API y errores
```

## ✅ Pruebas

```bash
cd service/src
../.venv/Scripts/python -m pytest          # Ollama simulado; archivos reales del generador (imagen y PDF)
../.venv/Scripts/python -m pyflakes app migraciones tests
cd ../.. && service/.venv/Scripts/python -m pytest evals/tests
cd front && npm test && npm run lint && npm run build

# Seguridad (los mismos pasos que el CI)
service/.venv/Scripts/pip-audit -r service/src/requirements.txt --ignore-vuln CVE-2026-137940
service/.venv/Scripts/bandit -r service/src/app -ll
cd front && npm audit --audit-level=high
```

## 🛠️ Stack

Python 3.12+ · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL 16 · Pillow · pypdfium2 · Ollama (qwen2.5vl, qwen3-vl) · n8n ·
React 19 · Vite · TypeScript · Tailwind CSS v4 · shadcn/ui · Docker Compose · GitHub Actions

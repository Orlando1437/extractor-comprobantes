# extractor-comprobantes

Lee facturas y boletas peruanas con un modelo de visión local (Ollama) y las valida con reglas en código.
Proyecto de portafolio personal: comprobantes ficticios (`scripts/generar_comprobantes.py`), nada de Deltron.

## Servicios (docker compose; puertos elegidos con la skill puertos-docker)
- `extractor-db` postgres:16 :5435 · `extractor-api` :8045 · `extractor-front` :5176 (nginx) · `extractor-n8n` :5679 (n8n 2.44.6).
- Los puertos del compose van atados a `127.0.0.1` (la API no tiene autenticación): no quitarlo.
- Ollama es externo: `rag-ollama` :11435 (GPU) de `rag-api-ollama`. Modelos: `qwen2.5vl:7b` lee, `qwen3-vl:8b-instruct` confirma.
- `.env` raíz = DB_* (gitignored). `service/src/.env` para correr la API fuera de Docker (localhost:5435/11435).
- La API guarda los archivos en el volumen `extractor-archivos` (`/app/archivos`); el Dockerfile crea la carpeta con dueño appuser
  (si no, el volumen nace de root y la carga da 500 por permisos).

## Backend (`service/src/app`, misma convención que rag-api-ollama y asistente-datos-ia)
- core, clients (`ollama`: reintenta una vez los 5xx), dependencies, exceptions, models, schemas, routers, services, utils. Sin `__init__.py`.
- `services/extraccion.extraer`: imagen → Ollama (JSON Schema de `prompts.ESQUEMA`) → `normalizacion` → `validacion`
  → si no hubo observaciones, segunda lectura con OTRO modelo (`SEGUNDA_LECTURA_MODELO`, `dependencies.get_verificador`)
  y `diferencias()`. No usa la base: lo comparten la API y las evals.
  Antes de las reglas, `_avisos_de_formato`: PDF de varias páginas o imagen apaisada → REVISAR (solo se lee un comprobante).
- `normalizacion`: solo formatos, nunca cambia un valor por otro. `validacion`: reglas → observaciones `{campo, codigo, mensaje}`.
- `schemas.Datos` tiene largos holgados (40) a propósito: un RUC mal leído se guarda y la regla lo marca; las columnas
  de búsqueda (`serie`, `numero`, `emisor_ruc`…) se recortan en `comprobante_service._aplicar`.
- `schemas.Datos` es la salida (sin límites, para poder mostrar lo que el modelo leyó mal); lo que entra usa `DatosIn`.
  PDFium va detrás de un candado en `services/imagen.py` (no admite hilos). CSP del front: `front/cabeceras.conf`.
- Nueva regla → código en la tabla de COMO-FUNCIONA.md. Nuevo código de error → sección en `docs/errores.md`.
- Cambiar el prompt o una regla → correr las evals de ajuste.

## n8n (`n8n/flujo-comprobantes.json`)
- Cada minuto (los vigilantes de carpeta no reciben eventos en bind mounts de Docker Desktop Windows).
- "Decidir carpeta" devuelve UN ítem con todos los movimientos (`cp` + `rm`; `mv` avisa por el dueño entre montajes).
  El destino es `<id>-<nombre>` (sin id: `<fecha-hora>-<nombre>`): dos archivos con el mismo nombre no se pisan.
  Si un lote tarda más de un minuto, la siguiente ejecución reenvía los archivos que quedan: la API los hace esperar
  (`comprobante_service._EN_PROCESO`, un solo proceso uvicorn) y responde 409 duplicado sin volver a llamar al modelo.
  Antes del candado, en un lote de 13 PDF hubo 15 lecturas repetidas por 7 guardadas en 9 minutos.
- Duplicado (409): la API devuelve `data.estado` del existente y se sigue la misma regla de carpetas.
- Después de cambiar el JSON: `import:workflow`, `publish:workflow --id=flujoComprobante` y `docker restart extractor-n8n`.
  En Git Bash: `export MSYS_NO_PATHCONV=1` (si no, `/flujos` se convierte en ruta de Windows).
- Para depurar: copiar `/home/node/.n8n/database.sqlite` (+ `-wal`) y leer `execution_data` (formato "flatted").

## Pruebas (desde service/src, venv en service/.venv, Python 3.14)
- `..\.venv\Scripts\python -m pytest` (base `extractor_test`; OllamaSimulado con `respuesta` o `respuestas` en orden;
  los archivos son comprobantes reales del generador) · `pyflakes app migraciones tests ../../scripts ../../evals` · `alembic check`.
- Front: `cd front && npm test && npm run lint && npm run build`. `npm run mock` levanta una API simulada en :8145.

## Evals (`evals/`, contra el Ollama real, sin base de datos)
- `service/.venv/Scripts/python evals/evaluar.py --conjunto ajuste --modelo qwen2.5vl:7b [--segunda-lectura qwen3-vl:8b-instruct] --etiqueta "..."`.
  Con segunda lectura guarda también `resumen_una_lectura` (cómo habría salido sin ella).
- `datos/comprobantes/ajuste` (60, semilla 2026) para decidir; `reserva` (150, semilla 31337) solo para la medición final.
  Se regeneran con el script (están en .gitignore).
- `--recalificar` vuelve a calificar las corridas guardadas con las reglas actuales sin llamar al modelo.
- Con temperatura 0 las repeticiones salen casi iguales: 1 corrida basta para comparar en ajuste.
- qwen3-vl:8b (el que "piensa") gasta ≈4500 tokens pensando aunque se pida `think:false`: usar `qwen3-vl:8b-instruct`.

## Front (`front/`): React + Vite + TS + Tailwind v4 + shadcn/ui, oxlint, vitest
- Skills de diseño instaladas en `front/.claude/` (impeccable, emil) + `front/skills-lock.json`: en `.gitignore` (decidido con el usuario).

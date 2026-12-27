# Contrato de la API (backend ↔ frontend)

Base: `http://localhost:8045` (en el frontend: `VITE_API_URL`). JSON, textos en español.

- Éxito: `{ "success": true, "message": "...", "data": ... }`
- Error (RFC 9457, `application/problem+json`): `{ "type", "title", "status", "detail", "instance", "success": false, "message", "data" }`.
  Mostrar `title` como encabezado y `detail` como texto. `type` termina en `#<codigo>` (ver `docs/errores.md`).

## Tipos

```ts
type Estado = "VALIDADO" | "REVISAR" | "APROBADO" | "ANULADO"
// VALIDADO: el sistema verificó que todo cuadra · REVISAR: alguna regla falló, lo debe ver una persona
// APROBADO: una persona lo dio por bueno · ANULADO: descartado (no sale en la lista por defecto)

type Item = { descripcion: string | null; cantidad: number | null; valor_unitario: number | null; importe: number | null }

type Datos = {
  tipo: "FACTURA" | "BOLETA" | null
  serie: string | null              // "F001"
  numero: string | null             // "00012345"
  fecha_emision: string | null      // "2026-05-10" (AAAA-MM-DD); si el modelo leyó algo inválido llega tal cual
  fecha_vencimiento: string | null
  emisor_ruc: string | null         // 11 dígitos
  emisor_razon_social: string | null
  cliente_documento: string | null  // RUC (11) o DNI (8)
  cliente_nombre: string | null
  moneda: "PEN" | "USD" | null      // PEN → "S/", USD → "US$"
  items: Item[]
  op_gravada: number | null
  igv: number | null
  total: number | null
}

type Observacion = {
  campo: string      // "emisor_ruc", "total", "items.2" (ítem 2, base 1)... para resaltar el campo en pantalla
  codigo: string     // "ruc-invalido", "igv-no-cuadra", "total-no-cuadra", "suma-items", "importe-item", "campo-faltante",
                     // "documento-cliente-invalido", "serie-invalida", "numero-invalido", "fecha-invalida",
                     // "vencimiento-anterior", "sin-items", "item-incompleto"
  mensaje: string    // listo para mostrar
}

type Comprobante = {                 // fila de la lista
  id: number
  archivo_nombre: string
  estado: Estado
  tipo: string | null; serie: string | null; numero: string | null
  fecha_emision: string | null       // "2026-05-10"
  emisor_ruc: string | null; emisor_razon_social: string | null
  moneda: string | null
  total: string | null               // decimal como texto: "1180.00"
  total_observaciones: number
  creado_en: string                  // ISO 8601 UTC
}

type Correccion = { campo: string; valor_anterior: unknown; valor_nuevo: unknown; creado_en: string }

type ComprobanteDetalle = Comprobante & {
  datos: Datos                       // valores vigentes (corregibles)
  datos_modelo: object               // lo que leyó el modelo, sin cambios (para comparar)
  observaciones: Observacion[]
  correcciones: Correccion[]
  modelo: string                     // "qwen2.5vl:7b"
  segundos: number                   // lo que tardó la extracción
  actualizado_en: string
}

type Pagina<T> = { items: T[]; total: number; limit: number; offset: number }
```

## Endpoints

| Método | Ruta | Cuerpo / parámetros | `data` |
|---|---|---|---|
| GET | `/health` | | `{status: "ok"\|"degradado", database, ollama: {status, modelo}}` (sin envoltura) |
| POST | `/api/comprobantes` | `multipart/form-data`, campo `archivo` (.png .jpg .jpeg .webp .pdf, máx. 10 MB). **Tarda 5–20 s.** | `ComprobanteDetalle` (201) |
| GET | `/api/comprobantes` | `estado?`, `buscar?` (serie, número, RUC, razón social, archivo), `limit` (50), `offset` | `Pagina<Comprobante>` |
| GET | `/api/comprobantes/resumen` | | `{por_estado: {VALIDADO, REVISAR, APROBADO, ANULADO}, total_aceptado: {PEN?: number, USD?: number}}` |
| GET | `/api/comprobantes/exportar` | `estado?` | archivo CSV (descarga directa, no JSON) |
| GET | `/api/comprobantes/{id}` | | `ComprobanteDetalle` |
| GET | `/api/comprobantes/{id}/imagen` | | imagen (PNG/JPEG). Usar como `<img src>` |
| PATCH | `/api/comprobantes/{id}` | `{datos: Datos}` (todos los datos, corregidos) | `ComprobanteDetalle` revalidado |
| PATCH | `/api/comprobantes/{id}/estado` | `{estado: "APROBADO" \| "ANULADO" \| "REVISAR"}` | `ComprobanteDetalle` |

Límites de `PATCH /{id}`: montos y cantidades de 0 a 999 999 999 999; textos de 40 (serie, número, documentos,
fechas), 200 (razón social, nombre) o 300 (descripción) caracteres; hasta 100 ítems; sin campos desconocidos.

Errores que la pantalla debe manejar al subir: `tipo-de-archivo-no-permitido` (415), `archivo-muy-grande` (413),
`archivo-ilegible` (422), `comprobante-duplicado` (409, `data: {id_comprobante, estado}` → ofrecer abrirlo),
`ollama-no-disponible` / `modelo-no-disponible` (503), `respuesta-llm-invalida` (502).
Al corregir: `comprobante-anulado` (409), `datos-invalidos` (422).

`PATCH /estado` con `REVISAR` devuelve el comprobante a la bandeja automática: queda VALIDADO si no tiene observaciones.

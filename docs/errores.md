# Errores de la API (RFC 9457)

Los errores se devuelven como **Problem Details** ([RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)) con el tipo de contenido `application/problem+json`:

```json
{
  "type": "https://github.com/Orlando1437/extractor-comprobantes/blob/main/docs/errores.md#comprobante-duplicado",
  "title": "Comprobante duplicado",
  "status": 409,
  "detail": "Este archivo ya se cargó como el comprobante 12.",
  "instance": "/api/comprobantes",
  "success": false,
  "message": "Este archivo ya se cargó como el comprobante 12.",
  "data": {"id_comprobante": 12, "estado": "VALIDADO"}
}
```

| Campo | Qué es |
|---|---|
| `type` | Identifica el tipo de error: apunta a la sección de este documento. |
| `title` | Nombre corto del tipo de error (siempre igual para el mismo `type`). |
| `status` | Código HTTP. |
| `detail` | Explicación de este caso concreto, para mostrar al usuario. |
| `instance` | Ruta que produjo el error. |
| `success`, `message`, `data` | Extensiones: mantienen el formato `{success, message, data}` de las respuestas exitosas. |

Los errores propios del framework (ruta inexistente, método no permitido, error interno) usan `"type": "about:blank"`.

> **Un comprobante con datos que no cuadran no es un error de la API.** Se guarda con estado `REVISAR` y la lista
> `observaciones` (ver [COMO-FUNCIONA.md](../COMO-FUNCIONA.md#reglas-de-validación)). Los errores de esta página son
> peticiones que no se pudieron atender.

---

## datos-invalidos

**422.** Algún dato de la petición no cumple las reglas (estado no permitido, cantidad negativa, más de 100 ítems…).
`detail` indica el primer campo con problema; `data.errores` trae la lista (`type`, `loc`, `msg`; hasta 50).
También se rechazan los campos desconocidos, los montos fuera de 0 a 999 999 999 999 y los ids fuera de rango.

## comprobante-no-encontrado

**404.** No existe un comprobante con ese id.

## tipo-de-archivo-no-permitido

**415.** El archivo no es una imagen (`.png`, `.jpg`, `.jpeg`, `.webp`) ni un PDF. Se decide por la extensión del nombre.

## archivo-muy-grande

**413.** El archivo supera `ARCHIVOS_MAX_MB` (10 MB por defecto).

## archivo-ilegible

**422.** El archivo tiene una extensión permitida pero no se pudo abrir: está vacío, dañado, es un PDF con contraseña,
su contenido no es PNG, JPEG, WEBP ni PDF, o la imagen supera los 120 megapíxeles.

## imagen-no-disponible

**404.** El comprobante existe, pero su archivo ya no está en el servidor (por ejemplo, se borró el volumen).

## comprobante-duplicado

**409.** Ese mismo archivo (misma huella SHA-256) ya se cargó. `data.id_comprobante` es el comprobante existente y
`data.estado` su estado actual: el front ofrece abrirlo y el flujo de n8n lo usa para decidir la carpeta.

## comprobante-anulado

**409.** Se intentó corregir un comprobante anulado. Primero hay que reactivarlo (`PATCH /{id}/estado` con `REVISAR`).

## ollama-no-disponible

**503.** No se pudo conectar con Ollama o tardó más de `OLLAMA_TIMEOUT_SEGUNDOS` (180 por defecto). Revisa que esté encendido y usando la GPU.

## modelo-no-disponible

**503.** El modelo de `OLLAMA_MODELO` no está descargado. `data.modelo` dice cuál; se descarga con `ollama pull <modelo>`.

## respuesta-llm-invalida

**502.** El modelo respondió algo que no es el JSON pedido (texto suelto, JSON cortado). La API ya reintenta una vez
los errores 5xx de Ollama; si persiste, probar otro modelo.

export const EXTENSIONES = ['.png', '.jpg', '.jpeg', '.webp', '.pdf']
export const MAX_BYTES = 10 * 1024 * 1024

/** Rechaza antes de subir lo que el servidor rechazaría de todos modos. */
export function revisarArchivo(archivo: { name: string; size: number }) {
  const nombre = archivo.name.toLowerCase()
  if (!EXTENSIONES.some((e) => nombre.endsWith(e))) {
    return { titulo: 'Tipo de archivo no permitido', detalle: 'Solo se aceptan imágenes (.png, .jpg, .jpeg, .webp) y PDF.' }
  }
  if (archivo.size > MAX_BYTES) return { titulo: 'Archivo muy grande', detalle: 'El archivo supera el máximo de 10 MB.' }
  if (archivo.size === 0) return { titulo: 'Archivo vacío', detalle: 'El archivo no tiene contenido.' }
  return null
}

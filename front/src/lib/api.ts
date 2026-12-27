import type { Comprobante, ComprobanteDetalle, Datos, Estado, Pagina, Resumen, Salud } from '@/types'

export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8045').replace(/\/+$/, '')

/** Error de la API con el formato RFC 9457 (title + detail). */
export class ApiError extends Error {
  readonly titulo: string
  readonly detalle: string
  readonly status: number | null
  /** Lo que va después de `#` en `type`: `comprobante-duplicado`, `datos-invalidos`... */
  readonly codigo: string | null
  readonly data: unknown

  constructor(
    titulo: string,
    detalle: string,
    status: number | null = null,
    codigo: string | null = null,
    data: unknown = null,
  ) {
    super(`${titulo}: ${detalle}`)
    this.name = 'ApiError'
    this.titulo = titulo
    this.detalle = detalle
    this.status = status
    this.codigo = codigo
    this.data = data
  }
}

export function comoApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error
  return new ApiError('Algo salió mal', error instanceof Error ? error.message : String(error))
}

export function esCancelacion(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

export async function errorDeRespuesta(respuesta: Response): Promise<ApiError> {
  const cuerpo = (await respuesta.json().catch(() => null)) as Record<string, unknown> | null
  const texto = (valor: unknown) => (typeof valor === 'string' && valor ? valor : null)
  return new ApiError(
    texto(cuerpo?.title) ?? `Error ${respuesta.status}`,
    texto(cuerpo?.detail) ?? texto(cuerpo?.message) ?? 'El servidor no pudo completar la solicitud.',
    respuesta.status,
    texto(cuerpo?.type)?.split('#')[1] ?? null,
    cuerpo?.data ?? null,
  )
}

/** Id del comprobante ya cargado, si el error es un duplicado. */
export function idDuplicado(error: ApiError): number | null {
  if (error.codigo !== 'comprobante-duplicado') return null
  const id = (error.data as { id_comprobante?: unknown } | null)?.id_comprobante
  return typeof id === 'number' ? id : null
}

async function pedir(ruta: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(`${API_URL}${ruta}`, init)
  } catch (error) {
    if (esCancelacion(error)) throw error
    throw new ApiError(
      'Sin conexión con el servidor',
      `No se pudo conectar con ${API_URL}. Comprueba que el backend esté encendido.`,
    )
  }
}

async function pedirDatos<T>(ruta: string, init?: RequestInit): Promise<T> {
  const respuesta = await pedir(ruta, init)
  if (!respuesta.ok) throw await errorDeRespuesta(respuesta)
  const cuerpo = (await respuesta.json().catch(() => null)) as { data?: T } | null
  if (cuerpo?.data === undefined) {
    throw new ApiError('Respuesta no válida', 'El servidor respondió con un formato inesperado.')
  }
  return cuerpo.data
}

const conJson = (cuerpo: unknown): RequestInit => ({
  method: 'PATCH',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(cuerpo),
})

export type Filtros = { estado: Estado | ''; buscar: string; limit: number; offset: number }

export function rutaLista({ estado, buscar, limit, offset }: Filtros): string {
  const parametros = new URLSearchParams()
  if (estado) parametros.set('estado', estado)
  if (buscar.trim()) parametros.set('buscar', buscar.trim())
  parametros.set('limit', String(limit))
  parametros.set('offset', String(offset))
  return `/api/comprobantes?${parametros}`
}

/** El contrato solo permite filtrar la exportación por estado (no por texto buscado). */
export function urlExportar(estado: Estado | '', base: string = API_URL): string {
  const consulta = estado ? `?${new URLSearchParams({ estado })}` : ''
  return `${base}/api/comprobantes/exportar${consulta}`
}

export const urlImagen = (id: number) => `${API_URL}/api/comprobantes/${id}/imagen`

export const api = {
  /** `/health` no lleva sobre. Se lee el cuerpo aunque el estado HTTP sea de error. */
  async salud(signal?: AbortSignal): Promise<Salud> {
    const respuesta = await pedir('/health', { signal })
    const cuerpo = (await respuesta.json().catch(() => null)) as Salud | null
    if (!cuerpo?.ollama) throw new ApiError('Respuesta no válida', '/health respondió algo inesperado.')
    return cuerpo
  },

  lista: (filtros: Filtros, signal?: AbortSignal) =>
    pedirDatos<Pagina<Comprobante>>(rutaLista(filtros), { signal }),

  resumen: (signal?: AbortSignal) => pedirDatos<Resumen>('/api/comprobantes/resumen', { signal }),

  detalle: (id: number, signal?: AbortSignal) =>
    pedirDatos<ComprobanteDetalle>(`/api/comprobantes/${id}`, { signal }),

  subir(archivo: File) {
    const formulario = new FormData()
    formulario.append('archivo', archivo)
    // Sin Content-Type: el navegador pone el límite del multipart.
    return pedirDatos<ComprobanteDetalle>('/api/comprobantes', { method: 'POST', body: formulario })
  },

  corregir: (id: number, datos: Datos) =>
    pedirDatos<ComprobanteDetalle>(`/api/comprobantes/${id}`, conJson({ datos })),

  cambiarEstado: (id: number, estado: 'APROBADO' | 'ANULADO' | 'REVISAR') =>
    pedirDatos<ComprobanteDetalle>(`/api/comprobantes/${id}/estado`, conJson({ estado })),
}

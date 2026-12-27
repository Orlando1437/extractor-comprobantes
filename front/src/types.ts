/** Tipos del contrato (`../docs/contrato-api.md`). */
export type Estado = 'VALIDADO' | 'REVISAR' | 'APROBADO' | 'ANULADO'

export type Item = {
  descripcion: string | null
  cantidad: number | null
  valor_unitario: number | null
  importe: number | null
}

export type Datos = {
  tipo: 'FACTURA' | 'BOLETA' | null
  serie: string | null
  numero: string | null
  fecha_emision: string | null
  fecha_vencimiento: string | null
  emisor_ruc: string | null
  emisor_razon_social: string | null
  cliente_documento: string | null
  cliente_nombre: string | null
  moneda: 'PEN' | 'USD' | null
  items: Item[]
  op_gravada: number | null
  igv: number | null
  total: number | null
}

export type Observacion = { campo: string; codigo: string; mensaje: string }

export type Comprobante = {
  id: number
  archivo_nombre: string
  estado: Estado
  tipo: string | null
  serie: string | null
  numero: string | null
  fecha_emision: string | null
  emisor_ruc: string | null
  emisor_razon_social: string | null
  moneda: string | null
  total: string | null
  total_observaciones: number
  creado_en: string
}

export type Correccion = {
  campo: string
  valor_anterior: unknown
  valor_nuevo: unknown
  creado_en: string
}

export type ComprobanteDetalle = Comprobante & {
  datos: Datos
  datos_modelo: Record<string, unknown>
  observaciones: Observacion[]
  correcciones: Correccion[]
  modelo: string
  segundos: number
  actualizado_en: string
}

export type Pagina<T> = { items: T[]; total: number; limit: number; offset: number }

export type Resumen = {
  por_estado: Record<Estado, number>
  total_aceptado: { PEN?: number; USD?: number }
}

export type Salud = {
  status: 'ok' | 'degradado'
  database: unknown
  ollama: { status: string; modelo: string }
}

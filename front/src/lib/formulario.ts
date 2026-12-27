/** Lógica pura del formulario: borrador en texto, conversión a `Datos`, observaciones y comparación. */
import { fecha, fechaIso } from '@/lib/format'
import type { Datos, Item, Observacion } from '@/types'

export type CampoSimple = Exclude<keyof Datos, 'items'>
export type CampoItem = keyof Item

export const ETIQUETAS: Record<keyof Datos, string> = {
  tipo: 'Tipo',
  serie: 'Serie',
  numero: 'Número',
  fecha_emision: 'Fecha de emisión',
  fecha_vencimiento: 'Fecha de vencimiento',
  emisor_ruc: 'RUC del emisor',
  emisor_razon_social: 'Razón social del emisor',
  cliente_documento: 'RUC o DNI del cliente',
  cliente_nombre: 'Nombre del cliente',
  moneda: 'Moneda',
  items: 'Ítems',
  op_gravada: 'Op. gravada',
  igv: 'IGV',
  total: 'Total',
}

const FECHAS = new Set<string>(['fecha_emision', 'fecha_vencimiento'])
const MONTOS = new Set<string>(['op_gravada', 'igv', 'total', 'cantidad', 'valor_unitario', 'importe'])
const CAMPOS = Object.keys(ETIQUETAS).filter((c) => c !== 'items') as CampoSimple[]
const CAMPOS_ITEM: CampoItem[] = ['descripcion', 'cantidad', 'valor_unitario', 'importe']

export type FilaBorrador = Record<CampoItem, string> & {
  clave: number
  /** Posición (desde 0) que tenía en los datos guardados; `null` si la fila es nueva. */
  origen: number | null
}
export type Borrador = Record<CampoSimple, string> & { items: FilaBorrador[] }

function aTexto(campo: string, valor: unknown): string {
  if (valor === null || valor === undefined) return ''
  if (FECHAS.has(campo)) return fecha(String(valor))
  if (MONTOS.has(campo) && typeof valor === 'number') {
    return campo === 'cantidad' ? String(valor) : valor.toFixed(2)
  }
  return String(valor)
}

export function crearBorrador(datos: Datos): Borrador {
  const simples = Object.fromEntries(CAMPOS.map((c) => [c, aTexto(c, datos[c])]))
  const items = datos.items.map((item, i) => ({
    clave: i,
    origen: i,
    ...(Object.fromEntries(CAMPOS_ITEM.map((c) => [c, aTexto(c, item[c])])) as Record<CampoItem, string>),
  }))
  return { ...(simples as Record<CampoSimple, string>), items }
}

export function filaNueva(filas: FilaBorrador[]): FilaBorrador {
  const clave = filas.reduce((max, f) => Math.max(max, f.clave), -1) + 1
  return { clave, origen: null, descripcion: '', cantidad: '', valor_unitario: '', importe: '' }
}

/** Acepta "1234.5", "1,234.50", "1.234,50" y "S/ 1 234.50"; `null` si no es un número. */
export function leerMonto(texto: string): number | null {
  let s = texto.replace(/\s|S\/|US\$|\$/g, '')
  if (s.includes(',') && s.includes('.')) {
    s = s.lastIndexOf('.') > s.lastIndexOf(',') ? s.replaceAll(',', '') : s.replaceAll('.', '').replace(',', '.')
  } else if (s.includes(',')) {
    s = /^-?\d{1,3}(,\d{3})+$/.test(s) ? s.replaceAll(',', '') : s.replace(',', '.')
  }
  return /^-?(\d+(\.\d*)?|\.\d+)$/.test(s) ? Number(s) : null
}

/** Claves de error: `total`, `items.0.importe` (índice de la fila en el borrador). */
export type Errores = Record<string, string>

/**
 * Convierte el borrador en el cuerpo del PATCH. Lo que la persona no tocó viaja con su valor
 * original, para no alterar (ni redondear) datos sin querer.
 */
export function aDatos(borrador: Borrador, original: Datos): { datos: Datos; errores: Errores } {
  const inicial = crearBorrador(original)
  const errores: Errores = {}

  const convertir = (campo: string, texto: string, antes: string, valor: unknown, clave: string) => {
    if (texto === antes) return valor ?? null
    const t = texto.trim()
    if (!t) return null
    if (FECHAS.has(campo)) {
      const iso = fechaIso(t)
      if (!iso) errores[clave] = 'Escribe la fecha como DD/MM/AAAA.'
      return iso
    }
    if (MONTOS.has(campo)) {
      const n = leerMonto(t)
      if (n === null) errores[clave] = 'Escribe solo números, por ejemplo 1234.50.'
      return n
    }
    return campo === 'serie' ? t.toUpperCase() : t
  }

  const simples = Object.fromEntries(
    CAMPOS.map((c) => [c, convertir(c, borrador[c], inicial[c], original[c], c)]),
  )
  const items = borrador.items.map((fila, i) => {
    const antes = fila.origen === null ? undefined : inicial.items[fila.origen]
    return Object.fromEntries(
      CAMPOS_ITEM.map((c) => [
        c,
        convertir(c, fila[c], antes?.[c] ?? '', fila.origen === null ? null : original.items[fila.origen]?.[c], `items.${i}.${c}`),
      ]),
    ) as Item
  })
  return { datos: { ...(simples as Omit<Datos, 'items'>), items }, errores }
}

export function hayCambios(borrador: Borrador, original: Datos): boolean {
  return JSON.stringify(borrador) !== JSON.stringify(crearBorrador(original))
}

export type ObservacionesPorLugar = {
  campos: Partial<Record<CampoSimple | 'items', Observacion[]>>
  /** Índice desde 0 (el contrato usa `items.2` = segunda fila). */
  filas: Record<number, Observacion[]>
  otras: Observacion[]
}

export function agruparObservaciones(observaciones: Observacion[]): ObservacionesPorLugar {
  const r: ObservacionesPorLugar = { campos: {}, filas: {}, otras: [] }
  for (const o of observaciones) {
    const fila = /^items\.(\d+)/.exec(o.campo)
    if (fila && Number(fila[1]) >= 1) (r.filas[Number(fila[1]) - 1] ??= []).push(o)
    else if (Object.hasOwn(ETIQUETAS, o.campo)) (r.campos[o.campo as keyof Datos] ??= []).push(o)
    else r.otras.push(o)
  }
  return r
}

/** Unifica formatos igual que el backend, para no marcar diferencias que solo son de escritura. */
function comparable(campo: string, valor: unknown): string {
  if (valor === null || valor === undefined) return ''
  let s = String(valor).trim().replace(/\s+/g, ' ')
  if (!s) return ''
  if (FECHAS.has(campo)) return fechaIso(s) ?? s
  if (MONTOS.has(campo)) {
    const n = typeof valor === 'number' ? valor : leerMonto(s)
    return n === null ? s : n.toFixed(2)
  }
  if (campo === 'numero') s = (s.split('-').pop() ?? '').replace(/\D/g, '')
  if (campo === 'emisor_ruc' || campo === 'cliente_documento') s = s.replace(/\D/g, '')
  if (campo === 'serie') s = s.toUpperCase().replaceAll(' ', '').split('-')[0]
  if (campo === 'tipo' || campo === 'moneda') s = s.toUpperCase()
  return s
}

/** Texto "el modelo leyó" cuando el valor vigente difiere del que leyó el modelo; si no, `null`. */
export function lecturaDistinta(campo: string, vigente: unknown, leido: unknown): string | null {
  if (comparable(campo, vigente) === comparable(campo, leido)) return null
  if (leido === null || leido === undefined || leido === '') return 'El modelo no leyó este dato'
  return `El modelo leyó: ${String(leido)}`
}

export function filasDelModelo(datosModelo: Record<string, unknown>): Record<string, unknown>[] {
  const items = datosModelo.items
  return Array.isArray(items) ? items.filter((i) => typeof i === 'object' && i !== null) : []
}

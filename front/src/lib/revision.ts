/** «Siguiente por revisar»: busca el próximo pendiente con el listado de siempre (solo GET). */
import type { Filtros } from '@/lib/api'
import type { Comprobante, Pagina } from '@/types'

/** Máximo que acepta la API por página. */
const POR_CONSULTA = 100

export type Actual = { id: number; creado_en: string }
type Listar = (filtros: Filtros, signal?: AbortSignal) => Promise<Pagina<Comprobante>>

/** La bandeja ordena del más nuevo al más antiguo (`creado_en` y, si empatan, `id`). */
function vieneDespues(c: Comprobante, actual: Actual): boolean {
  const diferencia = Date.parse(c.creado_en) - Date.parse(actual.creado_en)
  return diferencia < 0 || (diferencia === 0 && c.id < actual.id)
}

async function buscarEn(actual: Actual, buscar: string, listar: Listar, signal?: AbortSignal) {
  /** El primero de la lista, para dar la vuelta cuando no queda ninguno más abajo. */
  let primero: number | null = null
  for (let offset = 0; ; offset += POR_CONSULTA) {
    const pagina = await listar({ estado: 'REVISAR', buscar, limit: POR_CONSULTA, offset }, signal)
    for (const c of pagina.items) {
      if (c.id === actual.id) continue
      if (vieneDespues(c, actual)) return c.id
      primero ??= c.id
    }
    if (!pagina.items.length || offset + POR_CONSULTA >= pagina.total) return primero
  }
}

/**
 * Id del siguiente en revisión, respetando la búsqueda de la bandeja. Si con la búsqueda no queda
 * ninguno, se mira todo lo pendiente. `null` si no hay otro.
 */
export async function siguientePorRevisar(
  actual: Actual,
  buscar: string,
  listar: Listar,
  signal?: AbortSignal,
): Promise<number | null> {
  const encontrado = await buscarEn(actual, buscar, listar, signal)
  if (encontrado !== null || !buscar.trim()) return encontrado
  return buscarEn(actual, '', listar, signal)
}

export const mensajeFin = (actualPendiente: boolean) =>
  actualPendiente
    ? 'No quedan más comprobantes por revisar: solo el que estabas viendo.'
    : 'No quedan comprobantes por revisar.'

/** Alt+N. Sin Ctrl: en teclados en español AltGr llega como Ctrl+Alt. */
export function esAtajoSiguiente(
  e: Pick<KeyboardEvent, 'code' | 'altKey' | 'ctrlKey' | 'metaKey' | 'shiftKey' | 'repeat'>,
): boolean {
  return e.code === 'KeyN' && e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey && !e.repeat
}

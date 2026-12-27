/** A qué control del formulario lleva cada observación. */
import { ETIQUETAS } from '@/lib/formulario'
import type { Observacion } from '@/types'

export type Destino =
  | { tipo: 'campo'; id: string }
  /** `origen`: posición (desde 0) de la fila en los datos guardados. */
  | { tipo: 'fila'; origen: number; columna: 'importe' | null }
  | { tipo: 'items' }

export function destinoDe({ campo, codigo }: Observacion): Destino | null {
  const fila = /^items\.(\d+)/.exec(campo)
  if (fila) {
    const origen = Number(fila[1]) - 1
    return origen < 0 ? { tipo: 'items' } : { tipo: 'fila', origen, columna: codigo === 'importe-item' ? 'importe' : null }
  }
  if (campo === 'items') return { tipo: 'items' }
  return Object.hasOwn(ETIQUETAS, campo) ? { tipo: 'campo', id: `campo-${campo}` } : null
}

/** Da el foco al control y lo centra. Sin animación: se usa seguido y con teclado. */
export function irA(destino: Destino): void {
  let control: HTMLElement | null = null
  if (destino.tipo === 'campo') control = document.getElementById(destino.id)
  if (destino.tipo === 'fila') {
    const fila = document.querySelector(`[data-fila="${destino.origen}"]`)
    const entradas = Array.from(fila?.querySelectorAll('input') ?? [])
    control =
      (destino.columna && fila?.querySelector<HTMLInputElement>(`[data-columna="${destino.columna}"]`)) ||
      entradas.find((e) => !e.value) ||
      entradas[0] ||
      null
  }
  // Sección de ítems: también cuando la fila de la observación ya no está.
  control ??= document.getElementById('campo-items')
  control?.focus({ preventScroll: true })
  control?.scrollIntoView({ block: 'center' })
}

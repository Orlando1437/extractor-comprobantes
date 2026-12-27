import { describe, expect, it, vi } from 'vitest'
import type { Filtros } from './api'
import { esAtajoSiguiente, mensajeFin, siguientePorRevisar } from './revision'
import type { Comprobante } from '@/types'

const c = (id: number, minuto: number) =>
  ({ id, creado_en: `2026-12-26T10:${String(minuto).padStart(2, '0')}:00.000000Z` }) as Comprobante

/** Simula el listado: del más nuevo al más antiguo, con búsqueda y paginación. */
const listado = (todos: Comprobante[], conBusqueda: Comprobante[] = []) =>
  vi.fn(async ({ buscar, limit, offset }: Filtros) => {
    const lista = buscar ? conBusqueda : todos
    return { items: lista.slice(offset, offset + limit), total: lista.length, limit, offset }
  })

describe('siguiente por revisar', () => {
  const cola = [c(6, 30), c(4, 20), c(1, 10)]

  it('toma el que sigue en el orden de la bandeja y da la vuelta al final', async () => {
    const listar = listado(cola)
    expect(await siguientePorRevisar(cola[0], '', listar)).toBe(4)
    expect(await siguientePorRevisar(cola[1], '', listar)).toBe(1)
    expect(await siguientePorRevisar(cola[2], '', listar)).toBe(6)
    expect(listar.mock.calls[0][0]).toMatchObject({ estado: 'REVISAR', buscar: '' })
  })
  it('funciona cuando el actual ya salió de la lista (aprobado)', async () => {
    expect(await siguientePorRevisar(c(5, 25), '', listado(cola))).toBe(4)
  })
  it('respeta la búsqueda y, si ahí no queda ninguno, mira todo lo pendiente', async () => {
    expect(await siguientePorRevisar(cola[0], 'huasca', listado(cola, [cola[0], cola[2]]))).toBe(1)
    expect(await siguientePorRevisar(cola[0], 'huasca', listado(cola, [cola[0]]))).toBe(4)
  })
  it('sin otro pendiente devuelve null', async () => {
    expect(await siguientePorRevisar(cola[0], '', listado([cola[0]]))).toBeNull()
    expect(await siguientePorRevisar(cola[0], 'x', listado([]))).toBeNull()
  })
  it('recorre más de una página', async () => {
    const muchos = Array.from({ length: 150 }, (_, i) => c(200 - i, 0))
    expect(await siguientePorRevisar(muchos[120], '', listado(muchos))).toBe(muchos[121].id)
  })
  it('avisa sin mentir si el actual sigue pendiente', () => {
    expect(mensajeFin(false)).toBe('No quedan comprobantes por revisar.')
    expect(mensajeFin(true)).toContain('solo el que estabas viendo')
  })
  it('atajo Alt+N, sin confundirse con AltGr', () => {
    const e = { code: 'KeyN', altKey: true, ctrlKey: false, metaKey: false, shiftKey: false, repeat: false }
    expect(esAtajoSiguiente(e)).toBe(true)
    expect(esAtajoSiguiente({ ...e, ctrlKey: true })).toBe(false)
    expect(esAtajoSiguiente({ ...e, altKey: false })).toBe(false)
  })
})

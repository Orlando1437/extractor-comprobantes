import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ResumenTarjetas } from './ResumenTarjetas'
import { SubirArchivos } from './SubirArchivos'

const cola = { subidas: [], pendientes: 0, agregar() {}, reintentar() {}, quitar() {}, limpiar() {} }
const aceptados = () => /accept="([^"]*)"/.exec(renderToStaticMarkup(<SubirArchivos cola={cola} />))![1]

afterEach(() => vi.unstubAllGlobals())

describe('bandeja en el celular', () => {
  it('la zona de carga se pliega en el botón «Subir comprobante»', () => {
    const html = renderToStaticMarkup(<SubirArchivos cola={cola} />)
    expect(html).toContain('<span class="sm:hidden">Subir comprobante</span>')
    expect(html).toContain('<div class="max-sm:hidden"><p class="font-medium">Arrastra')
  })
  it('en pantalla táctil acepta imágenes de la cámara; en escritorio, las extensiones de siempre', () => {
    vi.stubGlobal('window', { matchMedia: () => ({ matches: true }) })
    expect(aceptados()).toBe('image/*,application/pdf,.png,.jpg,.jpeg,.webp,.pdf')
    vi.stubGlobal('window', { matchMedia: () => ({ matches: false }) })
    expect(aceptados()).toBe('.png,.jpg,.jpeg,.webp,.pdf')
  })
  it('las tarjetas se ocultan y queda el total aceptado en una línea', () => {
    const resumen = { por_estado: { VALIDADO: 4, REVISAR: 3, APROBADO: 0, ANULADO: 12 }, total_aceptado: { PEN: 10 } }
    const html = renderToStaticMarkup(<ResumenTarjetas resumen={resumen} fallo={false} alElegir={() => {}} />)
    expect(html).toMatch(/<dl class="[^"]*sm:hidden">.*S\/ 10\.00/)
    expect(html.match(/<button[^>]*max-sm:hidden/g)).toHaveLength(4)
  })
})

import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, errorDeRespuesta, idDuplicado, rutaLista, urlExportar } from './api'

const problema = (cuerpo: unknown, status: number) =>
  new Response(JSON.stringify(cuerpo), { status, headers: { 'Content-Type': 'application/problem+json' } })

afterEach(() => vi.unstubAllGlobals())

describe('errores RFC 9457', () => {
  it('toma title, detail, código y data', async () => {
    const error = await errorDeRespuesta(
      problema(
        {
          type: 'https://x/docs/errores.md#comprobante-duplicado',
          title: 'Comprobante duplicado',
          status: 409,
          detail: 'Ya se cargó.',
          data: { id_comprobante: 7 },
        },
        409,
      ),
    )
    expect(error).toMatchObject({ titulo: 'Comprobante duplicado', detalle: 'Ya se cargó.', status: 409, codigo: 'comprobante-duplicado' })
    expect(idDuplicado(error)).toBe(7)
  })
  it('aguanta un cuerpo que no es JSON', async () => {
    const error = await errorDeRespuesta(new Response('<html>', { status: 500 }))
    expect(error.titulo).toBe('Error 500')
    expect(error.codigo).toBeNull()
    expect(idDuplicado(error)).toBeNull()
  })
  it('about:blank no tiene código', async () => {
    const error = await errorDeRespuesta(problema({ type: 'about:blank', title: 'Not Found', detail: 'x' }, 404))
    expect(error.codigo).toBeNull()
  })
  it('sin red da un error entendible', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    await expect(api.resumen()).rejects.toMatchObject({ titulo: 'Sin conexión con el servidor' })
  })
  it('subir manda multipart en el campo archivo, sin Content-Type propio', async () => {
    const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify({ data: { id: 1 } }), { status: 201 }))
    vi.stubGlobal('fetch', fetch)
    await api.subir(new File(['x'], 'a.png'))
    const init = fetch.mock.calls[0][1] as RequestInit
    expect((init.body as FormData).get('archivo')).toBeInstanceOf(File)
    expect(init.headers).toBeUndefined()
  })
})

describe('enlaces con filtros', () => {
  it('exporta con el estado elegido', () => {
    expect(urlExportar('', 'http://api')).toBe('http://api/api/comprobantes/exportar')
    expect(urlExportar('REVISAR', 'http://api')).toBe('http://api/api/comprobantes/exportar?estado=REVISAR')
  })
  it('lista: omite filtros vacíos y codifica la búsqueda', () => {
    expect(rutaLista({ estado: '', buscar: '  ', limit: 20, offset: 0 })).toBe('/api/comprobantes?limit=20&offset=0')
    expect(rutaLista({ estado: 'APROBADO', buscar: 'A & B', limit: 20, offset: 20 })).toBe(
      '/api/comprobantes?estado=APROBADO&buscar=A+%26+B&limit=20&offset=20',
    )
  })
})

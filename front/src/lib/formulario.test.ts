import { describe, expect, it } from 'vitest'
import { revisarArchivo } from './archivos'
import { aDatos, agruparObservaciones, crearBorrador, filaNueva, hayCambios, lecturaDistinta, leerMonto } from './formulario'
import { leerRuta } from './ruta'
import type { Datos } from '@/types'

const datos: Datos = {
  tipo: 'FACTURA',
  serie: 'F001',
  numero: '00000123',
  fecha_emision: '2026-05-10',
  fecha_vencimiento: '31 de junio',
  emisor_ruc: '20100070970',
  emisor_razon_social: 'Empresa S.A.C.',
  cliente_documento: null,
  cliente_nombre: null,
  moneda: 'PEN',
  items: [
    { descripcion: 'A', cantidad: 2, valor_unitario: 10.5, importe: 21 },
    { descripcion: 'B', cantidad: 1.5, valor_unitario: 79, importe: 118.5 },
  ],
  op_gravada: 139.5,
  igv: 25.11,
  total: 164.61,
}

describe('observaciones', () => {
  it('reparte por campo, por fila (base 1) y deja aparte lo desconocido', () => {
    const o = (campo: string) => ({ campo, codigo: 'x', mensaje: 'm' })
    const r = agruparObservaciones([o('total'), o('items.2'), o('items'), o('total'), o('otra_cosa')])
    expect(r.campos.total).toHaveLength(2)
    expect(r.campos.items).toHaveLength(1)
    expect(Object.keys(r.filas)).toEqual(['1'])
    expect(r.otras.map((x) => x.campo)).toEqual(['otra_cosa'])
  })
})

describe('borrador', () => {
  it('sin tocar nada devuelve los datos idénticos (incluida una fecha ilegible)', () => {
    const b = crearBorrador(datos)
    expect(b.fecha_emision).toBe('10/05/2026')
    expect(b.total).toBe('164.61')
    expect(hayCambios(b, datos)).toBe(false)
    expect(aDatos(b, datos)).toEqual({ datos, errores: {} })
  })
  it('convierte lo editado', () => {
    const b = crearBorrador(datos)
    b.total = '1,234.50'
    b.fecha_vencimiento = '30/06/2026'
    b.serie = ' f002 '
    b.cliente_nombre = '   '
    const r = aDatos(b, datos)
    expect(r.errores).toEqual({})
    expect(r.datos).toMatchObject({ total: 1234.5, fecha_vencimiento: '2026-06-30', serie: 'F002', cliente_nombre: null })
    expect(hayCambios(b, datos)).toBe(true)
  })
  it('marca números y fechas mal escritos, por fila', () => {
    const b = crearBorrador(datos)
    b.igv = 'doce'
    b.fecha_emision = '2026/13/01'
    b.items[1].importe = '1,2,3'
    expect(Object.keys(aDatos(b, datos).errores).sort()).toEqual(['fecha_emision', 'igv', 'items.1.importe'])
  })
  it('quitar y agregar filas conserva el origen de cada una', () => {
    const b = crearBorrador(datos)
    b.items = [b.items[1]]
    b.items.push({ ...filaNueva(b.items), descripcion: 'C', cantidad: '3' })
    const r = aDatos(b, datos)
    expect(r.datos.items).toEqual([
      datos.items[1],
      { descripcion: 'C', cantidad: 3, valor_unitario: null, importe: null },
    ])
    expect(b.items[1].clave).not.toBe(b.items[0].clave)
  })
  it('leerMonto', () => {
    expect(leerMonto('S/ 1 234.50')).toBe(1234.5)
    expect(leerMonto('1.234,50')).toBe(1234.5)
    expect(leerMonto('1,234')).toBe(1234)
    expect(leerMonto('12,5')).toBe(12.5)
    expect(leerMonto('-3')).toBe(-3)
    expect(leerMonto('12a')).toBeNull()
  })
})

describe('lo que leyó el modelo', () => {
  it('no marca diferencias de formato', () => {
    expect(lecturaDistinta('fecha_emision', '2026-05-10', '10/05/2026')).toBeNull()
    expect(lecturaDistinta('total', 1180, 'S/ 1,180.00')).toBeNull()
    expect(lecturaDistinta('numero', '00000123', 'F001-00000123')).toBeNull()
    expect(lecturaDistinta('serie', 'F001', 'f001-00000123')).toBeNull()
    expect(lecturaDistinta('cliente_nombre', null, undefined)).toBeNull()
  })
  it('muestra la diferencia real', () => {
    expect(lecturaDistinta('total', 118, 181)).toBe('El modelo leyó: 181')
    expect(lecturaDistinta('emisor_ruc', '20100070970', null)).toBe('El modelo no leyó este dato')
  })
})

describe('archivos y rutas', () => {
  it('rechaza extensión, tamaño y vacío', () => {
    expect(revisarArchivo({ name: 'A.PDF', size: 10 })).toBeNull()
    expect(revisarArchivo({ name: 'a.docx', size: 10 })?.titulo).toBe('Tipo de archivo no permitido')
    expect(revisarArchivo({ name: 'a.png', size: 11 * 1024 * 1024 })?.titulo).toBe('Archivo muy grande')
    expect(revisarArchivo({ name: 'a.png', size: 0 })).not.toBeNull()
  })
  it('lee la ruta del hash', () => {
    expect(leerRuta('#/comprobante/12')).toEqual({ pagina: 'detalle', id: 12 })
    expect(leerRuta('#/comprobante/x')).toEqual({ pagina: 'bandeja' })
    expect(leerRuta('')).toEqual({ pagina: 'bandeja' })
  })
})

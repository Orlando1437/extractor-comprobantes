import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { ResumenObservaciones } from '@/components/detalle/ResumenObservaciones'
import { destinoDe } from './observaciones'

const o = (campo: string, codigo = 'x', mensaje = 'm') => ({ campo, codigo, mensaje })

describe('resumen de observaciones', () => {
  it('lleva cada observación a su control', () => {
    expect(destinoDe(o('total'))).toEqual({ tipo: 'campo', id: 'campo-total' })
    expect(destinoDe(o('items.2', 'importe-item'))).toEqual({ tipo: 'fila', origen: 1, columna: 'importe' })
    expect(destinoDe(o('items.1', 'item-incompleto'))).toEqual({ tipo: 'fila', origen: 0, columna: null })
    expect(destinoDe(o('items'))).toEqual({ tipo: 'items' })
    expect(destinoDe(o('archivo'))).toBeNull()
  })
  it('muestra los mensajes, con enlace solo si hay campo', () => {
    const html = renderToStaticMarkup(
      <ResumenObservaciones observaciones={[o('total', 'a', 'El total no cuadra'), o('archivo', 'b', 'Dos páginas')]} />,
    )
    expect(html).toContain('2 observaciones por revisar')
    expect(html).toContain('El total no cuadra')
    expect(html).toContain('Dos páginas')
    expect(html.match(/<button/g)).toHaveLength(1)
  })
  it('sin observaciones no muestra nada', () => {
    expect(renderToStaticMarkup(<ResumenObservaciones observaciones={[]} />)).toBe('')
  })
})

export type Ruta = { pagina: 'bandeja' } | { pagina: 'detalle'; id: number }

export function leerRuta(hash: string): Ruta {
  const m = /^#\/comprobante\/(\d+)$/.exec(hash)
  return m ? { pagina: 'detalle', id: Number(m[1]) } : { pagina: 'bandeja' }
}

export const enlaceDetalle = (id: number) => `#/comprobante/${id}`

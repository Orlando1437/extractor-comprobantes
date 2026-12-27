import { useCallback, useEffect, useRef, useState } from 'react'
import { api, comoApiError, ApiError } from '@/lib/api'
import { revisarArchivo } from '@/lib/archivos'
import type { ComprobanteDetalle } from '@/types'

export type Subida = {
  clave: number
  archivo: File
  fase: 'en_cola' | 'procesando' | 'listo' | 'error'
  resultado?: ComprobanteDetalle
  error?: ApiError
}

/** Cola de cargas: de una en una, porque cada lectura tarda varios segundos. */
export function useSubidas(alTerminarUna: () => void) {
  const [subidas, setSubidas] = useState<Subida[]>([])
  const ocupado = useRef(false)
  const siguienteClave = useRef(0)

  const agregar = useCallback((archivos: Iterable<File>) => {
    const nuevas = Array.from(archivos, (archivo): Subida => {
      const clave = siguienteClave.current++
      const problema = revisarArchivo(archivo)
      return problema
        ? { clave, archivo, fase: 'error', error: new ApiError(problema.titulo, problema.detalle, null, 'archivo-rechazado') }
        : { clave, archivo, fase: 'en_cola' }
    })
    setSubidas((previas) => [...previas, ...nuevas])
  }, [])

  const cambiar = useCallback((clave: number, cambios: Partial<Subida>) => {
    setSubidas((previas) => previas.map((s) => (s.clave === clave ? { ...s, ...cambios } : s)))
  }, [])

  useEffect(() => {
    if (ocupado.current) return
    const siguiente = subidas.find((s) => s.fase === 'en_cola')
    if (!siguiente) return
    ocupado.current = true
    cambiar(siguiente.clave, { fase: 'procesando' })
    api
      .subir(siguiente.archivo)
      .then((resultado) => {
        ocupado.current = false
        cambiar(siguiente.clave, { fase: 'listo', resultado })
      })
      .catch((error: unknown) => {
        ocupado.current = false
        cambiar(siguiente.clave, { fase: 'error', error: comoApiError(error) })
      })
      .finally(alTerminarUna)
  }, [subidas, cambiar, alTerminarUna])

  const pendientes = subidas.filter((s) => s.fase === 'en_cola' || s.fase === 'procesando').length

  useEffect(() => {
    if (!pendientes) return
    const avisar = (e: BeforeUnloadEvent) => e.preventDefault()
    window.addEventListener('beforeunload', avisar)
    return () => window.removeEventListener('beforeunload', avisar)
  }, [pendientes])

  return {
    subidas,
    pendientes,
    agregar,
    reintentar: (clave: number) => cambiar(clave, { fase: 'en_cola', error: undefined }),
    quitar: (clave: number) => setSubidas((p) => p.filter((s) => s.clave !== clave)),
    limpiar: () => setSubidas((p) => p.filter((s) => s.fase === 'en_cola' || s.fase === 'procesando')),
  }
}

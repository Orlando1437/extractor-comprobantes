import { useEffect, useRef, useState, type RefObject } from 'react'
import { leerRuta } from '@/lib/ruta'

/** Ruta tomada del hash. Si hay cambios sin guardar, pregunta antes de salir. */
export function useRuta(sinGuardarRef: RefObject<boolean>) {
  const [ruta, setRuta] = useState(() => leerRuta(window.location.hash))
  const actual = useRef(window.location.hash)

  useEffect(() => {
    const cambiar = () => {
      if (window.location.hash === actual.current) return
      if (sinGuardarRef.current && !window.confirm('Hay cambios sin guardar. ¿Salir y perderlos?')) {
        window.location.hash = actual.current
        return
      }
      sinGuardarRef.current = false
      actual.current = window.location.hash
      setRuta(leerRuta(actual.current))
      window.scrollTo(0, 0)
    }
    const antesDeCerrar = (e: BeforeUnloadEvent) => {
      if (sinGuardarRef.current) e.preventDefault()
    }
    window.addEventListener('hashchange', cambiar)
    window.addEventListener('beforeunload', antesDeCerrar)
    return () => {
      window.removeEventListener('hashchange', cambiar)
      window.removeEventListener('beforeunload', antesDeCerrar)
    }
  }, [sinGuardarRef])

  return ruta
}

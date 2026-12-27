import { useEffect, useState } from 'react'
import { api } from '@/lib/api'

/** Devuelve un aviso cuando el backend, la base de datos u Ollama no están disponibles. */
export function useHealth(): string | null {
  const [aviso, setAviso] = useState<string | null>(null)

  useEffect(() => {
    const control = new AbortController()
    const revisar = async () => {
      if (document.hidden) return
      try {
        const salud = await api.salud(control.signal)
        setAviso(
          salud.status === 'ok'
            ? null
            : salud.ollama.status !== 'ok'
              ? 'El modelo (Ollama) no está disponible: por ahora no se pueden procesar archivos.'
              : 'El servidor funciona con fallas. Algunas acciones pueden no responder.',
        )
      } catch {
        if (!control.signal.aborted) setAviso('No se pudo conectar con el servidor.')
      }
    }
    void revisar()
    const intervalo = window.setInterval(revisar, 30_000)
    document.addEventListener('visibilitychange', revisar)
    return () => {
      control.abort()
      window.clearInterval(intervalo)
      document.removeEventListener('visibilitychange', revisar)
    }
  }, [])

  return aviso
}

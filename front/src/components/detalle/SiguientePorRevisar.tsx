import { ArrowRightIcon } from 'lucide-react'
import { useCallback, useEffect, useRef, useState, type RefObject } from 'react'
import { ErrorAviso } from '@/components/ErrorAviso'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'
import { api, comoApiError, type ApiError } from '@/lib/api'
import { enlaceDetalle } from '@/lib/ruta'
import { esAtajoSiguiente, mensajeFin, siguientePorRevisar } from '@/lib/revision'
import type { ComprobanteDetalle } from '@/types'

type Props = {
  /** `null` mientras carga. */
  detalle: ComprobanteDetalle | null
  /** Texto buscado en la bandeja. */
  buscar: string
  sinGuardarRef: RefObject<boolean>
  /** No queda otro: deja el aviso para la bandeja. */
  alTerminar: (mensaje: string) => void
}

export function SiguientePorRevisar({ detalle, buscar, sinGuardarRef, alTerminar }: Props) {
  const [buscando, setBuscando] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)
  const control = useRef<AbortController | null>(null)

  useEffect(() => () => control.current?.abort(), [])

  const ir = useCallback(async () => {
    if (!detalle || (control.current && !control.current.signal.aborted)) return
    const pedido = new AbortController()
    control.current = pedido
    setBuscando(true)
    setError(null)
    try {
      const id = await siguientePorRevisar(detalle, buscar, api.lista, pedido.signal)
      if (pedido.signal.aborted) return
      if (id !== null) {
        // Si hay cambios sin guardar, `useRuta` pregunta antes de salir.
        window.location.hash = enlaceDetalle(id)
      } else {
        if (sinGuardarRef.current && !window.confirm('Hay cambios sin guardar. ¿Salir y perderlos?')) return
        sinGuardarRef.current = false
        alTerminar(mensajeFin(detalle.estado === 'REVISAR'))
        window.location.hash = '#/'
      }
    } catch (e) {
      if (!pedido.signal.aborted) setError(comoApiError(e))
    } finally {
      if (control.current === pedido) control.current = null
      setBuscando(false)
    }
  }, [detalle, buscar, sinGuardarRef, alTerminar])

  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if (!esAtajoSiguiente(e) || document.querySelector('[role="alertdialog"]')) return
      e.preventDefault()
      void ir()
    }
    window.addEventListener('keydown', tecla)
    return () => window.removeEventListener('keydown', tecla)
  }, [ir])

  return (
    <>
      <Button
        variant="outline"
        className="justify-self-end pointer-coarse:h-11"
        disabled={!detalle || buscando}
        aria-keyshortcuts="Alt+N"
        onClick={() => void ir()}
      >
        Siguiente por revisar
        <kbd className="rounded border px-1 font-sans text-xs text-muted-foreground pointer-coarse:hidden" aria-hidden="true">
          Alt N
        </kbd>
        {buscando ? <Spinner /> : <ArrowRightIcon aria-hidden="true" data-icon="inline-end" />}
      </Button>
      {error && (
        <div className="col-span-full">
          <ErrorAviso error={error} alReintentar={() => void ir()} />
        </div>
      )}
    </>
  )
}

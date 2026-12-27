import { ArrowLeftIcon } from 'lucide-react'
import { useCallback, useEffect, useState, type RefObject } from 'react'
import { Formulario } from '@/components/detalle/Formulario'
import { Historial } from '@/components/detalle/Historial'
import { ResumenObservaciones } from '@/components/detalle/ResumenObservaciones'
import { SiguientePorRevisar } from '@/components/detalle/SiguientePorRevisar'
import { VisorImagen } from '@/components/detalle/VisorImagen'
import { ErrorAviso } from '@/components/ErrorAviso'
import { EstadoBadge } from '@/components/EstadoBadge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { api, comoApiError, urlImagen, type ApiError } from '@/lib/api'
import { fechaHora, monto } from '@/lib/format'
import type { ComprobanteDetalle } from '@/types'

type Props = {
  id: number
  sinGuardarRef: RefObject<boolean>
  buscar: string
  alTerminarRevision: (mensaje: string) => void
}

export function Detalle({ id, sinGuardarRef, buscar, alTerminarRevision }: Props) {
  const [detalle, setDetalle] = useState<ComprobanteDetalle | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [intento, setIntento] = useState(0)
  // Al abrir un comprobante, el foco va al título: con teclado o lector de pantalla no se pierde.
  const enfocar = useCallback((titulo: HTMLElement | null) => titulo?.focus({ preventScroll: true }), [])
  const nombre = detalle ? [detalle.datos.serie, detalle.datos.numero].filter(Boolean).join('-') : ''

  // Al abrir un comprobante se borra el aviso anterior de la bandeja.
  useEffect(() => alTerminarRevision(''), [alTerminarRevision])

  useEffect(() => {
    if (!nombre) return
    const anterior = document.title
    document.title = `${nombre} · Extractor de comprobantes`
    return () => {
      document.title = anterior
    }
  }, [nombre])

  useEffect(() => {
    const control = new AbortController()
    setError(null)
    api
      .detalle(id, control.signal)
      .then(setDetalle)
      .catch((e: unknown) => {
        if (!control.signal.aborted) setError(comoApiError(e))
      })
    return () => control.abort()
  }, [id, intento])

  return (
    <div className="grid grid-cols-1 gap-4">
      <div className="grid grid-cols-[1fr_auto] items-center gap-2">
        <Button asChild variant="ghost" className="justify-self-start pointer-coarse:h-11">
          <a href="#/">
            <ArrowLeftIcon aria-hidden="true" data-icon="inline-start" />
            <span>
              Volver<span className="max-sm:sr-only"> a la bandeja</span>
            </span>
          </a>
        </Button>
        <SiguientePorRevisar
          detalle={detalle}
          buscar={buscar}
          sinGuardarRef={sinGuardarRef}
          alTerminar={alTerminarRevision}
        />
      </div>

      {error && <ErrorAviso error={error} alReintentar={() => setIntento((n) => n + 1)} />}

      {!detalle && !error && (
        <div className="grid gap-4 lg:grid-cols-2" role="status" aria-label="Cargando comprobante">
          <Skeleton className="h-[55svh]" />
          <Skeleton className="h-[55svh]" />
        </div>
      )}

      {detalle && (
        <>
          <header className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <h1 ref={enfocar} tabIndex={-1} className="min-w-0 text-xl font-semibold wrap-anywhere outline-none">
              {detalle.datos.tipo === 'FACTURA' ? 'Factura' : detalle.datos.tipo === 'BOLETA' ? 'Boleta' : 'Comprobante'}{' '}
              {detalle.datos.serie || detalle.datos.numero
                ? `${detalle.datos.serie ?? '—'}-${detalle.datos.numero ?? '—'}`
                : 'sin serie ni número'}
            </h1>
            <EstadoBadge estado={detalle.estado} />
            <span className="font-semibold tabular-nums">{monto(detalle.datos.total, detalle.datos.moneda)}</span>
            <p className="w-full text-sm text-muted-foreground">
              {detalle.observaciones.length === 0 && 'Sin observaciones · '}
              Cargado el {fechaHora(detalle.creado_en)} · Leído por {detalle.modelo} en {detalle.segundos.toFixed(1)} s
            </p>
          </header>

          <ResumenObservaciones observaciones={detalle.observaciones} />

          <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
            <div className="min-w-0 lg:sticky lg:top-16">
              <VisorImagen src={urlImagen(detalle.id)} nombre={detalle.archivo_nombre} />
            </div>
            <div className="grid min-w-0 grid-cols-1 gap-6">
              <Formulario
                detalle={detalle}
                alActualizar={setDetalle}
                alRecargar={() => setIntento((n) => n + 1)}
                sinGuardarRef={sinGuardarRef}
              />
              <Historial correcciones={detalle.correcciones} />
            </div>
          </div>
        </>
      )}
    </div>
  )
}

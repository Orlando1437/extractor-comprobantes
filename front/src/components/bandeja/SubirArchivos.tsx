import { CircleAlertIcon, ClockIcon, UploadIcon, XIcon } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { EstadoBadge } from '@/components/EstadoBadge'
import { Button } from '@/components/ui/button'
import { Spinner } from '@/components/ui/spinner'
import type { Subida, useSubidas } from '@/hooks/useSubidas'
import { idDuplicado } from '@/lib/api'
import { EXTENSIONES } from '@/lib/archivos'
import { plural } from '@/lib/format'
import { enlaceDetalle } from '@/lib/ruta'
import { cn } from '@/lib/utils'

/** Errores del propio archivo: volver a enviarlo daría lo mismo. */
const SIN_REINTENTO = new Set(['archivo-rechazado', 'tipo-de-archivo-no-permitido', 'archivo-muy-grande', 'archivo-ilegible'])

function Segundos() {
  const [s, setS] = useState(0)
  useEffect(() => {
    const inicio = Date.now()
    const t = window.setInterval(() => setS(Math.floor((Date.now() - inicio) / 1000)), 1000)
    return () => window.clearInterval(t)
  }, [])
  return <span className="tabular-nums" aria-hidden="true">{s} s</span>
}

function Fila({ subida, cola }: { subida: Subida; cola: ReturnType<typeof useSubidas> }) {
  const { fase, resultado, error, archivo, clave } = subida
  const duplicado = error ? idDuplicado(error) : null
  const reintentable = error && !SIN_REINTENTO.has(error.codigo ?? '')
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2">
      <div className="min-w-0 flex-1 basis-48">
        <p className="font-medium wrap-anywhere">{archivo.name}</p>
        {error && (
          <p className="text-xs text-destructive wrap-anywhere">
            <strong>{error.titulo}.</strong> {error.detalle}
          </p>
        )}
      </div>
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        {fase === 'en_cola' && (
          <>
            <ClockIcon className="size-4" aria-hidden="true" /> En cola
          </>
        )}
        {fase === 'procesando' && (
          <>
            <Spinner aria-hidden="true" /> Procesando <Segundos />
          </>
        )}
        {resultado && (
          <>
            <EstadoBadge estado={resultado.estado} />
            <Button asChild variant="outline" size="sm">
              <a href={enlaceDetalle(resultado.id)}>Ver</a>
            </Button>
          </>
        )}
        {fase === 'error' && (
          <>
            <CircleAlertIcon className="size-4 text-destructive" aria-hidden="true" />
            <span className="sr-only">Error</span>
            {duplicado !== null ? (
              <Button asChild variant="outline" size="sm">
                <a href={enlaceDetalle(duplicado)}>Abrir el existente</a>
              </Button>
            ) : (
              reintentable && (
                <Button variant="outline" size="sm" onClick={() => cola.reintentar(clave)}>
                  Reintentar
                </Button>
              )
            )}
          </>
        )}
        {(fase === 'en_cola' || fase === 'error') && (
          <Button variant="ghost" size="icon-sm" onClick={() => cola.quitar(clave)} aria-label={`Quitar ${archivo.name}`}>
            <XIcon aria-hidden="true" />
          </Button>
        )}
      </div>
    </li>
  )
}

export function SubirArchivos({ cola }: { cola: ReturnType<typeof useSubidas> }) {
  const [encima, setEncima] = useState(false)
  const selector = useRef<HTMLInputElement>(null)
  const { subidas, pendientes } = cola
  const terminadas = subidas.length - pendientes
  // En el teléfono, `image/*` hace que el selector ofrezca la cámara; en escritorio no cambia.
  const tactil = typeof window !== 'undefined' && window.matchMedia('(pointer: coarse)').matches
  const aceptados = [...(tactil ? ['image/*', 'application/pdf'] : []), ...EXTENSIONES].join(',')

  return (
    <section aria-label="Subir comprobantes" className="grid gap-2">
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setEncima(true)
        }}
        onDragLeave={(e) => {
          if (!e.currentTarget.contains(e.relatedTarget as Node)) setEncima(false)
        }}
        onDrop={(e) => {
          e.preventDefault()
          setEncima(false)
          cola.agregar(e.dataTransfer.files)
        }}
        className={cn(
          'flex flex-wrap items-center justify-between gap-3 rounded-xl border-2 border-dashed border-input p-4 transition-colors max-sm:border-0 max-sm:p-0',
          encima && 'border-primary bg-accent',
        )}
      >
        <div className="max-sm:hidden">
          <p className="font-medium">Arrastra aquí facturas o boletas</p>
          <p className="text-sm text-muted-foreground">
            Imagen o PDF, hasta 10 MB cada uno. Se leen de uno en uno (5 a 20 s cada uno).
          </p>
        </div>
        <Button size="lg" className="max-sm:w-full pointer-coarse:h-11" onClick={() => selector.current?.click()}>
          <UploadIcon aria-hidden="true" data-icon="inline-start" />
          <span className="sm:hidden">Subir comprobante</span>
          <span className="max-sm:hidden">Elegir archivos</span>
        </Button>
        <input
          ref={selector}
          type="file"
          multiple
          accept={aceptados}
          className="hidden"
          onChange={(e) => {
            if (e.target.files) cola.agregar(e.target.files)
            e.target.value = ''
          }}
        />
      </div>

      {subidas.length > 0 && (
        <div className="rounded-xl border bg-card">
          <div className="flex items-center justify-between gap-2 border-b px-3 py-2">
            <p className="text-sm font-medium" role="status">
              {pendientes ? `Faltan ${plural(pendientes, 'archivo', 'archivos')}` : 'Carga terminada'}
            </p>
            {terminadas > 0 && (
              <Button variant="ghost" size="sm" onClick={cola.limpiar}>
                Limpiar terminados
              </Button>
            )}
          </div>
          <ul className="max-h-72 divide-y overflow-y-auto" aria-live="polite">
            {subidas.map((s) => (
              <Fila key={s.clave} subida={s} cola={cola} />
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}

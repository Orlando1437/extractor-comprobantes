import { MaximizeIcon, ZoomInIcon, ZoomOutIcon } from 'lucide-react'
import { useRef, useState } from 'react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

export function VisorImagen({ src, nombre }: { src: string; nombre: string }) {
  /** Ancho en píxeles; `null` = ajustada a la pantalla. */
  const [ancho, setAncho] = useState<number | null>(null)
  const [fallo, setFallo] = useState(false)
  const [cargada, setCargada] = useState(false)
  const imagen = useRef<HTMLImageElement>(null)

  const escalar = (factor: number) => {
    const img = imagen.current
    if (!img?.naturalWidth) return
    const nuevo = (ancho ?? img.clientWidth) * factor
    setAncho(Math.round(Math.min(Math.max(nuevo, 120), img.naturalWidth * 3)))
  }

  return (
    <section aria-label="Imagen del comprobante" className="flex min-w-0 flex-col overflow-hidden rounded-xl border bg-card">
      <div className="flex items-center gap-1 border-b p-1.5">
        <p className="min-w-0 flex-1 truncate px-1.5 text-sm text-muted-foreground" title={nombre}>
          {nombre}
        </p>
        <Button variant="ghost" size="icon-lg" className="pointer-coarse:size-11" onClick={() => escalar(0.8)} disabled={!cargada} aria-label="Alejar" title="Alejar">
          <ZoomOutIcon aria-hidden="true" />
        </Button>
        <Button variant="ghost" size="icon-lg" className="pointer-coarse:size-11" onClick={() => escalar(1.25)} disabled={!cargada} aria-label="Acercar" title="Acercar">
          <ZoomInIcon aria-hidden="true" />
        </Button>
        <Button
          variant={ancho === null ? 'secondary' : 'ghost'}
          size="icon-lg"
          className="pointer-coarse:size-11"
          onClick={() => setAncho(null)}
          disabled={!cargada}
          aria-pressed={ancho === null}
          aria-label="Ajustar a la pantalla"
          title="Ajustar a la pantalla"
        >
          <MaximizeIcon aria-hidden="true" />
        </Button>
      </div>
      {/* Enfocable para poder desplazarse con el teclado cuando está ampliada. */}
      <div role="group" aria-label="Vista de la imagen" tabIndex={0} className="h-[55svh] overflow-auto bg-muted p-2 outline-none focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset lg:h-[calc(100svh-10rem)]">
        {fallo ? (
          <p className="p-6 text-center text-sm text-muted-foreground">No se pudo cargar la imagen de este comprobante.</p>
        ) : (
          <>
          {!cargada && (
            <p role="status" className="p-6 text-center text-sm text-muted-foreground">
              Cargando imagen…
            </p>
          )}
          <img
            ref={imagen}
            src={src}
            alt={`Comprobante original: ${nombre}`}
            onLoad={() => setCargada(true)}
            onError={() => setFallo(true)}
            style={ancho === null ? undefined : { width: ancho }}
            className={cn('mx-auto', ancho === null ? 'h-full w-full object-contain' : 'max-w-none', !cargada && 'invisible')}
          />
          </>
        )}
      </div>
    </section>
  )
}

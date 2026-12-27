import { ArrowDownIcon, TriangleAlertIcon } from 'lucide-react'
import { plural } from '@/lib/format'
import { destinoDe, irA } from '@/lib/observaciones'
import type { Observacion } from '@/types'

/** Lo que falló, junto al inicio del comprobante, con salto al campo de cada observación. */
export function ResumenObservaciones({ observaciones }: { observaciones: Observacion[] }) {
  if (!observaciones.length) return null
  return (
    <section aria-labelledby="titulo-observaciones" className="rounded-xl bg-aviso-fondo px-3 py-2 text-sm text-aviso">
      <h2 id="titulo-observaciones" className="flex items-center gap-1.5 py-1 font-medium">
        <TriangleAlertIcon className="size-4 shrink-0" aria-hidden="true" />
        {plural(observaciones.length, 'observación', 'observaciones')} por revisar
      </h2>
      <ul>
        {observaciones.map((o, i) => {
          const destino = destinoDe(o)
          return (
            <li key={`${o.codigo}-${i}`}>
              {destino ? (
                <button
                  type="button"
                  onClick={() => irA(destino)}
                  className="flex w-full items-center gap-2 rounded-md py-1 text-left underline decoration-current/40 underline-offset-4 outline-none hover:decoration-current focus-visible:ring-3 focus-visible:ring-ring/50 active:opacity-70 pointer-coarse:min-h-11"
                >
                  <span className="min-w-0 flex-1 wrap-anywhere">{o.mensaje}</span>
                  <ArrowDownIcon className="size-4 shrink-0" aria-hidden="true" />
                  <span className="sr-only">Ir al campo</span>
                </button>
              ) : (
                <p className="py-1 wrap-anywhere">{o.mensaje}</p>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}

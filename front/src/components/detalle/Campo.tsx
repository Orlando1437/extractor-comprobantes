import { TriangleAlertIcon } from 'lucide-react'
import type { ReactNode } from 'react'
import { Label } from '@/components/ui/label'
import { cn } from '@/lib/utils'
import type { Observacion } from '@/types'

export const CLASE_OBSERVADO = 'border-aviso bg-aviso-fondo dark:bg-aviso-fondo'

export function Avisos({ observaciones }: { observaciones?: Observacion[] }) {
  return observaciones?.map((o, i) => (
    <p key={`${o.codigo}-${i}`} className="flex gap-1 text-xs text-aviso">
      <TriangleAlertIcon className="mt-0.5 size-3 shrink-0" aria-hidden="true" />
      <span className="min-w-0 wrap-anywhere">{o.mensaje}</span>
    </p>
  ))
}

type Props = {
  id: string
  etiqueta: string
  observaciones?: Observacion[]
  error?: string
  lectura?: string | null
  className?: string
  /** Recibe los atributos que enlazan el control con sus mensajes. */
  children: (atributos: {
    id: string
    'aria-describedby': string | undefined
    'aria-invalid': true | undefined
    className: string
  }) => ReactNode
}

export function Campo({ id, etiqueta, observaciones, error, lectura, className, children }: Props) {
  const hayMensajes = Boolean(observaciones?.length || error || lectura)
  return (
    <div className={cn('grid min-w-0 content-start gap-1.5', className)}>
      <Label htmlFor={id}>{etiqueta}</Label>
      {children({
        id,
        'aria-describedby': hayMensajes ? `${id}-nota` : undefined,
        'aria-invalid': error ? true : undefined,
        className: observaciones?.length ? CLASE_OBSERVADO : '',
      })}
      {hayMensajes && (
        <div id={`${id}-nota`} className="grid gap-0.5">
          {error && <p className="text-xs text-destructive">{error}</p>}
          <Avisos observaciones={observaciones} />
          {lectura && <p className="text-xs text-muted-foreground wrap-anywhere">{lectura}</p>}
        </div>
      )}
    </div>
  )
}

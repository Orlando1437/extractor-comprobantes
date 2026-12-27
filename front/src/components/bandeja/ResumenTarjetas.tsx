import { EstadoBadge } from '@/components/EstadoBadge'
import { Card, CardContent } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { entero, monto } from '@/lib/format'
import type { Estado, Resumen } from '@/types'

const ESTADOS: { estado: Estado; nota: string }[] = [
  { estado: 'REVISAR', nota: 'Esperan una persona' },
  { estado: 'VALIDADO', nota: 'Todo cuadra' },
  { estado: 'APROBADO', nota: 'Dados por buenos' },
  { estado: 'ANULADO', nota: 'Descartados' },
]

type Props = {
  resumen: Resumen | null
  /** No se pudo consultar: se muestra "—" en vez de dejar el esqueleto para siempre. */
  fallo: boolean
  alElegir: (e: Estado) => void
}

export function ResumenTarjetas({ resumen, fallo, alElegir }: Props) {
  return (
    <section aria-label="Resumen" className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-[repeat(4,1fr)_1.6fr]">
      {/* En el celular los conteos ya están en los filtros: solo queda el total, en una línea. */}
      <dl className="col-span-2 flex flex-wrap items-baseline gap-x-3 text-sm sm:hidden">
        <dt className="text-muted-foreground">Total aceptado</dt>
        {(['PEN', 'USD'] as const).map((moneda) => (
          <dd key={moneda} className="font-semibold break-all tabular-nums">
            {resumen ? monto(resumen.total_aceptado[moneda] ?? 0, moneda) : fallo ? '—' : '…'}
          </dd>
        ))}
      </dl>
      {ESTADOS.map(({ estado, nota }) => (
        <button
          key={estado}
          type="button"
          onClick={() => alElegir(estado)}
          className="rounded-xl text-left transition-transform duration-150 ease-out outline-none focus-visible:ring-3 focus-visible:ring-ring/50 active:scale-[0.98] max-sm:hidden"
        >
          <Card size="sm" className="h-full transition-colors hover:bg-muted/60">
            <CardContent className="flex flex-col items-start gap-1.5">
              <EstadoBadge estado={estado} />
              {resumen || fallo ? (
                <span className="text-2xl font-semibold wrap-anywhere tabular-nums">
                  {resumen ? entero(resumen.por_estado[estado]) : '—'}
                </span>
              ) : (
                <Skeleton className="h-8 w-12" />
              )}
              <span className="text-xs text-muted-foreground">{nota}</span>
            </CardContent>
          </Card>
        </button>
      ))}
      <Card size="sm" className="col-span-2 max-sm:hidden md:col-span-4 xl:col-span-1">
        <CardContent>
          <h2 className="text-sm font-medium">Total aceptado</h2>
          <p className="text-xs text-muted-foreground">Validados y aprobados</p>
          <dl className="mt-2 grid gap-1">
            {(['PEN', 'USD'] as const).map((moneda) => (
              <div key={moneda} className="flex items-baseline justify-between gap-2">
                <dt className="text-xs text-muted-foreground">{moneda === 'PEN' ? 'Soles' : 'Dólares'}</dt>
                <dd className="text-lg font-semibold break-all tabular-nums">
                  {resumen ? (
                    monto(resumen.total_aceptado[moneda] ?? 0, moneda)
                  ) : fallo ? (
                    '—'
                  ) : (
                    <Skeleton className="h-6 w-24" />
                  )}
                </dd>
              </div>
            ))}
          </dl>
        </CardContent>
      </Card>
    </section>
  )
}

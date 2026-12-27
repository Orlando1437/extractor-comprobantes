import { DownloadIcon, SearchIcon } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { EstadoBadge } from '@/components/EstadoBadge'
import { ErrorAviso } from '@/components/ErrorAviso'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { urlExportar, type ApiError } from '@/lib/api'
import { entero, fecha, monto, plural } from '@/lib/format'
import { enlaceDetalle } from '@/lib/ruta'
import { cn } from '@/lib/utils'
import type { Comprobante, Estado, Pagina, Resumen } from '@/types'

export const POR_PAGINA = 20
export type Vista = { estado: Estado | ''; buscar: string; offset: number }

const FILTROS: { valor: Estado | ''; nombre: string }[] = [
  { valor: '', nombre: 'Todos' },
  { valor: 'REVISAR', nombre: 'Por revisar' },
  { valor: 'VALIDADO', nombre: 'Validados' },
  { valor: 'APROBADO', nombre: 'Aprobados' },
  { valor: 'ANULADO', nombre: 'Anulados' },
]

function nombreDe(c: Comprobante): string {
  if (c.serie || c.numero) return `${c.serie ?? '—'}-${c.numero ?? '—'}`
  return 'Sin serie ni número'
}

type Props = {
  vista: Vista
  alCambiar: (cambios: Partial<Vista>) => void
  pagina: Pagina<Comprobante> | null
  resumen: Resumen | null
  cargando: boolean
  error: ApiError | null
  alReintentar: () => void
}

export function ListaComprobantes({ vista, alCambiar, pagina, resumen, cargando, error, alReintentar }: Props) {
  const conteo = (estado: Estado | '') => {
    if (!resumen) return null
    const p = resumen.por_estado
    return estado ? p[estado] : p.VALIDADO + p.REVISAR + p.APROBADO
  }
  const total = pagina?.total ?? 0

  // En el celular los filtros son una fila desplazable: el elegido no debe quedar escondido.
  const filtros = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const fila = filtros.current
    const elegido = fila?.querySelector<HTMLElement>('[aria-pressed="true"]')
    if (!fila || !elegido) return
    const sobra = elegido.getBoundingClientRect().right - fila.getBoundingClientRect().right
    if (sobra > 0) fila.scrollLeft += sobra + 16
  }, [vista.estado, resumen])

  return (
    <section aria-label="Comprobantes" className="grid gap-3">
      <div
        ref={filtros}
        role="group"
        aria-label="Filtrar por estado"
        className="flex flex-wrap gap-1 max-sm:-mx-4 max-sm:-my-1 max-sm:flex-nowrap max-sm:overflow-x-auto max-sm:[scrollbar-width:none] max-sm:px-4 max-sm:py-1"
      >
        {FILTROS.map((f) => (
          <Button
            key={f.valor}
            variant={vista.estado === f.valor ? 'default' : 'ghost'}
            aria-pressed={vista.estado === f.valor}
            className="pointer-coarse:h-11"
            onClick={() => alCambiar({ estado: f.valor, offset: 0 })}
          >
            {f.nombre}
            {conteo(f.valor) !== null && <span className="tabular-nums opacity-90">{entero(conteo(f.valor)!)}</span>}
          </Button>
        ))}
      </div>

      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="grid w-full max-w-sm min-w-0 gap-1.5 max-sm:w-auto max-sm:flex-1">
          <Label htmlFor="buscar" className="max-sm:sr-only">Buscar</Label>
          <div className="relative">
            <SearchIcon className="absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
            <Input
              id="buscar"
              type="search"
              enterKeyHint="search"
              autoComplete="off"
              maxLength={100}
              className="pl-8 text-ellipsis"
              placeholder="Serie, número, RUC, razón social o archivo"
              value={vista.buscar}
              onChange={(e) => alCambiar({ buscar: e.target.value, offset: 0 })}
            />
          </div>
        </div>
        <div className="grid justify-items-end gap-1 max-sm:contents">
          <Button asChild variant="outline">
            <a href={urlExportar(vista.estado)} download>
              <DownloadIcon aria-hidden="true" data-icon="inline-start" />
              <span className="max-sm:sr-only">Exportar CSV</span>
            </a>
          </Button>
          {vista.buscar.trim() && (
            <p className="text-xs text-muted-foreground max-sm:w-full">El CSV no aplica la búsqueda, solo el estado.</p>
          )}
        </div>
      </div>

      {error && <ErrorAviso error={error} alReintentar={alReintentar} />}

      {!pagina && cargando && (
        <div className="grid gap-2" role="status" aria-label="Cargando comprobantes">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-12" />
          ))}
        </div>
      )}

      {pagina && pagina.items.length === 0 && (
        <p className="rounded-xl border bg-card p-8 text-center text-muted-foreground">
          {vista.buscar.trim()
            ? 'Ningún comprobante coincide con la búsqueda.'
            : vista.estado
              ? 'No hay comprobantes en este estado.'
              : 'Todavía no hay comprobantes. Sube el primero con el botón de arriba.'}
        </p>
      )}

      {pagina && pagina.items.length > 0 && (
        <div className={cn('rounded-xl border bg-card transition-opacity', cargando && 'opacity-60')} aria-busy={cargando}>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="pl-3">Comprobante</TableHead>
                <TableHead className="hidden md:table-cell">Fecha</TableHead>
                <TableHead className="hidden sm:table-cell">Estado</TableHead>
                <TableHead className="pr-3 text-right">Total</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {pagina.items.map((c) => (
                <TableRow
                  key={c.id}
                  className="cursor-pointer active:bg-muted"
                  onClick={(e) => {
                    if (!(e.target as HTMLElement).closest('a')) window.location.hash = enlaceDetalle(c.id)
                  }}
                >
                  <TableCell className="w-full max-w-0 pl-3 whitespace-normal">
                    <a
                      href={enlaceDetalle(c.id)}
                      className="rounded-sm font-medium wrap-anywhere text-primary underline-offset-4 outline-none hover:underline focus-visible:ring-3 focus-visible:ring-ring/50"
                    >
                      {nombreDe(c)}
                    </a>
                    <p className="truncate" title={c.emisor_razon_social ?? undefined}>
                      {c.emisor_razon_social ?? 'Emisor sin leer'}
                    </p>
                    <p className="truncate text-xs text-muted-foreground" title={c.archivo_nombre}>
                      {c.tipo ? `${c.tipo} · ` : ''}
                      {c.archivo_nombre}
                    </p>
                    <div className="mt-1 flex flex-wrap items-center gap-2 sm:hidden">
                      <EstadoBadge estado={c.estado} />
                      {c.total_observaciones > 0 && (
                        <span className="text-xs text-muted-foreground">
                          {plural(c.total_observaciones, 'observación', 'observaciones')}
                        </span>
                      )}
                    </div>
                  </TableCell>
                  <TableCell className="hidden tabular-nums md:table-cell">{fecha(c.fecha_emision)}</TableCell>
                  <TableCell className="hidden sm:table-cell">
                    <EstadoBadge estado={c.estado} />
                    {c.total_observaciones > 0 && (
                      <p className="mt-1 text-xs text-muted-foreground">
                        {plural(c.total_observaciones, 'observación', 'observaciones')}
                      </p>
                    )}
                  </TableCell>
                  <TableCell className="pr-3 text-right font-medium tabular-nums">{monto(c.total, c.moneda)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}

      {total > POR_PAGINA && (
        <nav aria-label="Paginación" className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm text-muted-foreground tabular-nums">
            {entero(vista.offset + 1)}–{entero(Math.min(vista.offset + POR_PAGINA, total))} de {entero(total)}
          </p>
          <div className="flex gap-2">
            <Button
              variant="outline"
              disabled={vista.offset === 0}
              onClick={() => alCambiar({ offset: Math.max(0, vista.offset - POR_PAGINA) })}
            >
              Anterior
            </Button>
            <Button
              variant="outline"
              disabled={vista.offset + POR_PAGINA >= total}
              onClick={() => alCambiar({ offset: vista.offset + POR_PAGINA })}
            >
              Siguiente
            </Button>
          </div>
        </nav>
      )}
    </section>
  )
}

import { PlusIcon, Trash2Icon } from 'lucide-react'
import { Avisos, CLASE_OBSERVADO } from '@/components/detalle/Campo'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import {
  filaNueva,
  filasDelModelo,
  lecturaDistinta,
  type CampoItem,
  type Errores,
  type FilaBorrador,
  type ObservacionesPorLugar,
} from '@/lib/formulario'
import { plural } from '@/lib/format'
import { cn } from '@/lib/utils'
import type { ComprobanteDetalle } from '@/types'

const COLUMNAS: { campo: CampoItem; nombre: string; numerica: boolean }[] = [
  { campo: 'descripcion', nombre: 'Descripción', numerica: false },
  { campo: 'cantidad', nombre: 'Cantidad', numerica: true },
  { campo: 'valor_unitario', nombre: 'Valor unit.', numerica: true },
  { campo: 'importe', nombre: 'Importe', numerica: true },
]
const REJILLA =
  'grid grid-cols-3 gap-2 @xl:grid-cols-[minmax(0,1fr)_5rem_6.5rem_6.5rem_2rem] pointer-coarse:@xl:grid-cols-[minmax(0,1fr)_5rem_6.5rem_6.5rem_2.75rem]'

type Props = {
  filas: FilaBorrador[]
  alCambiar: (filas: FilaBorrador[]) => void
  detalle: ComprobanteDetalle
  observaciones: ObservacionesPorLugar
  errores: Errores
  soloLectura: boolean
}

export function ItemsEditor({ filas, alCambiar, detalle, observaciones, errores, soloLectura }: Props) {
  const leidas = filasDelModelo(detalle.datos_modelo)
  const guardadas = detalle.datos.items
  // Con distinto número de filas, comparar fila a fila confundiría.
  const comparables = leidas.length === guardadas.length

  return (
    <fieldset className="@container grid min-w-0 gap-2">
      {/* Enfocable: destino de las observaciones sobre los ítems en general. */}
      <legend id="campo-items" tabIndex={-1} className="mb-2 rounded-sm font-medium outline-none focus-visible:ring-3 focus-visible:ring-ring/50">
        Ítems
      </legend>
      <Avisos observaciones={observaciones.campos.items} />
      {!comparables && (
        <p className="text-xs text-muted-foreground">
          El modelo leyó {plural(leidas.length, 'ítem', 'ítems')}; ahora hay {guardadas.length}.
        </p>
      )}
      {filas.length > 0 && (
        <div className={cn(REJILLA, 'hidden text-xs text-muted-foreground @xl:grid')} aria-hidden="true">
          {COLUMNAS.map((c) => (
            <span key={c.campo} className={cn(c.numerica && 'text-right')}>
              {c.nombre}
            </span>
          ))}
        </div>
      )}
      <ol className="grid gap-3 @xl:gap-2">
        {filas.map((fila, i) => {
          const avisos = fila.origen === null ? undefined : observaciones.filas[fila.origen]
          const errorFila = COLUMNAS.map((c) => errores[`items.${i}.${c.campo}`]).find(Boolean)
          const idNota = `item-${fila.clave}-nota`
          return (
            <li
              key={fila.clave}
              data-fila={fila.origen ?? undefined}
              className={cn('grid gap-1 rounded-lg border p-2 @xl:border-0 @xl:p-0', avisos && '@xl:rounded-lg @xl:bg-aviso-fondo @xl:p-1.5')}
            >
              <div className={REJILLA}>
                {COLUMNAS.map(({ campo, nombre, numerica }) => {
                  const lectura =
                    comparables && fila.origen !== null
                      ? lecturaDistinta(campo, guardadas[fila.origen]?.[campo], leidas[fila.origen]?.[campo])
                      : null
                  return (
                    <label
                      key={campo}
                      className={cn('grid min-w-0 content-start gap-1', campo === 'descripcion' && 'col-span-3 @xl:col-span-1')}
                    >
                      <span className="text-xs text-muted-foreground @xl:sr-only">
                        {nombre}
                        <span className="sr-only">, ítem {i + 1}</span>
                      </span>
                      <Input
                        data-columna={campo}
                        value={fila[campo]}
                        readOnly={soloLectura}
                        maxLength={campo === 'descripcion' ? 300 : 20}
                        inputMode={numerica ? 'decimal' : undefined}
                        title={campo === 'descripcion' ? fila[campo] : undefined}
                        aria-invalid={errores[`items.${i}.${campo}`] ? true : undefined}
                        aria-describedby={errorFila || avisos ? idNota : undefined}
                        className={cn(numerica && 'text-right tabular-nums', avisos && CLASE_OBSERVADO, avisos && 'bg-background dark:bg-background')}
                        onChange={(e) => alCambiar(filas.map((f) => (f === fila ? { ...f, [campo]: e.target.value } : f)))}
                      />
                      {lectura && <span className="text-xs text-muted-foreground wrap-anywhere">{lectura}</span>}
                    </label>
                  )
                })}
                {!soloLectura && (
                  <Button
                    variant="ghost"
                    size="icon"
                    className="col-span-3 w-full text-muted-foreground @xl:col-span-1 @xl:w-8"
                    aria-label={`Quitar ítem ${i + 1}`}
                    title="Quitar ítem"
                    onClick={() => alCambiar(filas.filter((f) => f !== fila))}
                  >
                    <Trash2Icon aria-hidden="true" />
                    <span className="@xl:hidden">Quitar ítem</span>
                  </Button>
                )}
              </div>
              {(errorFila || avisos) && (
                <div id={idNota} className="grid gap-0.5">
                  {errorFila && <p className="text-xs text-destructive">{errorFila}</p>}
                  <Avisos observaciones={avisos} />
                </div>
              )}
            </li>
          )
        })}
      </ol>
      {filas.length === 0 && <p className="text-sm text-muted-foreground">No hay ítems.</p>}
      {!soloLectura && filas.length < 100 && (
        <Button variant="outline" className="justify-self-start pointer-coarse:h-11" onClick={() => alCambiar([...filas, filaNueva(filas)])}>
          <PlusIcon aria-hidden="true" data-icon="inline-start" /> Agregar ítem
        </Button>
      )}
    </fieldset>
  )
}

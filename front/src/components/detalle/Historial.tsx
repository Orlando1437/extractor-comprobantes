import { fecha, fechaHora, monto } from '@/lib/format'
import { ETIQUETAS } from '@/lib/formulario'
import type { Correccion, Datos, Item } from '@/types'

function Valor({ campo, valor }: { campo: string; valor: unknown }) {
  if (valor === null || valor === undefined || valor === '') return <em>vacío</em>
  if (campo === 'items' && Array.isArray(valor)) {
    return (
      <ul className="mt-0.5 grid gap-0.5">
        {(valor as Item[]).map((i, n) => (
          <li key={n}>
            {n + 1}. {i.descripcion ?? 'Sin descripción'}: {i.cantidad ?? '—'} × {monto(i.valor_unitario)} = {monto(i.importe)}
          </li>
        ))}
        {valor.length === 0 && <li>Sin ítems</li>}
      </ul>
    )
  }
  if (campo.startsWith('fecha')) return <>{fecha(String(valor))}</>
  if (['total', 'igv', 'op_gravada'].includes(campo)) return <>{monto(valor as number)}</>
  return <>{String(valor)}</>
}

export function Historial({ correcciones }: { correcciones: Correccion[] }) {
  return (
    <section aria-labelledby="historial" className="grid grid-cols-1 gap-2">
      <h2 id="historial" className="font-medium">
        Historial de correcciones
      </h2>
      {correcciones.length === 0 ? (
        <p className="text-sm text-muted-foreground">Nadie ha corregido este comprobante.</p>
      ) : (
        <ol className="divide-y rounded-xl border bg-card text-sm">
          {[...correcciones].reverse().map((c, i) => (
            <li key={i} className="grid gap-1 px-3 py-2">
              <p className="flex flex-wrap justify-between gap-x-3">
                <strong className="font-medium">{ETIQUETAS[c.campo as keyof Datos] ?? c.campo}</strong>
                <time dateTime={c.creado_en} className="text-xs text-muted-foreground tabular-nums">
                  {fechaHora(c.creado_en)}
                </time>
              </p>
              <dl className="grid gap-0.5 wrap-anywhere">
                <div className="flex gap-2 text-muted-foreground">
                  <dt>Antes:</dt>
                  <dd className="min-w-0">
                    <Valor campo={c.campo} valor={c.valor_anterior} />
                  </dd>
                </div>
                <div className="flex gap-2">
                  <dt>Después:</dt>
                  <dd className="min-w-0">
                    <Valor campo={c.campo} valor={c.valor_nuevo} />
                  </dd>
                </div>
              </dl>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}

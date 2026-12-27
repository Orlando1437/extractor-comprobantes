import { ReceiptTextIcon, TriangleAlertIcon } from 'lucide-react'
import { useCallback, useRef, useState } from 'react'
import { Bandeja } from '@/components/bandeja/Bandeja'
import type { Vista } from '@/components/bandeja/ListaComprobantes'
import { Detalle } from '@/components/detalle/Detalle'
import { ThemeToggle } from '@/components/layout/ThemeToggle'
import { Spinner } from '@/components/ui/spinner'
import { useHealth } from '@/hooks/useHealth'
import { useRuta } from '@/hooks/useRuta'
import { useSubidas } from '@/hooks/useSubidas'
import { plural } from '@/lib/format'

export default function App() {
  const sinGuardar = useRef(false)
  const ruta = useRuta(sinGuardar)
  const aviso = useHealth()
  // La cola y los filtros viven aquí para no perderse al abrir un comprobante.
  const [version, setVersion] = useState(0)
  const cola = useSubidas(useCallback(() => setVersion((v) => v + 1), []))
  const [vista, setVista] = useState<Vista>({ estado: '', buscar: '', offset: 0 })

  // Aviso de «no quedan por revisar»: se ve en la bandeja; el detalle lo borra al abrirse.
  const [finRevision, setFinRevision] = useState('')

  return (
    <div className="min-h-svh">
      <header className="sticky top-0 z-20 border-b bg-background pt-[env(safe-area-inset-top)]">
        <div className="mx-auto flex h-14 max-w-7xl items-center gap-2 px-4">
          <a
            href="#/"
            className="flex min-w-0 items-center gap-2 rounded-md font-semibold outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            <ReceiptTextIcon className="size-5 shrink-0 text-primary" aria-hidden="true" />
            <span className="truncate">Extractor de comprobantes</span>
          </a>
          <div className="ml-auto flex items-center gap-2">
            {cola.pendientes > 0 && ruta.pagina === 'detalle' && (
              <a href="#/" className="flex items-center gap-1.5 text-sm whitespace-nowrap text-muted-foreground">
                <Spinner aria-hidden="true" /> {plural(cola.pendientes, 'carga', 'cargas')}
              </a>
            )}
            <ThemeToggle />
          </div>
        </div>
      </header>

      {aviso && (
        <p role="alert" className="flex justify-center gap-2 bg-aviso-fondo px-4 py-2 text-sm text-aviso">
          <TriangleAlertIcon className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          {aviso}
        </p>
      )}

      <main className="mx-auto max-w-7xl px-4 py-3 sm:py-5">
        {ruta.pagina === 'detalle' ? (
          <Detalle
            key={ruta.id}
            id={ruta.id}
            sinGuardarRef={sinGuardar}
            buscar={vista.buscar}
            alTerminarRevision={setFinRevision}
          />
        ) : (
          <Bandeja vista={vista} setVista={setVista} cola={cola} version={version} aviso={finRevision} />
        )}
      </main>
    </div>
  )
}

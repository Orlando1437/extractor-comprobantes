import { CircleCheckIcon } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { ListaComprobantes, POR_PAGINA, type Vista } from '@/components/bandeja/ListaComprobantes'
import { ResumenTarjetas } from '@/components/bandeja/ResumenTarjetas'
import { SubirArchivos } from '@/components/bandeja/SubirArchivos'
import type { useSubidas } from '@/hooks/useSubidas'
import { api, comoApiError, type ApiError } from '@/lib/api'
import type { Comprobante, Pagina, Resumen } from '@/types'

type Props = {
  vista: Vista
  setVista: (cambiar: (v: Vista) => Vista) => void
  cola: ReturnType<typeof useSubidas>
  /** Cambia cada vez que termina una carga, para volver a consultar. */
  version: number
  /** Mensaje al volver del detalle (por ejemplo, que no queda nada por revisar). */
  aviso?: string
}

export function Bandeja({ vista, setVista, cola, version, aviso }: Props) {
  const enfocar = useCallback((p: HTMLElement | null) => p?.focus(), [])
  const [resumen, setResumen] = useState<Resumen | null>(null)
  const [sinResumen, setSinResumen] = useState(false)
  const [pagina, setPagina] = useState<Pagina<Comprobante> | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [cargando, setCargando] = useState(true)
  const [intento, setIntento] = useState(0)
  const [buscado, setBuscado] = useState(vista.buscar)

  useEffect(() => {
    const t = window.setTimeout(() => setBuscado(vista.buscar), 300)
    return () => window.clearTimeout(t)
  }, [vista.buscar])

  useEffect(() => {
    const control = new AbortController()
    api
      .resumen(control.signal)
      .then((r) => {
        setResumen(r)
        setSinResumen(false)
      })
      // El error se muestra una sola vez, con el de la lista; las tarjetas solo dejan de esperar.
      .catch(() => {
        if (!control.signal.aborted) setSinResumen(true)
      })
    return () => control.abort()
  }, [version, intento])

  const { estado, offset } = vista
  useEffect(() => {
    const control = new AbortController()
    setCargando(true)
    api
      .lista({ estado, buscar: buscado, limit: POR_PAGINA, offset }, control.signal)
      .then((p) => {
        // La página quedó vacía porque el total bajó: retroceder.
        if (!p.items.length && p.total > 0 && offset > 0) {
          setVista((v) => ({ ...v, offset: Math.floor((p.total - 1) / POR_PAGINA) * POR_PAGINA }))
          return
        }
        setPagina(p)
        setError(null)
        setCargando(false)
      })
      .catch((e: unknown) => {
        if (control.signal.aborted) return
        setPagina(null)
        setError(comoApiError(e))
        setCargando(false)
      })
    return () => control.abort()
  }, [estado, buscado, offset, version, intento, setVista])

  const cambiar = (cambios: Partial<Vista>) => setVista((v) => ({ ...v, ...cambios }))

  return (
    <div className="grid grid-cols-1 gap-3 sm:gap-5">
      <h1 className="sr-only">Bandeja de comprobantes</h1>
      {aviso && (
        <p
          ref={enfocar}
          role="status"
          tabIndex={-1}
          className="flex items-center gap-2 rounded-lg bg-exito-fondo px-3 py-2 text-sm text-exito outline-none"
        >
          <CircleCheckIcon className="size-4 shrink-0" aria-hidden="true" /> {aviso}
        </p>
      )}
      <ResumenTarjetas resumen={resumen} fallo={sinResumen} alElegir={(e) => cambiar({ estado: e, offset: 0 })} />
      <SubirArchivos cola={cola} />
      <ListaComprobantes
        vista={vista}
        alCambiar={cambiar}
        pagina={pagina}
        resumen={resumen}
        cargando={cargando}
        error={error}
        alReintentar={() => setIntento((n) => n + 1)}
      />
    </div>
  )
}

import { useEffect, useState, type FormEvent, type RefObject } from 'react'
import { Campo } from '@/components/detalle/Campo'
import { ItemsEditor } from '@/components/detalle/ItemsEditor'
import { ErrorAviso } from '@/components/ErrorAviso'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { NativeSelect, NativeSelectOption } from '@/components/ui/native-select'
import { Spinner } from '@/components/ui/spinner'
import { api, comoApiError, type ApiError } from '@/lib/api'
import {
  aDatos,
  agruparObservaciones,
  crearBorrador,
  ETIQUETAS,
  hayCambios,
  lecturaDistinta,
  type CampoSimple,
  type Errores,
} from '@/lib/formulario'
import type { ComprobanteDetalle } from '@/types'

type Accion = 'guardar' | 'APROBADO' | 'ANULADO' | 'REVISAR'
const HECHO: Record<Accion, string> = {
  guardar: 'Corrección guardada',
  APROBADO: 'Comprobante aprobado',
  ANULADO: 'Comprobante anulado',
  REVISAR: 'Comprobante devuelto a la bandeja',
}

type Props = {
  detalle: ComprobanteDetalle
  alActualizar: (d: ComprobanteDetalle) => void
  /** Vuelve a pedir el comprobante (por ejemplo, si otra persona lo anuló). */
  alRecargar: () => void
  sinGuardarRef: RefObject<boolean>
}

export function Formulario({ detalle, alActualizar, alRecargar, sinGuardarRef }: Props) {
  const [borrador, setBorrador] = useState(() => crearBorrador(detalle.datos))
  const [errores, setErrores] = useState<Errores>({})
  const [error, setError] = useState<ApiError | null>(null)
  const [enCurso, setEnCurso] = useState<Accion | null>(null)
  const [hecho, setHecho] = useState('')

  const anulado = detalle.estado === 'ANULADO'
  // Anulado: siempre lo guardado, aunque hubiera cambios a medias cuando se anuló desde otro lado.
  const visible = anulado ? crearBorrador(detalle.datos) : borrador
  const sucio = !anulado && hayCambios(borrador, detalle.datos)
  const observaciones = agruparObservaciones(detalle.observaciones)

  useEffect(() => {
    sinGuardarRef.current = sucio
    return () => {
      sinGuardarRef.current = false
    }
  }, [sucio, sinGuardarRef])

  const escribir = (campo: CampoSimple, valor: string) => {
    setBorrador((b) => ({ ...b, [campo]: valor }))
    setHecho('')
  }

  const ejecutar = async (accion: Accion, pedir: () => Promise<ComprobanteDetalle>) => {
    setEnCurso(accion)
    setError(null)
    setHecho('')
    try {
      const nuevo = await pedir()
      setBorrador(crearBorrador(nuevo.datos))
      sinGuardarRef.current = false
      alActualizar(nuevo)
      setHecho(HECHO[accion])
    } catch (e) {
      const fallo = comoApiError(e)
      setError(fallo)
      if (fallo.codigo === 'comprobante-anulado') alRecargar()
    } finally {
      setEnCurso(null)
    }
  }

  const guardar = (evento: FormEvent) => {
    evento.preventDefault()
    if (!sucio || enCurso) return
    const { datos, errores: nuevos } = aDatos(borrador, detalle.datos)
    setErrores(nuevos)
    if (Object.keys(nuevos).length) {
      setError(null)
      return
    }
    void ejecutar('guardar', () => api.corregir(detalle.id, datos))
  }

  const cambiarEstado = (estado: 'APROBADO' | 'ANULADO' | 'REVISAR') =>
    void ejecutar(estado, () => api.cambiarEstado(detalle.id, estado))

  const comun = (campo: CampoSimple) => ({
    id: `campo-${campo}`,
    etiqueta: ETIQUETAS[campo],
    observaciones: observaciones.campos[campo],
    error: errores[campo],
    lectura: lecturaDistinta(campo, detalle.datos[campo], detalle.datos_modelo[campo]),
  })

  const texto = (campo: CampoSimple, extra: React.ComponentProps<'input'> = {}, ancho = '') => (
    <Campo {...comun(campo)} className={ancho}>
      {({ className, ...atributos }) => (
        <Input
          {...atributos}
          {...extra}
          className={`${className} ${extra.className ?? ''}`}
          value={visible[campo]}
          readOnly={anulado}
          onChange={(e) => escribir(campo, e.target.value)}
        />
      )}
    </Campo>
  )

  const opciones = (campo: 'tipo' | 'moneda', valores: [string, string][]) => (
    <Campo {...comun(campo)}>
      {({ className, ...atributos }) => (
        <NativeSelect
          {...atributos}
          className={`w-full [&_select]:pointer-coarse:text-base ${className ? '[&_select]:border-aviso [&_select]:bg-aviso-fondo' : ''}`}
          value={visible[campo]}
          disabled={anulado}
          onChange={(e) => escribir(campo, e.target.value)}
        >
          <NativeSelectOption value="">Sin dato</NativeSelectOption>
          {valores.map(([valor, nombre]) => (
            <NativeSelectOption key={valor} value={valor}>
              {nombre}
            </NativeSelectOption>
          ))}
        </NativeSelect>
      )}
    </Campo>
  )

  // "decimal" y no "numeric": el teclado numérico de iPhone no tiene cómo escribir el separador de la fecha.
  const fecha = { placeholder: 'DD/MM/AAAA', inputMode: 'decimal' as const, maxLength: 40 }
  const importe = { inputMode: 'decimal' as const, maxLength: 20, className: 'text-right tabular-nums' }

  return (
    <form onSubmit={guardar} noValidate autoComplete="off" className="grid min-w-0 grid-cols-1 gap-5">
      {anulado && (
        <p className="rounded-lg border bg-muted px-3 py-2 text-sm">
          Este comprobante está anulado y es de solo lectura. Reactívalo para corregirlo.
        </p>
      )}

      <fieldset className="grid min-w-0 grid-cols-2 gap-3 sm:grid-cols-6">
        <legend className="mb-2 font-medium">Documento</legend>
        <div className="col-span-2">{opciones('tipo', [['FACTURA', 'Factura'], ['BOLETA', 'Boleta']])}</div>
        {texto('serie', { maxLength: 10, autoCapitalize: 'characters', spellCheck: false }, 'sm:col-span-2')}
        {texto('numero', { maxLength: 10, inputMode: 'numeric' }, 'sm:col-span-2')}
        {texto('fecha_emision', fecha, 'sm:col-span-2')}
        {texto('fecha_vencimiento', fecha, 'sm:col-span-2')}
        <div className="col-span-2">{opciones('moneda', [['PEN', 'Soles (S/)'], ['USD', 'Dólares (US$)']])}</div>
      </fieldset>

      <fieldset className="grid min-w-0 gap-3 sm:grid-cols-[11rem_minmax(0,1fr)]">
        <legend className="mb-2 font-medium">Emisor y cliente</legend>
        {texto('emisor_ruc', { maxLength: 11, inputMode: 'numeric' })}
        {texto('emisor_razon_social', { maxLength: 200, title: visible.emisor_razon_social })}
        {texto('cliente_documento', { maxLength: 11, inputMode: 'numeric' })}
        {texto('cliente_nombre', { maxLength: 200, title: visible.cliente_nombre })}
      </fieldset>

      <ItemsEditor
        filas={visible.items}
        alCambiar={(items) => {
          setBorrador((b) => ({ ...b, items }))
          setErrores({})
          setHecho('')
        }}
        detalle={detalle}
        observaciones={observaciones}
        errores={errores}
        soloLectura={anulado}
      />

      <fieldset className="grid min-w-0 gap-3 sm:grid-cols-3">
        <legend className="mb-2 font-medium">Totales</legend>
        {texto('op_gravada', importe)}
        {texto('igv', importe)}
        {texto('total', importe)}
      </fieldset>

      <div className="sticky bottom-0 z-10 -mx-1 grid gap-2 border-t bg-background px-1 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
        {error && <ErrorAviso error={error} />}
        {Object.keys(errores).length > 0 && (
          <p role="alert" className="text-sm text-destructive">
            Corrige los campos marcados antes de guardar.
          </p>
        )}
        <div className="flex flex-wrap items-center gap-2 *:pointer-coarse:h-11">
          {!anulado && (
            <Button type="submit" size="lg" disabled={!sucio || enCurso !== null}>
              {enCurso === 'guardar' && <Spinner />} Guardar corrección
            </Button>
          )}
          {(detalle.estado === 'VALIDADO' || detalle.estado === 'REVISAR') && (
            <Button type="button" size="lg" variant="outline" disabled={sucio || enCurso !== null} onClick={() => cambiarEstado('APROBADO')}>
              {enCurso === 'APROBADO' && <Spinner />} Aprobar
            </Button>
          )}
          {detalle.estado === 'APROBADO' && (
            <Button type="button" size="lg" variant="outline" disabled={sucio || enCurso !== null} onClick={() => cambiarEstado('REVISAR')}>
              {enCurso === 'REVISAR' && <Spinner />} Quitar aprobación
            </Button>
          )}
          {sucio && (
            <Button
              type="button"
              size="lg"
              variant="ghost"
              disabled={enCurso !== null}
              onClick={() => {
                setBorrador(crearBorrador(detalle.datos))
                setErrores({})
              }}
            >
              Descartar cambios
            </Button>
          )}
          {anulado ? (
            <Button type="button" size="lg" disabled={enCurso !== null} onClick={() => cambiarEstado('REVISAR')}>
              {enCurso === 'REVISAR' && <Spinner />} Reactivar
            </Button>
          ) : (
            <AlertDialog>
              <AlertDialogTrigger asChild>
                <Button type="button" size="lg" variant="destructive" className="ml-auto" disabled={enCurso !== null}>
                  {enCurso === 'ANULADO' && <Spinner />} Anular
                </Button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>¿Anular este comprobante?</AlertDialogTitle>
                  <AlertDialogDescription>
                    Dejará de salir en la lista y de sumar en los totales. Podrás reactivarlo desde «Anulados».
                    {sucio && ' Los cambios sin guardar se perderán.'}
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>Cancelar</AlertDialogCancel>
                  <AlertDialogAction variant="destructive" onClick={() => cambiarEstado('ANULADO')}>
                    Anular
                  </AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          )}
        </div>
        <p role="status" className="text-sm text-muted-foreground empty:sr-only">
          {sucio ? (detalle.estado !== 'APROBADO' ? 'Cambios sin guardar. Guárdalos antes de aprobar.' : 'Cambios sin guardar.') : hecho}
        </p>
      </div>
    </form>
  )
}

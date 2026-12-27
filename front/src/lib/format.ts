const numero = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const SIMBOLOS: Record<string, string> = { PEN: 'S/', USD: 'US$' }

/** "S/ 1,234.56" · "US$ 1,234.56". Sin moneda conocida, solo el número. */
export function monto(valor: number | string | null | undefined, moneda?: string | null): string {
  if (valor === null || valor === undefined || valor === '') return '—'
  const n = Number(valor)
  if (!Number.isFinite(n)) return String(valor)
  const simbolo = moneda ? SIMBOLOS[moneda] : undefined
  const texto = numero.format(Math.abs(n))
  return `${n < 0 ? '-' : ''}${simbolo ? `${simbolo} ` : ''}${texto}`
}

function fechaReal(anio: number, mes: number, dia: number): boolean {
  const f = new Date(Date.UTC(anio, mes - 1, dia))
  return f.getUTCFullYear() === anio && f.getUTCMonth() === mes - 1 && f.getUTCDate() === dia
}

/** "2026-05-10" → "10/05/2026", sin pasar por zonas horarias. Lo que no es una fecha queda igual. */
export function fecha(valor: string | null | undefined): string {
  if (!valor) return '—'
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(valor)
  if (!m || !fechaReal(+m[1], +m[2], +m[3])) return valor
  return `${m[3]}/${m[2]}/${m[1]}`
}

/** "10/05/2026" o "2026-05-10" → "2026-05-10"; `null` si no es una fecha que exista. */
export function fechaIso(texto: string): string | null {
  const t = texto.trim()
  let m = /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$/.exec(t)
  let partes = m ? [m[3], m[2], m[1]] : null
  if (!partes) {
    m = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(t)
    partes = m ? [m[1], m[2], m[3]] : null
  }
  if (!partes || !fechaReal(+partes[0], +partes[1], +partes[2])) return null
  return `${partes[0]}-${partes[1].padStart(2, '0')}-${partes[2].padStart(2, '0')}`
}

/** Fecha y hora local "DD/MM/AAAA HH:mm" a partir de ISO 8601 (UTC si no trae zona). */
export function fechaHora(iso: string): string {
  const conZona = /(Z|[+-]\d{2}:?\d{2})$/.test(iso) ? iso : `${iso}Z`
  const f = new Date(conZona)
  if (Number.isNaN(f.getTime())) return iso
  const dos = (n: number) => String(n).padStart(2, '0')
  return `${dos(f.getDate())}/${dos(f.getMonth() + 1)}/${f.getFullYear()} ${dos(f.getHours())}:${dos(f.getMinutes())}`
}

/** Entero con separador de miles: 1284000 → "1,284,000" (mismo formato que los montos). */
export const entero = (n: number) => n.toLocaleString('en-US')

export function plural(n: number, uno: string, varios: string): string {
  return `${entero(n)} ${n === 1 ? uno : varios}`
}

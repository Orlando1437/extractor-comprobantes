import { describe, expect, it } from 'vitest'
import { entero, fecha, fechaHora, fechaIso, monto, plural } from './format'

describe('monto', () => {
  it('usa el símbolo de la moneda con miles y dos decimales', () => {
    expect(monto(1234.56, 'PEN')).toBe('S/ 1,234.56')
    expect(monto('1180.00', 'USD')).toBe('US$ 1,180.00')
    expect(monto(-5, 'PEN')).toBe('-S/ 5.00')
    expect(monto(0, 'PEN')).toBe('S/ 0.00')
  })
  it('sin moneda o sin valor', () => {
    expect(monto(10, null)).toBe('10.00')
    expect(monto(null, 'PEN')).toBe('—')
  })
})

describe('fechas', () => {
  it('muestra DD/MM/AAAA sin correr el día', () => {
    expect(fecha('2026-05-01')).toBe('01/05/2026')
    expect(fecha(null)).toBe('—')
  })
  it('deja tal cual lo que no es una fecha', () => {
    expect(fecha('31 de mayo')).toBe('31 de mayo')
    expect(fecha('2026-02-31')).toBe('2026-02-31')
  })
  it('convierte a ISO solo fechas que existen', () => {
    expect(fechaIso('5/3/2026')).toBe('2026-03-05')
    expect(fechaIso('2026-03-05')).toBe('2026-03-05')
    expect(fechaIso('31/02/2026')).toBeNull()
    expect(fechaIso('mañana')).toBeNull()
  })
  it('fecha y hora: sin zona se toma como UTC', () => {
    expect(fechaHora('2026-05-10T12:00:00')).toBe(fechaHora('2026-05-10T12:00:00Z'))
    expect(fechaHora('2026-05-10T12:00:00+00:00')).toMatch(/^10\/05\/2026 \d{2}:00$/)
  })
  it('plural', () => {
    expect(plural(1, 'ítem', 'ítems')).toBe('1 ítem')
    expect(plural(0, 'ítem', 'ítems')).toBe('0 ítems')
  })
})

describe('datos extremos', () => {
  it('separa los miles en conteos grandes', () => {
    expect(entero(1284000)).toBe('1,284,000')
    expect(entero(0)).toBe('0')
    expect(plural(1234, 'observación', 'observaciones')).toBe('1,234 observaciones')
  })
  it('no recorta montos enormes ni negativos', () => {
    expect(monto(999999999999, 'USD')).toBe('US$ 999,999,999,999.00')
    expect(monto(-42.5, 'PEN')).toBe('-S/ 42.50')
  })
  it('muestra tal cual una fecha imposible que leyó el modelo', () => {
    expect(fecha('2026-13-45')).toBe('2026-13-45')
  })
  it('acepta la fecha escrita con el teclado decimal del teléfono', () => {
    expect(fechaIso('5.3.2026')).toBe('2026-03-05')
  })
})

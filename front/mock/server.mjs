// Backend SIMULADO según ../../docs/contrato-api.md, solo para probar la interfaz. No entra en el build.
//   node mock/server.mjs            (puerto 8145)
//   VITE_API_URL=http://localhost:8145 npm run dev
// El nombre del archivo subido fuerza un caso: "dup", "503", "502", "422", "revisar".
import { createServer } from 'node:http'
import { readdirSync, readFileSync } from 'node:fs'
import path from 'node:path'

const PUERTO = Number(process.env.PUERTO || 8145)
const DEMORA = Number(process.env.DEMORA || 2500)
const CARPETA = path.resolve(import.meta.dirname, '../../datos/comprobantes/ajuste')

let muestras = []
try {
  muestras = readdirSync(CARPETA)
    .filter((f) => /\.(png|jpg)$/.test(f))
    .map((f) => ({ archivo: f, datos: JSON.parse(readFileSync(path.join(CARPETA, f.replace(/\.\w+$/, '.json')), 'utf8')) }))
} catch {
  console.warn('Sin comprobantes de muestra en', CARPETA)
}
const CLAVES = ['tipo', 'serie', 'numero', 'fecha_emision', 'fecha_vencimiento', 'emisor_ruc', 'emisor_razon_social', 'cliente_documento', 'cliente_nombre', 'moneda', 'items', 'op_gravada', 'igv', 'total']

function validar(d) {
  const obs = []
  const o = (campo, codigo, mensaje) => obs.push({ campo, codigo, mensaje })
  if (!d.emisor_razon_social) o('emisor_razon_social', 'campo-faltante', 'No se encontró emisor razon social.')
  d.items.forEach((i, k) => {
    if (Math.abs(i.cantidad * i.valor_unitario - i.importe) > 0.05)
      o(`items.${k + 1}`, 'importe-item', `Ítem ${k + 1}: ${i.cantidad} × ${i.valor_unitario} no da ${i.importe}.`)
  })
  if (d.op_gravada != null && d.igv != null && Math.abs(d.op_gravada + d.igv - d.total) > 0.05)
    o('total', 'total-no-cuadra', `Op. gravada + IGV = ${(d.op_gravada + d.igv).toFixed(2)}, pero el total dice ${d.total?.toFixed(2)}.`)
  return obs
}

let siguiente = 1
const base = []
function crear(muestra, nombre, alterar) {
  const datos = structuredClone(Object.fromEntries(CLAVES.map((k) => [k, muestra.datos[k] ?? null])))
  datos.items = datos.items.map(({ descripcion, cantidad, valor_unitario, importe }) => ({ descripcion, cantidad, valor_unitario, importe }))
  const datos_modelo = structuredClone(datos)
  alterar?.(datos, datos_modelo)
  const observaciones = validar(datos)
  const ahora = new Date().toISOString()
  const c = { id: siguiente++, archivo_nombre: nombre, archivo: muestra.archivo, estado: observaciones.length ? 'REVISAR' : 'VALIDADO', datos, datos_modelo, observaciones, correcciones: [], modelo: 'qwen2.5vl:7b', segundos: 8.4, creado_en: ahora, actualizado_en: ahora }
  base.unshift(c)
  return c
}
const malo = (d, m) => {
  d.total = +(d.total + 10).toFixed(2)
  d.items[0].importe = +(d.items[0].importe + 1).toFixed(2)
  m.total = d.total
  m.emisor_ruc = '20452059970'
}
for (let i = 0; muestras.length && i < 26; i++) {
  const m = muestras[i % muestras.length]
  const c = crear(m, m.archivo, i % 3 === 0 ? malo : undefined)
  if (i % 7 === 1) c.estado = 'APROBADO'
  if (i === 5) c.estado = 'ANULADO'
}

const fila = (c) => ({ id: c.id, archivo_nombre: c.archivo_nombre, estado: c.estado, tipo: c.datos.tipo, serie: c.datos.serie, numero: c.datos.numero, fecha_emision: c.datos.fecha_emision, emisor_ruc: c.datos.emisor_ruc, emisor_razon_social: c.datos.emisor_razon_social, moneda: c.datos.moneda, total: c.datos.total?.toFixed(2) ?? null, total_observaciones: c.observaciones.length, creado_en: c.creado_en })
const detalle = (c) => ({ ...fila(c), datos: c.datos, datos_modelo: c.datos_modelo, observaciones: c.observaciones, correcciones: c.correcciones, modelo: c.modelo, segundos: c.segundos, actualizado_en: c.actualizado_en })

const CORS = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'GET,POST,PATCH,OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type' }
function enviar(res, status, cuerpo, tipo = 'application/json') {
  res.writeHead(status, { ...CORS, 'Content-Type': tipo })
  res.end(tipo.includes('json') ? JSON.stringify(cuerpo) : cuerpo)
}
const ok = (res, data, status = 200) => enviar(res, status, { success: true, message: 'ok', data })
const fallo = (res, status, codigo, title, detail, data = null) =>
  enviar(res, status, { type: `errores.md#${codigo}`, title, status, detail, instance: '', success: false, message: detail, data }, 'application/problem+json')

createServer(async (req, res) => {
  const url = new URL(req.url, 'http://x')
  const trozos = []
  for await (const t of req) trozos.push(t)
  const cuerpo = Buffer.concat(trozos)
  if (req.method === 'OPTIONS') return enviar(res, 204, '', 'text/plain')
  const q = url.searchParams
  const estado = q.get('estado')
  const visibles = () => base.filter((c) => (estado ? c.estado === estado : c.estado !== 'ANULADO'))

  if (url.pathname === '/health') return enviar(res, 200, { status: 'ok', database: 'ok', ollama: { status: 'ok', modelo: 'qwen2.5vl:7b' } })
  if (url.pathname === '/api/comprobantes' && req.method === 'POST') {
    const nombre = /filename="([^"]*)"/.exec(cuerpo.toString('latin1'))?.[1] ?? 'archivo.png'
    await new Promise((r) => setTimeout(r, DEMORA))
    if (nombre.includes('dup')) return fallo(res, 409, 'comprobante-duplicado', 'Comprobante duplicado', 'Este archivo ya se cargó como el comprobante 2.', { id_comprobante: 2 })
    if (nombre.includes('503')) return fallo(res, 503, 'ollama-no-disponible', 'Modelo no disponible', 'No se pudo conectar con Ollama.')
    if (nombre.includes('502')) return fallo(res, 502, 'respuesta-llm-invalida', 'Respuesta del modelo no válida', 'El modelo no devolvió datos legibles.')
    if (nombre.includes('422')) return fallo(res, 422, 'archivo-ilegible', 'Archivo ilegible', 'No se pudo abrir el archivo.')
    return ok(res, detalle(crear(muestras[siguiente % muestras.length], nombre, nombre.includes('revisar') ? malo : undefined)), 201)
  }
  if (url.pathname === '/api/comprobantes') {
    const buscar = (q.get('buscar') ?? '').toLowerCase()
    const lista = visibles().filter((c) => !buscar || [c.datos.serie, c.datos.numero, c.datos.emisor_ruc, c.datos.emisor_razon_social, c.archivo_nombre].join(' ').toLowerCase().includes(buscar))
    const limit = Number(q.get('limit') ?? 50)
    const offset = Number(q.get('offset') ?? 0)
    return ok(res, { items: lista.slice(offset, offset + limit).map(fila), total: lista.length, limit, offset })
  }
  if (url.pathname === '/api/comprobantes/resumen') {
    const por_estado = { VALIDADO: 0, REVISAR: 0, APROBADO: 0, ANULADO: 0 }
    const total_aceptado = {}
    for (const c of base) {
      por_estado[c.estado]++
      if (['VALIDADO', 'APROBADO'].includes(c.estado) && c.datos.moneda) total_aceptado[c.datos.moneda] = +((total_aceptado[c.datos.moneda] ?? 0) + c.datos.total).toFixed(2)
    }
    return ok(res, { por_estado, total_aceptado })
  }
  if (url.pathname === '/api/comprobantes/exportar')
    return enviar(res, 200, ['id,estado,total', ...visibles().map((c) => `${c.id},${c.estado},${c.datos.total}`)].join('\n'), 'text/csv; charset=utf-8')

  const m = /^\/api\/comprobantes\/(\d+)(\/imagen|\/estado)?$/.exec(url.pathname)
  const c = m && base.find((x) => x.id === Number(m[1]))
  if (!c) return fallo(res, 404, 'comprobante-no-encontrado', 'Comprobante no encontrado', 'Ese comprobante no existe.')
  if (m[2] === '/imagen') return enviar(res, 200, readFileSync(path.join(CARPETA, c.archivo)), c.archivo.endsWith('.png') ? 'image/png' : 'image/jpeg')
  if (req.method === 'PATCH') {
    const json = JSON.parse(cuerpo.toString('utf8'))
    if (m[2] === '/estado') c.estado = json.estado === 'REVISAR' ? (c.observaciones.length ? 'REVISAR' : 'VALIDADO') : json.estado
    else {
      if (c.estado === 'ANULADO') return fallo(res, 409, 'comprobante-anulado', 'Comprobante anulado', 'Reactívalo para corregirlo.')
      for (const k of CLAVES)
        if (JSON.stringify(json.datos[k]) !== JSON.stringify(c.datos[k]))
          c.correcciones.push({ campo: k, valor_anterior: c.datos[k], valor_nuevo: json.datos[k], creado_en: new Date().toISOString() })
      c.datos = json.datos
      c.observaciones = validar(c.datos)
      if (c.estado !== 'APROBADO') c.estado = c.observaciones.length ? 'REVISAR' : 'VALIDADO'
    }
  }
  ok(res, detalle(c))
}).listen(PUERTO, '127.0.0.1', () => console.log(`Mock en http://localhost:${PUERTO}`))

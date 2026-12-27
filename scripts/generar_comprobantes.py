"""Genera facturas y boletas electrónicas FICTICIAS con su respuesta correcta.

Cada comprobante se guarda como imagen (PNG/JPG) o PDF y al lado un JSON con los datos que
debería extraer el modelo. Todo es inventado: empresas, RUC (con dígito verificador válido pero
generados al azar), productos y montos. Cada imagen lleva la marca "DOCUMENTO FICTICIO".

Tres niveles de dificultad:
- limpia:     render directo, como un PDF generado por el sistema de facturación.
- escaneada:  gris, ruido, poca resolución, leve giro y compresión JPEG.
- foto:       perspectiva, giro, sombra, fondo y desenfoque, como una foto con el celular.

Un 10 % de los comprobantes trae un error a propósito en los montos impresos (IGV o total que no
cuadran): el extractor debe leerlos tal cual y la validación debe mandarlos a REVISAR.

Uso:
    python scripts/generar_comprobantes.py --cantidad 60 --semilla 2026 --salida datos/comprobantes/ajuste
"""
import argparse
import json
import math
import random
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

IGV = Decimal("0.18")
ANCHO, ALTO = 1240, 1754  # A4 a 150 ppp

EMPRESAS = [
    "Distribuidora Andina del Norte", "Comercial Pacífico Sur", "Inversiones Huáscar", "Tecnología Nazca",
    "Suministros Chavín", "Corporación Mistiana", "Grupo Ucayali", "Servicios Paracas", "Importaciones Kuélap",
    "Ferretería El Misti", "Librería Vallejo", "Papelera Amazónica", "Soluciones Titicaca", "Ópticas Caral",
    "Agroindustrias Moche", "Química Sipán", "Logística Huascarán", "Muebles Colca", "Textiles Paracas",
    "Electrónica Machu Picchu",
]
SUFIJOS = ["S.A.C.", "E.I.R.L.", "S.A.", "S.R.L."]
NOMBRES = ["Lucía", "Jorge", "Carmen", "Luis", "Rosa", "Miguel", "Ana", "Pedro", "Elena", "Raúl", "Sofía", "Hugo"]
APELLIDOS = ["Quispe", "Flores", "Huamán", "Rojas", "Mendoza", "Chávez", "Torres", "Vargas", "Castillo",
             "Ramírez", "Salazar", "Gutiérrez", "Paredes", "Núñez"]
CALLES = ["Av. Los Próceres", "Jr. Junín", "Av. Arequipa", "Calle Las Begonias", "Av. Grau", "Jr. Ica",
          "Av. Brasil", "Calle Los Pinos", "Av. La Marina", "Jr. Callao"]
DISTRITOS = ["Lima", "Miraflores", "San Isidro", "Surquillo", "Ate", "Los Olivos", "Arequipa", "Trujillo",
             "Chiclayo", "Piura", "Cusco"]
PRODUCTOS = [
    ("Papel bond A4 75 g (millar)", 18, 32), ("Tóner HP 85A compatible", 60, 140), ("Mouse óptico USB", 12, 45),
    ("Teclado multimedia", 25, 90), ("Cable HDMI 2 m", 8, 30), ("Memoria USB 64 GB", 20, 55),
    ("Silla ergonómica giratoria", 280, 690), ("Escritorio melamina 1.20 m", 320, 780), ("Archivador palanca", 5, 14),
    ("Lapicero azul (caja x 50)", 18, 40), ("Monitor 24 pulgadas", 450, 980), ("Disco SSD 1 TB", 210, 420),
    ("Router inalámbrico AC1200", 95, 260), ("Servicio de mantenimiento preventivo", 150, 600),
    ("Instalación de punto de red", 60, 180), ("Licencia antivirus 1 año", 70, 160), ("Cinta de embalaje x 6", 12, 28),
    ("Engrapador metálico", 15, 48), ("Pizarra acrílica 120x80", 120, 290), ("Proyector multimedia", 1200, 2600),
    ("Cartucho de tinta negro", 35, 95), ("Calculadora científica", 40, 120), ("Laptop 14 pulgadas i5", 2100, 3900),
    ("Audífonos con micrófono", 30, 110), ("Estabilizador 1000 VA", 80, 190),
]
UNIDADES = ["NIU", "UND", "ZZ", "CJA"]


def dinero(valor) -> Decimal:
    return Decimal(valor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def digito_ruc(primeros10: str) -> int:
    factores = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]
    resto = 11 - sum(int(d) * f for d, f in zip(primeros10, factores)) % 11
    return {10: 0, 11: 1}.get(resto, resto)


def ruc(rnd: random.Random, prefijo: str = "20") -> str:
    base = prefijo + "".join(str(rnd.randint(0, 9)) for _ in range(8))
    return base + str(digito_ruc(base))


def formato(valor: Decimal) -> str:
    return f"{valor:,.2f}"


# --- datos -------------------------------------------------------------------------------------

def datos_comprobante(rnd: random.Random, indice: int) -> dict:
    tipo = rnd.choices(["FACTURA", "BOLETA"], [65, 35])[0]
    serie = ("F" if tipo == "FACTURA" else "B") + rnd.choice(["001", "002", "003", "010"])
    emisor = f"{rnd.choice(EMPRESAS)} {rnd.choice(SUFIJOS)}"
    if tipo == "FACTURA":
        cliente_doc = ruc(rnd, rnd.choice(["20", "20", "10"]))
        cliente = (f"{rnd.choice(EMPRESAS)} {rnd.choice(SUFIJOS)}" if cliente_doc.startswith("20")
                   else f"{rnd.choice(APELLIDOS).upper()} {rnd.choice(APELLIDOS).upper()} {rnd.choice(NOMBRES).upper()}")
    else:
        cliente_doc = "".join(str(rnd.randint(0, 9)) for _ in range(8)) if rnd.random() < 0.7 else None
        cliente = f"{rnd.choice(NOMBRES)} {rnd.choice(APELLIDOS)} {rnd.choice(APELLIDOS)}" if cliente_doc else "CLIENTES VARIOS"
    moneda = rnd.choices(["PEN", "USD"], [85, 15])[0]
    items = []
    for desc, minimo, maximo in rnd.sample(PRODUCTOS, rnd.randint(1, 8)):
        cantidad = rnd.choice([1, 1, 1, 2, 2, 3, 4, 5, 6, 10, 12, 20, 25])
        precio = dinero(rnd.uniform(minimo, maximo) / (3.75 if moneda == "USD" else 1))
        items.append({"descripcion": desc, "unidad": rnd.choice(UNIDADES), "cantidad": cantidad,
                      "valor_unitario": precio, "importe": dinero(precio * cantidad)})
    gravada = sum((i["importe"] for i in items), Decimal("0"))
    igv = dinero(gravada * IGV)
    total = gravada + igv
    inconsistente = rnd.random() < 0.10
    if inconsistente:  # el documento imprime un monto mal calculado (lo debe detectar la validación)
        if rnd.random() < 0.5:
            igv = dinero(igv + Decimal(rnd.choice([1, 5, 10, 0.5])))
        else:
            total = dinero(total + Decimal(rnd.choice([1, 10, 100, 2.5])))
    emision = date(2026, 1, 1) + timedelta(days=rnd.randint(0, 340))
    return {
        "id": f"C{indice:04d}",
        "tipo": tipo, "serie": serie, "numero": str(rnd.randint(1, 99999)).zfill(8 if rnd.random() < 0.6 else rnd.randint(1, 7)),
        "fecha_emision": emision.isoformat(),
        "fecha_vencimiento": (emision + timedelta(days=rnd.choice([15, 30, 45, 60]))).isoformat()
        if tipo == "FACTURA" and rnd.random() < 0.5 else None,
        "emisor_ruc": ruc(rnd), "emisor_razon_social": emisor,
        "emisor_direccion": f"{rnd.choice(CALLES)} {rnd.randint(100, 2999)}, {rnd.choice(DISTRITOS)}",
        "cliente_documento": cliente_doc, "cliente_nombre": cliente,
        "moneda": moneda, "items": items, "op_gravada": gravada, "igv": igv, "total": total,
        "inconsistente": inconsistente,
    }


# --- dibujo ------------------------------------------------------------------------------------

class Fuentes:
    """Fuentes del sistema si existen (Windows o DejaVu en Linux); si no, la de Pillow."""

    CANDIDATAS = {
        "arial": ("arial.ttf", "arialbd.ttf"), "calibri": ("calibri.ttf", "calibrib.ttf"),
        "verdana": ("verdana.ttf", "verdanab.ttf"), "consola": ("consola.ttf", "consolab.ttf"),
        "dejavu": ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
    }
    CARPETAS = [Path("C:/Windows/Fonts"), Path("/usr/share/fonts/truetype/dejavu"), Path("/usr/share/fonts/TTF")]

    def __init__(self, nombre: str):
        normal, negrita = self.CANDIDATAS[nombre]
        self.normal, self.negrita = self._buscar(normal), self._buscar(negrita)

    def _buscar(self, archivo: str) -> str | None:
        return next((str(c / archivo) for c in self.CARPETAS if (c / archivo).exists()), None)

    def __call__(self, tamano: int, negrita: bool = False) -> ImageFont.FreeTypeFont:
        ruta = self.negrita if negrita else self.normal
        return ImageFont.truetype(ruta, tamano) if ruta else ImageFont.load_default(tamano)

    @classmethod
    def disponibles(cls) -> list[str]:
        return [n for n in cls.CANDIDATAS if Fuentes(n).normal] or ["arial"]


def dibujar(d: dict, rnd: random.Random) -> Image.Image:
    f = Fuentes(rnd.choice(Fuentes.disponibles()))
    color = rnd.choice([(20, 60, 120), (130, 20, 30), (20, 100, 60), (60, 60, 60), (90, 40, 120)])
    img = Image.new("RGB", (ANCHO, ALTO), "white")
    g = ImageDraw.Draw(img)
    m = 70
    simbolo = "S/" if d["moneda"] == "PEN" else "US$"
    nombre_tipo = "FACTURA ELECTRÓNICA" if d["tipo"] == "FACTURA" else "BOLETA DE VENTA ELECTRÓNICA"
    caja_derecha = rnd.random() < 0.7  # diseño clásico (recuadro a la derecha) o banda superior

    if caja_derecha:
        g.text((m, m), d["emisor_razon_social"], font=f(30, True), fill=color)
        g.text((m, m + 46), d["emisor_direccion"], font=f(20), fill="black")
        g.text((m, m + 76), "Teléfono: (01) " + str(rnd.randint(2000000, 7999999)), font=f(20), fill="black")
        x0 = ANCHO - m - 420
        g.rectangle((x0, m, ANCHO - m, m + 170), outline=color, width=3)
        for k, (texto, fuente) in enumerate([(f"R.U.C. {d['emisor_ruc']}", f(26, True)), (nombre_tipo, f(22, True)),
                                             (f"{d['serie']}-{d['numero']}", f(26, True))]):
            ancho = g.textlength(texto, font=fuente)
            g.text((x0 + (420 - ancho) / 2, m + 18 + k * 50), texto, font=fuente, fill=color if k == 1 else "black")
        y = m + 220
    else:
        g.rectangle((0, 0, ANCHO, 150), fill=color)
        g.text((m, 30), d["emisor_razon_social"], font=f(32, True), fill="white")
        g.text((m, 82), f"RUC: {d['emisor_ruc']}   ·   {d['emisor_direccion']}", font=f(20), fill="white")
        g.text((m, 180), nombre_tipo, font=f(28, True), fill=color)
        g.text((m, 222), f"N° {d['serie']} - {d['numero']}", font=f(26, True), fill="black")
        y = 290

    fecha = date.fromisoformat(d["fecha_emision"])
    fecha_txt = fecha.strftime("%d/%m/%Y") if rnd.random() < 0.85 else fecha.strftime("%d-%m-%Y")
    etiqueta_doc = "RUC" if d["tipo"] == "FACTURA" else "DNI"
    filas = [("Fecha de emisión:", fecha_txt)]
    if d["fecha_vencimiento"]:
        filas.append(("Fecha de vencimiento:", date.fromisoformat(d["fecha_vencimiento"]).strftime("%d/%m/%Y")))
    filas += [("Señor(es):", d["cliente_nombre"])]
    if d["cliente_documento"]:
        filas.append((f"{etiqueta_doc}:", d["cliente_documento"]))
    filas.append(("Moneda:", "SOLES" if d["moneda"] == "PEN" else "DÓLARES AMERICANOS"))
    for etiqueta, valor in filas:
        g.text((m, y), etiqueta, font=f(21, True), fill="black")
        g.text((m + 270, y), valor, font=f(21), fill="black")
        y += 34
    y += 20

    # tabla de ítems
    cols = [("Cant.", m, 90), ("Unid.", m + 90, 90), ("Descripción", m + 180, 560),
            ("V. Unitario", m + 740, 180), ("Importe", m + 920, ANCHO - 2 * m - 920)]
    g.rectangle((m, y, ANCHO - m, y + 40), fill=color)
    for titulo, x, ancho in cols:
        g.text((x + 8, y + 9), titulo, font=f(19, True), fill="white")
    y += 48
    for i in d["items"]:
        valores = [str(i["cantidad"]), i["unidad"], i["descripcion"], formato(i["valor_unitario"]), formato(i["importe"])]
        for (titulo, x, ancho), valor in zip(cols, valores):
            fuente = f(19)
            tx = x + ancho - 10 - g.textlength(valor, font=fuente) if titulo in ("V. Unitario", "Importe", "Cant.") else x + 8
            g.text((tx, y), valor, font=fuente, fill="black")
        y += 36
        g.line((m, y - 4, ANCHO - m, y - 4), fill=(210, 210, 210), width=1)
    y += 30

    # totales
    for etiqueta, valor, negrita in [("OP. GRAVADA", d["op_gravada"], False), ("I.G.V. (18%)", d["igv"], False),
                                     ("IMPORTE TOTAL", d["total"], True)]:
        texto = f"{simbolo} {formato(valor)}"
        fuente = f(24 if negrita else 21, negrita)
        g.text((ANCHO - m - 520, y), etiqueta, font=fuente, fill="black")
        g.text((ANCHO - m - 10 - g.textlength(texto, font=fuente), y), texto, font=fuente, fill="black")
        y += 40
    g.text((m, y + 30), "SON: " + en_letras(d["total"], d["moneda"]), font=f(19), fill="black")
    g.text((m, ALTO - 140), "Representación impresa del comprobante electrónico. Consulte en www.ejemplo-facturacion.test",
           font=f(17), fill=(90, 90, 90))
    return marca_ficticia(img, f)


def marca_ficticia(img: Image.Image, f: Fuentes) -> Image.Image:
    """Marca de agua en la zona vacía de abajo: identifica el documento como de prueba sin tapar datos."""
    capa = Image.new("RGBA", img.size, (0, 0, 0, 0))
    g = ImageDraw.Draw(capa)
    centro_y = ALTO - 330
    for texto, tamano, dy in [("DOCUMENTO FICTICIO", 84, -50), ("DATOS DE PRUEBA · SIN VALOR TRIBUTARIO", 34, 50)]:
        fuente = f(tamano, True)
        ancho = g.textlength(texto, font=fuente)
        g.text(((ANCHO - ancho) / 2, centro_y + dy - tamano / 2), texto, font=fuente, fill=(200, 0, 0, 45))
    capa = capa.rotate(8, center=(ANCHO / 2, centro_y))
    return Image.alpha_composite(img.convert("RGBA"), capa).convert("RGB")


UNIDADES_TXT = ["", "UNO", "DOS", "TRES", "CUATRO", "CINCO", "SEIS", "SIETE", "OCHO", "NUEVE", "DIEZ", "ONCE", "DOCE",
                "TRECE", "CATORCE", "QUINCE", "DIECISÉIS", "DIECISIETE", "DIECIOCHO", "DIECINUEVE", "VEINTE"]
DECENAS = ["", "", "VEINTI", "TREINTA", "CUARENTA", "CINCUENTA", "SESENTA", "SETENTA", "OCHENTA", "NOVENTA"]
CENTENAS = ["", "CIENTO", "DOSCIENTOS", "TRESCIENTOS", "CUATROCIENTOS", "QUINIENTOS", "SEISCIENTOS", "SETECIENTOS",
            "OCHOCIENTOS", "NOVECIENTOS"]


def _menor_mil(n: int) -> str:
    if n == 0:
        return ""
    if n == 100:
        return "CIEN"
    c, resto = divmod(n, 100)
    partes = [CENTENAS[c]] if c else []
    if resto <= 20:
        partes.append(UNIDADES_TXT[resto])
    elif resto < 30:
        partes.append("VEINTI" + UNIDADES_TXT[resto - 20])
    else:
        d, u = divmod(resto, 10)
        partes.append(DECENAS[d] + (f" Y {UNIDADES_TXT[u]}" if u else ""))
    return " ".join(p for p in partes if p)


def en_letras(valor: Decimal, moneda: str) -> str:
    entero = int(valor)
    centimos = int((valor - entero) * 100)
    miles, resto = divmod(entero, 1000)
    texto = ("MIL" if miles == 1 else f"{_menor_mil(miles)} MIL" if miles else "") + (" " + _menor_mil(resto) if resto else "")
    texto = texto.strip() or "CERO"
    return f"{texto} CON {centimos:02d}/100 {'SOLES' if moneda == 'PEN' else 'DÓLARES AMERICANOS'}"


# --- degradaciones -----------------------------------------------------------------------------

def escaneada(img: Image.Image, rnd: random.Random) -> Image.Image:
    import numpy as np
    img = img.convert("L").rotate(rnd.uniform(-1.5, 1.5), expand=False, fillcolor=255, resample=Image.BICUBIC)
    escala = rnd.uniform(0.6, 0.8)
    img = img.resize((int(ANCHO * escala), int(ALTO * escala)), Image.BILINEAR)
    arr = np.asarray(img).astype("float32")
    arr += np.random.default_rng(rnd.randint(0, 10**6)).normal(0, rnd.uniform(6, 14), arr.shape)
    img = Image.fromarray(arr.clip(0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(rnd.uniform(0.3, 0.8)))
    return img.convert("RGB")


def _coeficientes(origen, destino):
    import numpy as np
    filas = []
    for (x, y), (u, v) in zip(destino, origen):
        filas.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        filas.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    return np.linalg.solve(np.array(filas, dtype=float), np.array(origen, dtype=float).reshape(8)).tolist()


def foto(img: Image.Image, rnd: random.Random) -> Image.Image:
    import numpy as np
    fondo = rnd.choice([(120, 100, 80), (60, 60, 70), (170, 160, 150), (90, 110, 90)])
    lienzo = Image.new("RGB", (ANCHO + 240, ALTO + 240), fondo)
    lienzo.paste(img, (120, 120))
    w, h = lienzo.size
    j = lambda: rnd.uniform(0, 90)  # noqa: E731
    destino = [(j(), j()), (w - j(), j()), (w - j(), h - j()), (j(), h - j())]
    lienzo = lienzo.transform((w, h), Image.PERSPECTIVE, _coeficientes([(0, 0), (w, 0), (w, h), (0, h)], destino),
                              Image.BICUBIC, fillcolor=fondo)
    lienzo = lienzo.rotate(rnd.uniform(-6, 6), resample=Image.BICUBIC, fillcolor=fondo)
    # sombra: degradado oscuro desde un lado
    arr = np.asarray(lienzo).astype("float32")
    angulo = rnd.uniform(0, 2 * math.pi)
    xs, ys = np.meshgrid(np.linspace(-1, 1, w), np.linspace(-1, 1, h))
    sombra = 1 - rnd.uniform(0.15, 0.35) * ((xs * math.cos(angulo) + ys * math.sin(angulo) + 1.4) / 2.8)
    arr *= sombra[..., None]
    img = Image.fromarray(arr.clip(0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(rnd.uniform(0.4, 1.0)))
    escala = rnd.uniform(0.7, 0.9)
    return img.resize((int(w * escala), int(h * escala)), Image.BILINEAR)


# --- salida ------------------------------------------------------------------------------------

def a_json(d: dict) -> dict:
    def conv(v):
        if isinstance(v, Decimal):
            return float(v)
        if isinstance(v, list):
            return [conv(x) for x in v]
        if isinstance(v, dict):
            return {k: conv(x) for k, x in v.items()}
        return v
    return conv(d)


def generar(cantidad: int, semilla: int, salida: Path) -> list[dict]:
    rnd = random.Random(semilla)
    salida.mkdir(parents=True, exist_ok=True)
    manifiesto = []
    for i in range(1, cantidad + 1):
        d = datos_comprobante(rnd, i)
        img = dibujar(d, rnd)
        nivel = rnd.choices(["limpia", "escaneada", "foto"], [40, 35, 25])[0]
        if nivel == "escaneada":
            img = escaneada(img, rnd)
        elif nivel == "foto":
            img = foto(img, rnd)
        if nivel == "limpia":
            formato_archivo = rnd.choices(["pdf", "png"], [60, 40])[0]
        elif nivel == "escaneada":
            formato_archivo = rnd.choices(["pdf", "jpg"], [50, 50])[0]
        else:
            formato_archivo = "jpg"
        archivo = f"{d['id']}.{formato_archivo}"
        if formato_archivo == "jpg":
            img.save(salida / archivo, quality=rnd.randint(55, 80) if nivel != "limpia" else 90)
        elif formato_archivo == "pdf":
            img.save(salida / archivo, resolution=150)
        else:
            img.save(salida / archivo)
        esperado = a_json({**d, "nivel": nivel, "archivo": archivo})
        (salida / f"{d['id']}.json").write_text(json.dumps(esperado, ensure_ascii=False, indent=2),
                                                encoding="utf-8", newline="\n")
        manifiesto.append({"id": d["id"], "archivo": archivo, "nivel": nivel, "tipo": d["tipo"],
                           "inconsistente": d["inconsistente"]})
    (salida / "manifiesto.json").write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2),
                                            encoding="utf-8", newline="\n")
    return manifiesto


def main() -> None:
    p = argparse.ArgumentParser(description="Genera comprobantes ficticios con su respuesta correcta")
    p.add_argument("--cantidad", type=int, default=60)
    p.add_argument("--semilla", type=int, default=2026)
    p.add_argument("--salida", default=str(Path(__file__).resolve().parents[1] / "datos" / "comprobantes" / "ajuste"))
    args = p.parse_args()
    m = generar(args.cantidad, args.semilla, Path(args.salida))
    niveles = {n: sum(1 for x in m if x["nivel"] == n) for n in ("limpia", "escaneada", "foto")}
    print(f"{len(m)} comprobantes en {args.salida}: {niveles}, {sum(x['inconsistente'] for x in m)} con montos mal impresos")


if __name__ == "__main__":
    main()

"""Métricas de la extracción. Funciones puras: comparan lo extraído con la respuesta correcta.

- Campo a campo: textos sin tildes ni puntuación, números de serie como entero, montos al céntimo.
- Por documento: "exacto" = todos los campos y todos los ítems bien.
- Validación: el sistema marca VALIDADO o REVISAR. Lo grave es el ERROR SILENCIOSO: un comprobante
  VALIDADO que tiene algún dato mal (nadie lo revisaría). Una FALSA ALARMA (REVISAR con todo bien)
  solo cuesta tiempo de una persona.
"""
import re
import unicodedata

CAMPOS = ["tipo", "serie", "numero", "fecha_emision", "fecha_vencimiento", "emisor_ruc", "emisor_razon_social",
          "cliente_documento", "cliente_nombre", "moneda", "op_gravada", "igv", "total"]
CAMPOS_ITEM = ["descripcion", "cantidad", "valor_unitario", "importe"]
TEXTOS = {"emisor_razon_social", "cliente_nombre", "descripcion"}
MONTOS = {"op_gravada", "igv", "total", "cantidad", "valor_unitario", "importe"}


def comparable(valor) -> str:
    if valor is None:
        return ""
    s = unicodedata.normalize("NFD", str(valor).upper())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = s.replace(".", "")  # "S.A.C." = "SAC"
    return " ".join(re.sub(r"[^\w\s]", " ", s).split())


def igual(campo: str, esperado, obtenido) -> bool:
    if esperado in (None, "") or obtenido in (None, ""):
        return esperado in (None, "") and obtenido in (None, "")
    if campo in TEXTOS:
        return comparable(esperado) == comparable(obtenido)
    if campo in MONTOS:
        try:
            return abs(float(esperado) - float(obtenido)) < 0.005
        except (TypeError, ValueError):
            return False
    if campo == "numero":
        return str(esperado).lstrip("0") == str(obtenido).lstrip("0")
    return str(esperado) == str(obtenido)


def comparar(esperado: dict, obtenido: dict) -> dict:
    """Lista de diferencias y conteos de campos correctos (cabecera + ítems)."""
    errores = []
    for c in CAMPOS:
        if not igual(c, esperado.get(c), obtenido.get(c)):
            errores.append({"campo": c, "esperado": esperado.get(c), "obtenido": obtenido.get(c)})
    items_e, items_o = esperado.get("items") or [], obtenido.get("items") or []
    if len(items_e) != len(items_o):
        errores.append({"campo": "items.cantidad_de_filas", "esperado": len(items_e), "obtenido": len(items_o)})
    campos_item = 0
    for k, ie in enumerate(items_e):
        io = items_o[k] if k < len(items_o) else {}
        for c in CAMPOS_ITEM:
            campos_item += 1
            if not igual(c, ie.get(c), io.get(c)):
                errores.append({"campo": f"items.{k + 1}.{c}", "esperado": ie.get(c), "obtenido": io.get(c)})
    total = len(CAMPOS) + campos_item
    malos = sum(1 for e in errores if e["campo"] != "items.cantidad_de_filas")
    return {"errores": errores, "campos": total, "campos_ok": total - malos, "exacto": not errores}


def calificar(esperado: dict, obtenido: dict | None, observaciones: list[dict] | None, error: str | None = None) -> dict:
    if error or obtenido is None:
        return {"exacto": False, "campos": 0, "campos_ok": 0, "errores": [{"campo": "error", "obtenido": error}],
                "estado": "ERROR", "silencioso": False, "falsa_alarma": False, "inconsistente": esperado["inconsistente"],
                "inconsistente_detectado": False}
    r = comparar(esperado, obtenido)
    estado = "REVISAR" if observaciones else "VALIDADO"
    r.update(
        estado=estado,
        silencioso=estado == "VALIDADO" and not r["exacto"],
        falsa_alarma=estado == "REVISAR" and r["exacto"] and not esperado["inconsistente"],
        inconsistente=esperado["inconsistente"],
        inconsistente_detectado=esperado["inconsistente"] and estado == "REVISAR",
    )
    return r


def percentil(valores: list[float], p: float) -> float | None:
    if not valores:
        return None
    orden = sorted(valores)
    k = (len(orden) - 1) * p / 100
    piso = int(k)
    techo = min(piso + 1, len(orden) - 1)
    return round(orden[piso] + (orden[techo] - orden[piso]) * (k - piso), 2)


def resumir(filas: list[dict]) -> dict:
    def tasa(n, d):
        return round(n / d, 4) if d else None

    campos = sum(f["campos"] for f in filas)
    validados = [f for f in filas if f["estado"] == "VALIDADO"]
    inconsistentes = [f for f in filas if f["inconsistente"]]
    por_nivel = {}
    for nivel in ("limpia", "escaneada", "foto"):
        grupo = [f for f in filas if f.get("nivel") == nivel]
        if grupo:
            por_nivel[nivel] = {
                "docs": len(grupo),
                "campos": tasa(sum(f["campos_ok"] for f in grupo), sum(f["campos"] for f in grupo)),
                "exactos": tasa(sum(f["exacto"] for f in grupo), len(grupo)),
            }
    conteo_campos: dict[str, int] = {}
    for f in filas:
        for e in f["errores"]:
            clave = e["campo"].split(".")[-1] if e["campo"].startswith("items.") else e["campo"]
            conteo_campos[clave] = conteo_campos.get(clave, 0) + 1
    tiempos = [f["segundos"] for f in filas if f.get("segundos") is not None]
    return {
        "docs": len(filas),
        "precision_campos": tasa(sum(f["campos_ok"] for f in filas), campos),
        "docs_exactos": tasa(sum(f["exacto"] for f in filas), len(filas)),
        "automatizados": tasa(len(validados), len(filas)),
        "errores_silenciosos": sum(f["silencioso"] for f in filas),
        # De lo que el sistema dio por bueno sin revisión humana, qué porcentaje está realmente bien.
        "confiabilidad_validados": tasa(sum(not f["silencioso"] for f in validados), len(validados)),
        "falsas_alarmas": sum(f["falsa_alarma"] for f in filas),
        "inconsistentes_detectados": f"{sum(f['inconsistente_detectado'] for f in inconsistentes)}/{len(inconsistentes)}",
        "errores_api": sum(f["estado"] == "ERROR" for f in filas),
        "por_nivel": por_nivel,
        "campos_con_mas_errores": dict(sorted(conteo_campos.items(), key=lambda x: -x[1])[:8]),
        "segundos_p50": percentil(tiempos, 50),
        "segundos_p95": percentil(tiempos, 95),
    }

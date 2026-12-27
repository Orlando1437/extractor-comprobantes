import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import metricas as m  # noqa: E402

ESPERADO = {"tipo": "FACTURA", "serie": "F001", "numero": "00000123", "fecha_emision": "2026-05-10",
            "fecha_vencimiento": None, "emisor_ruc": "20100070970", "emisor_razon_social": "Química Sipán S.A.C.",
            "cliente_documento": "20131312955", "cliente_nombre": "Cliente S.A.", "moneda": "PEN",
            "items": [{"descripcion": "Papel bond A4", "cantidad": 2, "valor_unitario": 10.5, "importe": 21.0}],
            "op_gravada": 21.0, "igv": 3.78, "total": 24.78, "inconsistente": False}


def obtenido(**cambios):
    d = {k: v for k, v in ESPERADO.items() if k != "inconsistente"}
    d["items"] = [dict(i) for i in ESPERADO["items"]]
    d.update(cambios)
    return d


def test_igual_normaliza_textos_numeros_y_montos():
    assert m.igual("emisor_razon_social", "Química Sipán S.A.C.", "QUIMICA SIPAN SAC")
    assert m.igual("numero", "00000123", "123")
    assert m.igual("total", 24.78, 24.781)
    assert not m.igual("total", 24.78, 24.79)
    assert m.igual("fecha_vencimiento", None, "") and not m.igual("fecha_vencimiento", None, "2026-06-01")


def test_comparar_cuenta_campos_e_items():
    r = m.comparar(ESPERADO, obtenido())
    assert r["exacto"] and r["campos"] == 13 + 4 and r["campos_ok"] == 17
    r = m.comparar(ESPERADO, obtenido(items=[{"descripcion": "Papel bond A4", "cantidad": 2, "valor_unitario": 10.5, "importe": 12.0}]))
    assert not r["exacto"] and r["errores"][0]["campo"] == "items.1.importe" and r["campos_ok"] == 16


def test_fila_de_mas_o_de_menos():
    r = m.comparar(ESPERADO, obtenido(items=[]))
    assert {"items.cantidad_de_filas", "items.1.descripcion"} <= {e["campo"] for e in r["errores"]}


def test_error_silencioso_y_falsa_alarma():
    malo = obtenido(cliente_nombre="Cliente SA X")
    assert m.calificar(ESPERADO, malo, [])["silencioso"]
    assert not m.calificar(ESPERADO, malo, [{"codigo": "x"}])["silencioso"]
    assert m.calificar(ESPERADO, obtenido(), [{"codigo": "x"}])["falsa_alarma"]
    inconsistente = {**ESPERADO, "inconsistente": True}
    r = m.calificar(inconsistente, obtenido(), [{"codigo": "total-no-cuadra"}])
    assert r["inconsistente_detectado"] and not r["falsa_alarma"]


def test_resumir():
    filas = [dict(m.calificar(ESPERADO, obtenido(), []), nivel="limpia", segundos=5),
             dict(m.calificar(ESPERADO, obtenido(total=1.0), []), nivel="foto", segundos=9),
             dict(m.calificar(ESPERADO, None, None, "ollama-no-disponible"), nivel="foto", segundos=None)]
    r = m.resumir(filas)
    assert r["docs"] == 3 and r["errores_silenciosos"] == 1 and r["confiabilidad_validados"] == 0.5
    assert r["errores_api"] == 1 and r["por_nivel"]["limpia"]["exactos"] == 1.0
    assert r["campos_con_mas_errores"] == {"total": 1, "error": 1}

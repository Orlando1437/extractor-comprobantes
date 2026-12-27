from datetime import date

import pytest

from app.services.normalizacion import fecha, monto, normalizar, numero, serie
from app.services.validacion import ruc_valido, validar

HOY = date(2026, 12, 26)


def base(**cambios) -> dict:
    d = {"tipo": "FACTURA", "serie": "F001", "numero": "00000123", "fecha_emision": "2026-05-10",
         "fecha_vencimiento": None, "emisor_ruc": "20100070970", "emisor_razon_social": "Empresa S.A.C.",
         "cliente_documento": "20131312955", "cliente_nombre": "Cliente S.A.", "moneda": "PEN",
         "items": [{"descripcion": "A", "cantidad": 2, "valor_unitario": 10.5, "importe": 21.0},
                   {"descripcion": "B", "cantidad": 1, "valor_unitario": 79.0, "importe": 79.0}],
         "op_gravada": 100.0, "igv": 18.0, "total": 118.0}
    d.update(cambios)
    return d


def codigos(d) -> set[str]:
    return {o["codigo"] for o in validar(d, HOY)}


def test_comprobante_correcto_no_tiene_observaciones():
    assert validar(base(), HOY) == []


@pytest.mark.parametrize("ruc,valido", [("20100070970", True), ("20100070971", False), ("2010007097", False),
                                        ("30100070970", False), (None, False), ("10467793549", True)])
def test_ruc(ruc, valido):
    assert ruc_valido(ruc) is valido


@pytest.mark.parametrize("cambios,codigo", [
    ({"emisor_ruc": "20100070971"}, "ruc-invalido"),
    ({"cliente_documento": "12345678"}, "documento-cliente-invalido"),
    ({"serie": "B001"}, "serie-invalida"),
    ({"numero": "123456789"}, "numero-invalido"),
    ({"fecha_emision": "2027-01-01"}, "fecha-invalida"),
    ({"fecha_emision": "10/05/2026"}, "fecha-invalida"),
    ({"fecha_vencimiento": "2026-05-01"}, "vencimiento-anterior"),
    ({"igv": 19.0, "total": 119.0}, "igv-no-cuadra"),
    ({"total": 128.0}, "total-no-cuadra"),
    ({"op_gravada": 90.0, "igv": 16.2, "total": 106.2}, "suma-items"),
    ({"items": []}, "sin-items"),
    ({"emisor_razon_social": None}, "campo-faltante"),
])
def test_cada_regla(cambios, codigo):
    assert codigo in codigos(base(**cambios))


def test_importe_de_item():
    d = base()
    d["items"][0]["importe"] = 22.0
    assert "importe-item" in codigos(d)


def test_boleta_con_dni_o_sin_documento():
    assert validar(base(tipo="BOLETA", serie="B001", cliente_documento="45678912"), HOY) == []
    assert validar(base(tipo="BOLETA", serie="B001", cliente_documento=None), HOY) == []
    assert "documento-cliente-invalido" in codigos(base(tipo="BOLETA", serie="B001", cliente_documento="123"))


def test_redondeo_dentro_de_la_tolerancia():
    assert validar(base(igv=18.01, total=118.01), HOY) == []


@pytest.mark.parametrize("texto,esperado", [(1234.5, 1234.5), ("1,234.50", 1234.5), ("S/ 1 234.50", 1234.5),
                                            ("1.234,50", 1234.5), ("12,5", 12.5), ("2,500", 2500.0), (None, None), ("", None)])
def test_monto(texto, esperado):
    assert monto(texto) == esperado


@pytest.mark.parametrize("texto,esperado", [("10/05/2026", "2026-05-10"), ("10-05-2026", "2026-05-10"),
                                            ("2026-5-1", "2026-05-01"), ("31/02/2026", "31/02/2026"), (None, None)])
def test_fecha(texto, esperado):
    assert fecha(texto) == esperado


def test_serie_y_numero():
    assert serie("f001-00012") == "F001" and numero("F001-00012") == "00012" and numero("N° 123") == "123"


def test_normalizar_descarta_valores_fuera_de_lista():
    d = normalizar({"tipo": "recibo", "moneda": "soles", "emisor_ruc": "RUC: 20100070970", "items": [{"cantidad": "2"}, "x"]})
    assert d["tipo"] is None and d["moneda"] is None and d["emisor_ruc"] == "20100070970"
    assert d["items"] == [{"descripcion": None, "cantidad": 2.0, "valor_unitario": None, "importe": None}]


def test_vencimiento_futuro_es_valido():
    assert validar(base(fecha_emision="2026-12-10", fecha_vencimiento="2027-01-24"), HOY) == []
    assert "fecha-invalida" in codigos(base(fecha_vencimiento="2028-06-01"))

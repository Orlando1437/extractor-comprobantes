import copy

from tests.conftest import lectura


def test_carga_correcta_queda_validado(cargar, muestras, ollama):
    r = cargar(muestras["correcto"])
    assert r.status_code == 201, r.text
    d = r.json()["data"]
    esperado = muestras["correcto"][2]
    assert d["estado"] == "VALIDADO" and d["observaciones"] == []
    assert d["datos"]["fecha_emision"] == esperado["fecha_emision"]  # normalizada a AAAA-MM-DD
    assert d["serie"] == esperado["serie"] and float(d["total"]) == esperado["total"]
    assert ollama.llamadas and ollama.llamadas[0]["imagenes"][0]  # se mandó la imagen al modelo


def test_pdf_se_lee(cargar, muestras, client):
    r = cargar(muestras["pdf"])
    assert r.status_code == 201
    img = client.get(f"/api/comprobantes/{r.json()['data']['id']}/imagen")
    assert img.status_code == 200 and img.headers["content-type"] == "image/png"


def test_montos_mal_impresos_van_a_revisar(cargar, muestras):
    d = cargar(muestras["inconsistente"]).json()["data"]
    assert d["estado"] == "REVISAR"
    assert {o["codigo"] for o in d["observaciones"]} & {"igv-no-cuadra", "total-no-cuadra"}


def test_digito_mal_leido_va_a_revisar(cargar, muestras):
    leido = lectura(muestras["correcto"][2])
    leido["emisor_ruc"] = leido["emisor_ruc"][:-1] + str((int(leido["emisor_ruc"][-1]) + 1) % 10)
    d = cargar(muestras["correcto"], leido).json()["data"]
    assert d["estado"] == "REVISAR" and d["observaciones"][0]["codigo"] == "ruc-invalido"
    assert d["datos_modelo"]["emisor_ruc"] == leido["emisor_ruc"]


def test_duplicado(cargar, muestras):
    id_ = cargar(muestras["correcto"]).json()["data"]["id"]
    r = cargar(muestras["correcto"])
    assert r.status_code == 409
    assert r.json()["type"].endswith("#comprobante-duplicado")
    assert r.json()["data"] == {"id_comprobante": id_, "estado": "VALIDADO"}


def test_archivos_rechazados(client):
    r = client.post("/api/comprobantes", files={"archivo": ("factura.docx", b"hola")})
    assert r.status_code == 415 and r.json()["type"].endswith("#tipo-de-archivo-no-permitido")
    r = client.post("/api/comprobantes", files={"archivo": ("factura.png", b"no es una imagen")})
    assert r.status_code == 422 and r.json()["type"].endswith("#archivo-ilegible")
    r = client.post("/api/comprobantes", files={"archivo": ("factura.pdf", b"")})
    assert r.status_code == 422


def test_archivo_muy_grande(client, monkeypatch):
    from app.services import comprobante_service
    monkeypatch.setattr(comprobante_service, "ARCHIVOS_MAX_MB", 0.0001)
    r = client.post("/api/comprobantes", files={"archivo": ("a.png", b"x" * 500)})
    assert r.status_code == 413 and r.json()["type"].endswith("#archivo-muy-grande")


def test_ollama_caido_no_guarda_nada(cargar, muestras, ollama, client):
    ollama.caido = True
    r = cargar(muestras["correcto"])
    assert r.status_code == 503 and r.json()["type"].endswith("#ollama-no-disponible")
    assert client.get("/api/comprobantes").json()["data"]["total"] == 0


def test_listar_filtrar_y_buscar(cargar, muestras, client):
    cargar(muestras["correcto"])
    cargar(muestras["inconsistente"])
    assert client.get("/api/comprobantes").json()["data"]["total"] == 2
    revisar = client.get("/api/comprobantes", params={"estado": "REVISAR"}).json()["data"]
    assert revisar["total"] == 1 and revisar["items"][0]["total_observaciones"] >= 1
    serie = muestras["correcto"][2]["serie"]
    assert client.get("/api/comprobantes", params={"buscar": serie}).json()["data"]["total"] >= 1
    assert client.get("/api/comprobantes", params={"estado": "OTRO"}).status_code == 422


def test_corregir_guarda_cada_campo_y_revalida(cargar, muestras, client):
    leido = lectura(muestras["correcto"][2])
    bueno = leido["total"]
    leido["total"] = round(bueno + 10, 2)
    d = cargar(muestras["correcto"], leido).json()["data"]
    assert d["estado"] == "REVISAR"
    datos = copy.deepcopy(d["datos"])
    datos["total"] = bueno
    r = client.patch(f"/api/comprobantes/{d['id']}", json={"datos": datos})
    assert r.status_code == 200, r.text
    d2 = r.json()["data"]
    assert d2["estado"] == "VALIDADO" and float(d2["total"]) == bueno
    assert [(c["campo"], c["valor_anterior"], c["valor_nuevo"]) for c in d2["correcciones"]] == [("total", leido["total"], bueno)]
    assert d2["datos_modelo"]["total"] == leido["total"]  # lo que leyó el modelo no se pierde


def test_estados_aprobar_anular_reactivar(cargar, muestras, client):
    d = cargar(muestras["inconsistente"]).json()["data"]
    url = f"/api/comprobantes/{d['id']}"
    assert client.patch(f"{url}/estado", json={"estado": "APROBADO"}).json()["data"]["estado"] == "APROBADO"
    assert client.patch(f"{url}/estado", json={"estado": "ANULADO"}).json()["data"]["estado"] == "ANULADO"
    assert client.get("/api/comprobantes").json()["data"]["total"] == 0  # los anulados no salen por defecto
    r = client.patch(url, json={"datos": d["datos"]})
    assert r.status_code == 409 and r.json()["type"].endswith("#comprobante-anulado")
    assert client.patch(f"{url}/estado", json={"estado": "REVISAR"}).json()["data"]["estado"] == "REVISAR"
    assert client.patch(f"{url}/estado", json={"estado": "VALIDADO"}).status_code == 422  # solo lo pone el sistema


def test_resumen_y_exportar(cargar, muestras, client):
    cargar(muestras["correcto"])
    cargar(muestras["inconsistente"])
    r = client.get("/api/comprobantes/resumen").json()["data"]
    assert r["por_estado"]["VALIDADO"] == 1 and r["por_estado"]["REVISAR"] == 1
    moneda = muestras["correcto"][2]["moneda"]
    assert r["total_aceptado"][moneda] == muestras["correcto"][2]["total"]
    csv = client.get("/api/comprobantes/exportar")
    assert csv.status_code == 200 and csv.headers["content-type"].startswith("text/csv")
    lineas = csv.content.decode("utf-8-sig").strip().splitlines()
    assert lineas[0].startswith("id,estado,tipo") and len(lineas) == 3


def test_no_encontrado(client):
    r = client.get("/api/comprobantes/999")
    assert r.status_code == 404 and r.json()["type"].endswith("#comprobante-no-encontrado")


def test_health(client, ollama):
    assert client.get("/health").json()["status"] == "ok"
    ollama.caido = True
    assert client.get("/health").json()["status"] == "degradado"


def test_lectura_con_valores_demasiado_largos_no_rompe(cargar, muestras):
    leido = lectura(muestras["correcto"][2])
    leido.update(emisor_ruc="201000709701234", serie="F001-ABCDEFGHIJK", numero="1234567890123",
                 cliente_documento="1234567890123456")
    r = cargar(muestras["correcto"], leido)
    assert r.status_code == 201, r.text
    d = r.json()["data"]
    assert d["estado"] == "REVISAR" and d["datos"]["emisor_ruc"] == "201000709701234"
    assert {"ruc-invalido", "numero-invalido"} <= {o["codigo"] for o in d["observaciones"]}


def test_segunda_lectura_por_la_api(cargar, muestras, verificador):
    verificador.activo = True
    otra = lectura(muestras["pdf"][2])
    otra["cliente_nombre"] = "OTRO CLIENTE"
    verificador.respuesta = otra
    r = cargar(muestras["pdf"])
    assert r.status_code == 201, r.text
    d = r.json()["data"]
    assert d["estado"] == "REVISAR" and [o["codigo"] for o in d["observaciones"]] == ["lecturas-distintas"]
    assert d["modelo"] == "modelo-simulado + verificador-simulado"

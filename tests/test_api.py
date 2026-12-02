"""Pruebas del contrato REST con el cliente de prueba de FastAPI (no hace falta levantar el servidor)."""
import time

from fastapi.testclient import TestClient

from main import app

cliente = TestClient(app)


def test_health():
    r = cliente.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_info():
    r = cliente.get("/api/v1/info")
    assert r.status_code == 200
    datos = r.json()
    assert datos["id"] == "gamma"
    assert [p["key"] for p in datos["parameters"]] == ["alpha", "lambda"]
    assert datos["support"] == {"min": 0, "max": None}


def test_docs():
    assert cliente.get("/docs").status_code == 200


def test_demo():
    r = cliente.get("/demo")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]


def test_evaluate_ejemplo_del_documento():
    r = cliente.post("/api/v1/evaluate", json={
        "parameters": {"alpha": 2, "lambda": 1}, "x": 2,
        "range": {"from": 0, "to": 8, "points": 200}})
    assert r.status_code == 200
    d = r.json()
    assert d["distribution"] == "gamma"
    assert d["type"] == "continuous"
    assert d["point"] == {"x": 2, "pdf": 0.2707, "cdf": 0.594}
    assert d["stats"] == {"mean": 2, "variance": 2, "stdDev": 1.4142}
    assert len(d["series"]) == 200
    assert d["series"][0] == {"x": 0, "pdf": 0, "cdf": 0}
    assert d["series"][1] == {"x": 0.0402, "pdf": 0.0386, "cdf": 0.0008}


def test_evaluate_sin_x_ni_range():
    d = cliente.post("/api/v1/evaluate", json={"parameters": {"alpha": 3, "lambda": 2}}).json()
    assert d["point"] is None
    assert len(d["series"]) == 200
    assert d["series"][-1]["cdf"] == 0.999      # rango por defecto: 0 → percentil 99.9


def test_x_negativo_no_es_error():
    d = cliente.post("/api/v1/evaluate",
                     json={"parameters": {"alpha": 3, "lambda": 2}, "x": -1}).json()
    assert d["point"] == {"x": -1, "pdf": 0, "cdf": 0}


def test_error_alpha_decimal():
    r = cliente.post("/api/v1/evaluate", json={"parameters": {"alpha": 2.5, "lambda": 1}})
    assert r.status_code == 400
    assert r.json() == {"error": {
        "code": "INVALID_PARAMETER",
        "message": "alpha debe ser un entero mayor o igual a 1",
        "field": "parameters.alpha"}}


def test_error_puntos_excedidos():
    r = cliente.post("/api/v1/evaluate", json={
        "parameters": {"alpha": 2, "lambda": 1},
        "range": {"from": 0, "to": 5, "points": 1001}})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "OUT_OF_RANGE"
    assert r.json()["error"]["field"] == "range.points"


def test_error_json_invalido():
    r = cliente.post("/api/v1/evaluate", content="esto no es json",
                     headers={"Content-Type": "application/json"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "INVALID_PARAMETER"


def test_error_sin_cuerpo():
    r = cliente.post("/api/v1/evaluate")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "MISSING_PARAMETER"


def test_peor_caso_menor_a_500ms():
    inicio = time.perf_counter()
    r = cliente.post("/api/v1/evaluate", json={
        "parameters": {"alpha": 1000, "lambda": 1}, "x": 1000,
        "range": {"from": 0, "to": 3000, "points": 1000}})
    ms = (time.perf_counter() - inicio) * 1000
    assert r.status_code == 200
    assert ms < 500, f"tardó {ms:.0f} ms"

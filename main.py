"""gamma-service: API REST del Equipo 4 (Gamma con α entero) según el contrato v1."""
import logging
import os
import sys
import time
from pathlib import Path

import uvicorn
from fastapi import Body, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

import gamma_math as gm

PORT = int(os.getenv("PORT", "8080"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

logging.basicConfig(level=LOG_LEVEL, format="%(message)s", stream=sys.stdout)
log = logging.getLogger("gamma-service")

app = FastAPI(
    title="gamma-service",
    version="1.0.0",
    description="Distribución Gamma con α entero (Erlang). Equipo 4.",
    docs_url="/docs",
)

INFO = {
    "id": "gamma",
    "name": "Distribución Gamma",
    "type": "continuous",
    "version": "1.0.0",
    "team": "Equipo 4",
    "parameters": [
        {"key": "alpha", "label": "α (forma)", "type": "integer",
         "min": 1, "max": gm.ALPHA_MAX, "default": 2},
        {"key": "lambda", "label": "λ (tasa)", "type": "number",
         "min": 0, "exclusiveMin": True, "default": 1},
    ],
    "support": {"min": 0, "max": None},
    "formulas": {
        "pdf": "f(x) = λ^α x^(α-1) e^(-λx) / (α-1)!",
        "cdf": "F(x) = 1 - Σ_{k=0}^{α-1} e^(-λx) (λx)^k / k!",
        "mean": "α / λ",
        "variance": "α / λ²",
    },
}

EJEMPLO = {"parameters": {"alpha": 2, "lambda": 1}, "x": 2,
           "range": {"from": 0, "to": 8, "points": 200}}


# ---------------------------------------------------------------- errores
def respuesta_error(status: int, code: str, message: str, field: str | None = None):
    error = {"code": code, "message": message}
    if field:
        error["field"] = field
    return JSONResponse(status_code=status, content={"error": error})


@app.exception_handler(gm.ErrorParametro)
async def manejar_error_parametro(_: Request, exc: gm.ErrorParametro):
    return respuesta_error(400, exc.code, exc.message, exc.field)


@app.exception_handler(RequestValidationError)
async def manejar_json_invalido(_: Request, exc: RequestValidationError):
    tipo = exc.errors()[0].get("type", "") if exc.errors() else ""
    if tipo == "missing":
        return respuesta_error(400, "MISSING_PARAMETER", "Falta el cuerpo JSON de la petición")
    return respuesta_error(400, "INVALID_PARAMETER",
                           "El cuerpo de la petición debe ser un objeto JSON válido")


# ---------------------------------------------------------------- logs
@app.middleware("http")
async def registrar_peticion(request: Request, call_next):
    """Una línea por petición en stdout: método, ruta, código y tiempo."""
    inicio = time.perf_counter()
    try:
        respuesta = await call_next(request)
    except Exception:  # cualquier fallo no previsto -> 500 con el formato común
        log.exception("Error interno")
        respuesta = respuesta_error(500, "INTERNAL_ERROR",
                                    "Ocurrió un error interno en el servicio")
    ms = (time.perf_counter() - inicio) * 1000
    log.info("%s %s %d %.1fms", request.method, request.url.path,
             respuesta.status_code, ms)
    return respuesta


# ---------------------------------------------------------------- endpoints
@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/v1/info")
def info():
    return INFO


@app.post("/api/v1/evaluate")
def evaluate(cuerpo: dict = Body(..., examples=[EJEMPLO])):
    # def normal (no async): FastAPI lo corre en un hilo y no bloquea el servidor.
    return gm.evaluar(cuerpo)


# Página de prueba. Está fuera de /api/v1, así que no forma parte del contrato.
DEMO = Path(__file__).with_name("demo.html")


CHART_JS = Path(__file__).with_name("static") / "chart.umd.js"


@app.get("/demo", include_in_schema=False)
def demo():
    return FileResponse(DEMO)


@app.get("/demo/chart.umd.js", include_in_schema=False)
def demo_chart():
    # Chart.js va incluido en el servicio para que la demo funcione sin internet.
    return FileResponse(CHART_JS, media_type="text/javascript")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=PORT,
                log_level=LOG_LEVEL.lower(), access_log=False)

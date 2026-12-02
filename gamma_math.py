"""Distribución Gamma con α entero (distribución de Erlang).

Python puro (solo el módulo math), sin FastAPI: así se puede probar sin servidor.
λ es SIEMPRE la tasa (no la escala), como pide el contrato.
"""
import math

ALPHA_MAX = 1000          # tope para responder en < 500 ms con 1000 puntos
PUNTOS_DEFAULT = 200
PUNTOS_MAX = 1000
PERCENTIL_RANGO = 0.999   # rango por defecto: de 0 al percentil 99.9
DECIMALES = 4


# --------------------------------------------------------------------------
# Paso 1. Validación
# --------------------------------------------------------------------------
class ErrorParametro(Exception):
    """Error con el formato del contrato: code, message (en español) y field."""

    def __init__(self, code: str, message: str, field: str | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.field = field


def _es_numero(valor) -> bool:
    # En Python bool es subclase de int: sin esta exclusión, true pasaría como 1.
    return (isinstance(valor, (int, float))
            and not isinstance(valor, bool)
            and math.isfinite(valor))


def _es_entero(valor) -> bool:
    # Aceptamos 2 y 2.0 (en JSON/JavaScript son el mismo número); 2.5 no.
    return _es_numero(valor) and valor == int(valor)


def validar_parametros(parametros) -> tuple[int, float]:
    """Devuelve (alpha, lam) validados o lanza ErrorParametro."""
    if not isinstance(parametros, dict):
        raise ErrorParametro("MISSING_PARAMETER",
                             "Falta el objeto parameters con alpha y lambda",
                             "parameters")
    if parametros.get("alpha") is None:
        raise ErrorParametro("MISSING_PARAMETER", "Falta el parámetro alpha",
                             "parameters.alpha")
    if parametros.get("lambda") is None:
        raise ErrorParametro("MISSING_PARAMETER", "Falta el parámetro lambda",
                             "parameters.lambda")

    alpha = parametros["alpha"]
    if not _es_entero(alpha) or alpha < 1:
        raise ErrorParametro("INVALID_PARAMETER",
                             "alpha debe ser un entero mayor o igual a 1",
                             "parameters.alpha")
    if alpha > ALPHA_MAX:
        raise ErrorParametro("OUT_OF_RANGE",
                             f"alpha no puede ser mayor que {ALPHA_MAX}",
                             "parameters.alpha")

    lam = parametros["lambda"]  # 'lambda' es palabra reservada: usamos 'lam'
    if not _es_numero(lam) or lam <= 0:
        raise ErrorParametro("INVALID_PARAMETER",
                             "lambda debe ser un número mayor que 0",
                             "parameters.lambda")
    return int(alpha), float(lam)


def validar_x(x) -> float:
    if not _es_numero(x):
        raise ErrorParametro("INVALID_PARAMETER", "x debe ser un número", "x")
    return float(x)  # x < 0 NO es error: la PDF y la CDF valen 0 ahí


def validar_rango(rango) -> tuple[float, float, int]:
    if not isinstance(rango, dict):
        raise ErrorParametro("INVALID_PARAMETER",
                             "range debe ser un objeto con from, to y points",
                             "range")
    for clave in ("from", "to"):
        if rango.get(clave) is None:
            raise ErrorParametro("MISSING_PARAMETER",
                                 f"Falta range.{clave}", f"range.{clave}")
        if not _es_numero(rango[clave]):
            raise ErrorParametro("INVALID_PARAMETER",
                                 f"range.{clave} debe ser un número",
                                 f"range.{clave}")
    desde, hasta = float(rango["from"]), float(rango["to"])
    if desde >= hasta:
        raise ErrorParametro("INVALID_PARAMETER",
                             "range.from debe ser menor que range.to",
                             "range.to")

    puntos = rango.get("points", PUNTOS_DEFAULT)
    if not _es_entero(puntos) or puntos < 1:
        raise ErrorParametro("INVALID_PARAMETER",
                             "range.points debe ser un entero mayor o igual a 1",
                             "range.points")
    if puntos > PUNTOS_MAX:
        raise ErrorParametro("OUT_OF_RANGE",
                             f"range.points no puede ser mayor que {PUNTOS_MAX}",
                             "range.points")
    return desde, hasta, int(puntos)


# --------------------------------------------------------------------------
# Paso 2. Media, varianza y desviación estándar
# --------------------------------------------------------------------------
def estadisticas(alpha: int, lam: float) -> dict:
    media = alpha / lam
    varianza = media / lam          # = α/λ², sin elevar λ al cuadrado (evita overflow)
    desviacion = math.sqrt(alpha) / lam
    return {"mean": media, "variance": varianza, "stdDev": desviacion}


# --------------------------------------------------------------------------
# Paso 3. Densidad  f(x) = λ^α x^(α−1) e^(−λx) / (α−1)!
# --------------------------------------------------------------------------
def pdf(x: float, alpha: int, lam: float) -> float:
    if x < 0:
        return 0.0
    if x == 0:
        return lam if alpha == 1 else 0.0  # con α=1 es la exponencial: f(0)=λ
    # Se calcula el logaritmo para no desbordar: λ^α y (α−1)! crecen muchísimo.
    # math.lgamma(α) = ln((α−1)!)
    log_f = (alpha * math.log(lam) + (alpha - 1) * math.log(x)
             - lam * x - math.lgamma(alpha))
    return math.exp(log_f)


# --------------------------------------------------------------------------
# Paso 4. Acumulada por la relación con Poisson (sin integrar)
#   P(X > x) = Σ_{k=0}^{α−1} e^(−λx) (λx)^k / k!     F(x) = 1 − P(X > x)
# --------------------------------------------------------------------------
def supervivencia(x: float, alpha: int, lam: float) -> float:
    """P(X > x)."""
    if x <= 0:
        return 1.0
    lx = lam * x
    if not math.isfinite(lx):
        return 0.0
    log_lx = math.log(lx)

    # Cada término sale del anterior: término_k = término_{k−1} · (λx)/k.
    # Se lleva en logaritmos porque e^(−λx) se vuelve 0 si λx > ~745
    # aunque la suma completa no sea despreciable (α grande).
    log_termino = -lx                      # término 0 = e^(−λx)
    suma = math.exp(log_termino)
    for k in range(1, alpha):
        log_termino += log_lx - math.log(k)
        termino = math.exp(log_termino)
        suma += termino
        # Pasado k > λx los términos solo bajan: si ya no aportan, cortamos.
        if k > lx and termino < 1e-17 * suma:
            break
    return min(suma, 1.0)


def cdf(x: float, alpha: int, lam: float) -> float:
    if x <= 0:
        return 0.0
    return max(0.0, 1.0 - supervivencia(x, alpha, lam))


# --------------------------------------------------------------------------
# Paso 5. Percentil (inversa de F) por bisección
# --------------------------------------------------------------------------
def percentil(p: float, alpha: int, lam: float, iteraciones: int = 200) -> float:
    """x tal que F(x) = p, con 0 < p < 1."""
    if not 0 < p < 1:
        raise ValueError("p debe estar entre 0 y 1")
    bajo, alto = 0.0, alpha / lam            # empezamos en la media
    while cdf(alto, alpha, lam) < p:          # duplicamos hasta encerrar a p
        bajo, alto = alto, alto * 2
    for _ in range(iteraciones):
        medio = (bajo + alto) / 2
        if cdf(medio, alpha, lam) < p:
            bajo = medio
        else:
            alto = medio
        if alto - bajo <= 1e-12 * alto:
            break
    return (bajo + alto) / 2


# --------------------------------------------------------------------------
# Serie para graficar y armado de la respuesta de /evaluate
# --------------------------------------------------------------------------
def serie(alpha: int, lam: float, desde: float, hasta: float, puntos: int) -> list:
    if puntos == 1:
        xs = [desde]
    else:
        paso = (hasta - desde) / (puntos - 1)
        xs = [desde + i * paso for i in range(puntos)]
    return [{"x": _r(x), "pdf": _r(pdf(x, alpha, lam)), "cdf": _r(cdf(x, alpha, lam))}
            for x in xs]


def _r(valor: float) -> float:
    valor = round(valor, DECIMALES)
    return 0.0 if valor == 0 else valor   # evita -0.0


def evaluar(cuerpo) -> dict:
    """Recibe el JSON de POST /api/v1/evaluate y devuelve la respuesta del contrato."""
    if not isinstance(cuerpo, dict):
        raise ErrorParametro("INVALID_PARAMETER",
                             "El cuerpo de la petición debe ser un objeto JSON")
    alpha, lam = validar_parametros(cuerpo.get("parameters"))

    punto = None
    if cuerpo.get("x") is not None:
        x = validar_x(cuerpo["x"])
        punto = {"x": _r(x), "pdf": _r(pdf(x, alpha, lam)), "cdf": _r(cdf(x, alpha, lam))}

    if cuerpo.get("range") is not None:
        desde, hasta, puntos = validar_rango(cuerpo["range"])
    else:
        desde, hasta, puntos = 0.0, percentil(PERCENTIL_RANGO, alpha, lam), PUNTOS_DEFAULT

    stats = {clave: _r(valor) for clave, valor in estadisticas(alpha, lam).items()}
    return {
        "distribution": "gamma",
        "type": "continuous",
        "parameters": {"alpha": alpha, "lambda": lam},
        "point": punto,
        "stats": stats,
        "series": serie(alpha, lam, desde, hasta, puntos),
    }

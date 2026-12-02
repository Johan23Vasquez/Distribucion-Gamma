# gamma-service (Equipo 4)

Microservicio de la distribución **Gamma con α entero** (Erlang) para la Calculadora de Distribuciones.
Cumple el contrato v1: `/health`, `/api/v1/info`, `/api/v1/evaluate` y `/docs`.

## Archivos

| Archivo | Qué contiene |
|---|---|
| `gamma_math.py` | Toda la matemática en Python puro: validación, media/varianza, PDF, CDF por Poisson, percentil por bisección, serie para graficar |
| `main.py` | La API con FastAPI: endpoints, formato de errores y logs |
| `tests/` | Pruebas de valores (contra SciPy, tolerancia 0.0001) y de contrato |
| `openapi.yaml` | Contrato documentado del servicio |
| `demo.html` | Página de prueba en `/demo`: formulario armado desde `/info`, resultados y gráficas de PDF y CDF |
| `Dockerfile` | Imagen que escucha en el puerto 8080 |

## Correrlo

**Local**
```bash
pip install -r requirements-dev.txt
python main.py                      # http://localhost:8080/demo  y  /docs
python -m pytest                    # todas las pruebas
```

**Docker**
```bash
docker build -t gamma-service .
docker run -p 8080:8080 gamma-service
```

Variables de entorno: `PORT` (por defecto 8080) y `LOG_LEVEL` (por defecto INFO).

**Entrada para el docker-compose del comité**
```yaml
  gamma-service:
    build: ./services/gamma-service
    environment:
      - PORT=8080
      - LOG_LEVEL=INFO
```

## Ejemplo

```bash
curl -X POST localhost:8080/api/v1/evaluate -H "Content-Type: application/json" \
  -d '{"parameters":{"alpha":2,"lambda":1},"x":2}'
```

## Cómo se calcula

- **PDF**: f(x) = λ^α x^(α−1) e^(−λx) / (α−1)!, calculada con logaritmos (`math.lgamma`) para no desbordar con factoriales.
- **CDF**: relación con Poisson, sin integrar: P(X > x) = Σ_{k=0}^{α−1} e^(−λx)(λx)^k / k! y F(x) = 1 − P(X > x).
  Cada término sale del anterior (término_k = término_{k−1} · λx / k), llevado en logaritmos porque e^(−λx) se vuelve 0 cuando λx > 745.
- **Percentil**: bisección sobre F. Se usa para el rango por defecto (0 al percentil 99.9).
- Fuera del soporte (x < 0) la PDF y la CDF valen 0; no es un error.

## Decisiones que conviene confirmar con el comité

1. **α = 2.0 se acepta como 2.** En JSON/JavaScript 2.0 y 2 son el mismo número; 2.5 sí da `INVALID_PARAMETER`.
2. **α máximo = 1000** (`OUT_OF_RANGE` arriba de eso), para garantizar < 500 ms. Se publica como `"max"` en `/info`.
3. **`point` es `null`** cuando no se envía `x` (el contrato no lo define).
4. **`points` es opcional** dentro de `range` (por defecto 200).

"""Pruebas de valores: referencia SciPy (scipy.stats.gamma con scale=1/λ) y casos a mano.
Tolerancia del contrato: 0.0001.
"""
import pytest

import gamma_math as gm

TOL = 1e-4

# (alpha, lambda, x, pdf, cdf, P(X>x))  — valores de SciPy 1.x
REFERENCIA = [
    (3, 2, 4, 0.0214696082, 0.9862460323, 0.0137539677),
    (3, 2, 6, 0.0008847666, 0.9994777419, 0.0005222581),
    (4, 3, 2, 0.2677052351, 0.8487961172, 0.1512038828),
    (4, 3, 1, 0.6721254230, 0.3527681112, 0.6472318888),
    (1, 0.5, 3, 0.1115650801, 0.7768698399, 0.2231301601),
    (2, 1, 2, 0.2706705665, 0.5939941503, 0.4060058497),
    (5, 0.7, 6.3, 0.1340918835, 0.4507326740, 0.5492673260),
    (10, 2, 4.5, 0.2635112800, 0.4125917557, 0.5874082443),
    (25, 4, 5, 0.2229382455, 0.1567726218, 0.8432273782),
    (1000, 1, 1000, 0.0126146113, 0.5042052442, 0.4957947558),  # α grande: e^(−1000) = 0 en float
]


@pytest.mark.parametrize("alpha,lam,x,f,F,S", REFERENCIA)
def test_contra_scipy(alpha, lam, x, f, F, S):
    assert gm.pdf(x, alpha, lam) == pytest.approx(f, abs=TOL)
    assert gm.cdf(x, alpha, lam) == pytest.approx(F, abs=TOL)
    assert gm.supervivencia(x, alpha, lam) == pytest.approx(S, abs=TOL)


def test_casos_a_mano():
    assert gm.cdf(4, 3, 2) == pytest.approx(0.98625, abs=TOL)
    assert gm.supervivencia(6, 3, 2) == pytest.approx(0.000522, rel=1e-3)
    assert gm.supervivencia(2, 4, 3) == pytest.approx(0.1512, abs=TOL)
    assert gm.cdf(1, 4, 3) == pytest.approx(0.3528, abs=TOL)
    s = gm.estadisticas(3, 2)
    assert s["mean"] == pytest.approx(1.5)
    assert s["stdDev"] == pytest.approx(0.866, abs=TOL)


def test_alpha_1_es_exponencial():
    import math
    for x in (0.1, 1, 3, 10):
        assert gm.supervivencia(x, 1, 0.5) == pytest.approx(math.exp(-0.5 * x), abs=1e-12)


def test_fuera_del_soporte():
    assert gm.pdf(-1, 3, 2) == 0
    assert gm.cdf(-1, 3, 2) == 0
    assert gm.cdf(0, 3, 2) == 0
    assert gm.pdf(0, 1, 2) == 2      # exponencial: f(0) = λ
    assert gm.pdf(0, 3, 2) == 0


@pytest.mark.parametrize("p", [0.01, 0.5, 0.9, 0.999])
def test_percentil_es_inversa(p):
    x = gm.percentil(p, 3, 2)
    assert gm.cdf(x, 3, 2) == pytest.approx(p, abs=1e-9)


def test_percentil_contra_scipy():
    assert gm.percentil(0.999, 2, 1) == pytest.approx(9.233413476451585, abs=TOL)
    assert gm.percentil(0.5, 3, 2) == pytest.approx(1.3370301568617795, abs=TOL)


@pytest.mark.parametrize("params,code,field", [
    ({"lambda": 1}, "MISSING_PARAMETER", "parameters.alpha"),
    ({"alpha": 2}, "MISSING_PARAMETER", "parameters.lambda"),
    ({"alpha": 2.5, "lambda": 1}, "INVALID_PARAMETER", "parameters.alpha"),
    ({"alpha": 0, "lambda": 1}, "INVALID_PARAMETER", "parameters.alpha"),
    ({"alpha": -3, "lambda": 1}, "INVALID_PARAMETER", "parameters.alpha"),
    ({"alpha": True, "lambda": 1}, "INVALID_PARAMETER", "parameters.alpha"),
    ({"alpha": "2", "lambda": 1}, "INVALID_PARAMETER", "parameters.alpha"),
    ({"alpha": 5000, "lambda": 1}, "OUT_OF_RANGE", "parameters.alpha"),
    ({"alpha": 2, "lambda": 0}, "INVALID_PARAMETER", "parameters.lambda"),
    ({"alpha": 2, "lambda": -1}, "INVALID_PARAMETER", "parameters.lambda"),
    ({"alpha": 2, "lambda": "x"}, "INVALID_PARAMETER", "parameters.lambda"),
])
def test_parametros_invalidos(params, code, field):
    with pytest.raises(gm.ErrorParametro) as e:
        gm.validar_parametros(params)
    assert e.value.code == code
    assert e.value.field == field


def test_alpha_2_punto_0_se_acepta():
    assert gm.validar_parametros({"alpha": 2.0, "lambda": 1}) == (2, 1.0)

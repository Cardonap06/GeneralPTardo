from itertools import permutations
from math import inf

import pytest

from algoritmos.dijkstra import ruta_terrestre
from dominio.ge import GrafoElevado


def _grafo():
    ge = GrafoElevado()
    for id_posicion, x, y, tipo in (
        ("B", 1, 1, "base"),
        ("A", 2, 1, "transito"),
        ("C", 3, 1, "candidato"),
        ("D", 4, 1, "transito"),
    ):
        ge.agregar_posicion(id_posicion, x, y, tipo, radio_vigilancia=1 if tipo == "candidato" else None)
    ge.agregar_camino("e1", "B", "A", tiempo_pie=5, tiempo_moto=2)
    ge.agregar_camino("e2", "A", "C", tiempo_pie=5, tiempo_moto=2)
    ge.agregar_camino("e3", "B", "C", tiempo_pie=20, tiempo_moto=None)
    ge.agregar_puente("e4", "C", "D", tiempo_pie=3, tiempo_moto=1, resistencia_maxima=2, resistencia_actual=2)
    ge.agregar_camino("e5", "B", "D", tiempo_pie=None, tiempo_moto=30)
    return ge


def _fuerza_bruta(ge, origen, destino, medio):
    """Cheapest simple path by trying every ordering of intermediate vertices."""
    atributo = "tiempo_pie" if medio == "pie" else "tiempo_moto"
    if origen == destino:
        return 0
    otros = [v for v in ge.posiciones if v not in (origen, destino)]
    mejor = inf
    for n in range(len(otros) + 1):
        for medio_camino in permutations(otros, n):
            secuencia = [origen, *medio_camino, destino]
            total = 0
            for a, b in zip(secuencia, secuencia[1:]):
                costos = [
                    getattr(c, atributo)
                    for c in ge.caminos.values()
                    if {c.origen, c.destino} == {a, b} and getattr(c, atributo) is not None
                ]
                if not costos:
                    total = inf
                    break
                total += min(costos)
            mejor = min(mejor, total)
    return mejor


@pytest.mark.parametrize("medio", ["pie", "moto"])
def test_coincide_con_fuerza_bruta(medio):
    ge = _grafo()
    for origen in ge.posiciones:
        for destino in ge.posiciones:
            ruta = ruta_terrestre(ge, origen, destino, medio)
            esperado = _fuerza_bruta(ge, origen, destino, medio)
            if esperado == inf:
                assert ruta is None
            else:
                assert ruta.costo_total == esperado


def test_respeta_medio_prohibido():
    ge = _grafo()
    ruta = ruta_terrestre(ge, "B", "C", "moto")
    assert ruta.aristas == ["e1", "e2"]
    assert ruta.costo_total == 4
    assert ruta_terrestre(ge, "B", "C", "pie").costo_total == 10


def test_medio_invalido():
    with pytest.raises(ValueError):
        ruta_terrestre(_grafo(), "B", "C", "caballo")

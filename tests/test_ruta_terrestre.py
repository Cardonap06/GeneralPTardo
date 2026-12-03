import random

import pytest

from algoritmos.dijkstra import ruta_terrestre
from dominio.ge import GrafoElevado


def _grafo_aleatorio(rng, n):
    ge = GrafoElevado()
    for i in range(n):
        ge.agregar_posicion(i, i + 1, 1, "base" if i == 0 else "candidato", radio_vigilancia=1)
    for k in range(rng.randint(n, 2 * n)):
        a, b = rng.sample(range(n), 2)
        pie = rng.choice((None, rng.randint(1, 9)))
        moto = rng.choice((None, rng.randint(1, 9)))
        if pie is None and moto is None:
            moto = 1
        ge.agregar_camino(f"c{k}", a, b, pie, moto)
    return ge


def _fuerza_bruta(ge, origen, destino, medio):
    """Cheapest cost over all simple paths, or None."""
    atributo = "tiempo_pie" if medio == "pie" else "tiempo_moto"
    mejor = [None]

    def visitar(actual, visitados, costo):
        if actual == destino:
            if mejor[0] is None or costo < mejor[0]:
                mejor[0] = costo
            return
        for id_arista in ge.adyacencia[actual]:
            arista = ge.caminos[id_arista]
            peso = getattr(arista, atributo)
            if peso is None or not arista.habilitado:
                continue
            vecino = arista.destino if actual == arista.origen else arista.origen
            if vecino not in visitados:
                visitar(vecino, visitados | {vecino}, costo + peso)

    visitar(origen, {origen}, 0)
    return mejor[0]


@pytest.mark.parametrize("medio", ["pie", "moto"])
def test_coincide_con_enumeracion_por_fuerza_bruta(medio):
    rng = random.Random(7)
    for _ in range(60):
        n = rng.randint(2, 7)
        ge = _grafo_aleatorio(rng, n)
        origen, destino = rng.sample(range(n), 2)
        ruta = ruta_terrestre(ge, origen, destino, medio)
        esperado = _fuerza_bruta(ge, origen, destino, medio)
        assert (None if ruta is None else ruta.costo_total) == esperado


def test_la_ruta_solo_usa_aristas_permitidas_para_el_medio():
    rng = random.Random(3)
    for _ in range(40):
        ge = _grafo_aleatorio(rng, 6)
        ruta = ruta_terrestre(ge, 0, 5, "moto")
        if ruta is not None:
            assert all(ge.caminos[a].tiempo_moto is not None for a in ruta.aristas)


def test_un_medio_invalido_se_rechaza():
    with pytest.raises(ValueError):
        ruta_terrestre(GrafoElevado(), 1, 2, "bici")

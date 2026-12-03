import pytest

from dominio.ge import Puente
from tests.conftest import grafo_basico


def test_rechaza_resistencias_no_positivas_o_mayores_que_la_maxima_al_crear():
    ge = grafo_basico()
    for maxima, actual in ((0, 0), (5, 0), (5, 6), (5, -1), (2.5, 1), (True, 1)):
        with pytest.raises(ValueError):
            ge.agregar_puente(f"x{maxima}{actual}", "B", "H", 1, 1,
                              resistencia_maxima=maxima, resistencia_actual=actual)


def test_resistencia_cero_destruye_y_conserva_los_datos():
    ge = grafo_basico()
    ge.establecer_resistencia("p1", 0)
    puente = ge.caminos["p1"]
    assert isinstance(puente, Puente) and not puente.habilitado
    assert (puente.origen, puente.destino, puente.tiempo_moto, puente.resistencia_maxima) == ("T1", "T2", 3, 2)


def test_resistencia_positiva_habilita():
    ge = grafo_basico()
    ge.establecer_resistencia("p1", 0)
    ge.establecer_resistencia("p1", 2)
    assert ge.caminos["p1"].habilitado and ge.caminos["p1"].resistencia_actual == 2


@pytest.mark.parametrize("valor", [-1, 3, 1.0, True, None])
def test_valor_invalido_no_cambia_el_puente(valor):
    ge = grafo_basico()
    antes = ge.caminos["p1"]
    with pytest.raises(ValueError):
        ge.establecer_resistencia("p1", valor)
    assert ge.caminos["p1"] == antes


def test_un_camino_normal_no_es_puente():
    ge = grafo_basico()
    with pytest.raises(ValueError):
        ge.establecer_resistencia("c1", 0)
    with pytest.raises(ValueError):
        ge.establecer_resistencia("nope", 0)

import pytest

from tests.conftest import grafo_basico
from transporte.puentes import GestorPuentes
from transporte.puertos import RelojSimple
from transporte.servicio import Transporte
from transporte.soldado import TORRE


def _servicio(n=4):
    t = Transporte(grafo_basico(), RelojSimple(), ["T1", "T2"])
    GestorPuentes(t)
    for i in range(1, n + 1):
        t.agregar_soldado(i, "infanteria")
    return t


def _resistencia(t):
    return t.ge.caminos["p1"].resistencia_actual


def test_dos_motos_con_cuatro_ocupantes_gastan_dos():
    t = _servicio()
    t.ordenar_traslado("B", "T1", "moto", [1, 2])
    t.reloj.avanzar_hasta(2)
    t.ordenar_traslado("T1", "T2", "moto", [1, 2])
    t.reloj.avanzar_hasta(100)
    assert _resistencia(t) == 1  # one motorcycle, two riders: -1
    t.ordenar_traslado("B", "T1", "moto", [3])
    t.reloj.avanzar_hasta(102)
    t.ordenar_traslado("T1", "T2", "moto", [3])
    t.reloj.avanzar_hasta(200)
    assert _resistencia(t) == 0


def test_un_viaje_a_pie_no_desgasta():
    t = _servicio()
    t.ordenar_traslado("B", "T2", "pie", [1])
    t.reloj.avanzar_hasta(100)
    assert _resistencia(t) == 2 and t.soldados[1].estado == TORRE


def test_el_desgaste_ocurre_al_terminar_el_cruce_no_al_empezar():
    t = _servicio()
    t.ordenar_traslado("B", "T1", "moto", [1])
    t.reloj.avanzar_hasta(2)
    t.ordenar_traslado("T1", "T2", "moto", [1])
    t.reloj.avanzar_hasta(4.9)  # crossing takes 3 s, ends at t=5
    assert _resistencia(t) == 2
    t.reloj.avanzar_hasta(5)
    assert _resistencia(t) == 1


def test_el_colapso_bloquea_nuevos_cruces_pero_termina_los_iniciados():
    t = _servicio(3)
    for ids in ([1], [2]):
        t.ordenar_traslado("B", "T1", "moto", ids)
    t.reloj.avanzar_hasta(2)
    # Both cross at the same time; the second finishes on an already destroyed bridge.
    t.ordenar_traslado("T1", "T2", "moto", [1])
    t.ordenar_traslado("T1", "T2", "moto", [2])
    t.reloj.avanzar_hasta(5)
    assert _resistencia(t) == 0 and not t.ge.caminos["p1"].habilitado
    assert {t.soldados[1].posicion, t.soldados[2].posicion} == {"T2"}
    assert [e.tipo for e in t.eventos].count("colapso") == 1
    t.ordenar_traslado("B", "T1", "moto", [3])
    t.reloj.avanzar_hasta(7)
    with pytest.raises(ValueError, match="No hay ruta"):
        t.ordenar_traslado("T1", "T2", "moto", [3])

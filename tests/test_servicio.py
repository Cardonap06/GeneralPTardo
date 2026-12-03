import pytest

from tests.conftest import grafo_basico
from transporte.puertos import RelojSimple
from transporte.servicio import Transporte
from transporte.soldado import BASE, TORRE, TRANSITO


def _servicio(n=3):
    t = Transporte(grafo_basico(), RelojSimple(), ["T1", "T2"])
    for i in range(1, n + 1):
        t.agregar_soldado(i, "infanteria")
    return t


def test_a_pie_llega_en_la_suma_de_los_tramos():
    t = _servicio()
    t.ordenar_traslado("B", "T2", "pie", [1])
    t.reloj.avanzar_hasta(9.99)
    assert t.soldados[1].estado == TRANSITO
    t.reloj.avanzar_hasta(10)  # 4 + 6 seconds on foot
    assert (t.soldados[1].estado, t.soldados[1].posicion) == (TORRE, "T2")


def test_en_transito_no_ataca_y_al_llegar_si():
    t = _servicio()
    t.ordenar_traslado("B", "T1", "pie", [1])
    assert not t.soldados[1].puede_atacar
    t.reloj.avanzar_hasta(4)
    assert t.soldados[1].puede_atacar


def test_moto_con_dos_soldados_llegan_juntos():
    t = _servicio()
    t.ordenar_traslado("B", "T1", "moto", [1, 2])
    t.reloj.avanzar_hasta(2)
    assert {s.posicion for i, s in t.soldados.items() if i in (1, 2)} == {"T1"}
    assert t.torres["T1"].ocupantes == frozenset({1, 2})


def test_la_reserva_cuenta_desde_la_orden_y_se_confirma_al_llegar():
    t = _servicio()
    t.ordenar_traslado("B", "T1", "moto", [1, 2])
    assert t.torres["T1"].reservas == frozenset({1, 2}) and t.torres["T1"].capacidad_libre == 1
    t.reloj.avanzar_hasta(2)
    assert t.torres["T1"].reservas == frozenset()
    assert t.torres["T1"].capacidad_libre == 1


def test_ordenes_simultaneas_nunca_superan_tres_cupos():
    t = _servicio(4)
    t.ordenar_traslado("B", "T1", "moto", [1, 2])
    with pytest.raises(ValueError, match="cupo"):
        t.ordenar_traslado("B", "T1", "moto", [3, 4])
    assert t.soldados[3].estado == BASE
    t.ordenar_traslado("B", "T1", "pie", [3])
    with pytest.raises(ValueError):
        t.ordenar_traslado("B", "T1", "pie", [4])
    t.reloj.avanzar_hasta(100)
    assert t.torres["T1"].capacidad_usada == 3


def test_salir_de_una_torre_libera_su_cupo_al_partir():
    t = _servicio()
    t.ordenar_traslado("B", "T1", "pie", [1])
    t.reloj.avanzar_hasta(4)
    t.ordenar_traslado("T1", "B", "pie", [1])
    assert t.torres["T1"].capacidad_libre == 3
    t.reloj.avanzar_hasta(8)
    assert (t.soldados[1].estado, t.soldados[1].posicion) == (BASE, "B")


def test_una_orden_rechazada_no_deja_eventos_ni_estado():
    t = _servicio()
    with pytest.raises(ValueError):
        t.ordenar_traslado("B", "T2", "pie", [1, 2])
    assert t.eventos == [] and t.reloj.pendientes == 0
    assert all(s.estado == BASE for s in t.soldados.values())


def test_el_registro_describe_la_orden_y_la_llegada():
    t = _servicio()
    t.ordenar_traslado("B", "T1", "pie", [1])
    t.reloj.avanzar_hasta(4)
    assert [e.tipo for e in t.eventos] == ["traslado", "llegada"]
    assert t.eventos[1].instante == 4


def test_el_traslado_expone_cuando_termina_su_tramo_actual():
    t = _servicio()
    traslado = t.ordenar_traslado("B", "T2", "pie", [1])
    assert traslado.llegada_tramo == 4
    t.reloj.avanzar_hasta(4)
    assert traslado.llegada_tramo == 10

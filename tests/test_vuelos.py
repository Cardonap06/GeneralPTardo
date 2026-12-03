import copy
from math import isclose

import pytest

from tests.conftest import grafo_basico
from transporte.helicoptero import Helicoptero
from transporte.puertos import PresupuestoSimple, RelojSimple
from transporte.servicio import Transporte
from transporte.soldado import BASE, TORRE
from transporte.vuelos import ServicioVuelos


def _escenario(soldados=4, presupuesto=1000, usos=2, velocidad=5):
    t = Transporte(grafo_basico(), RelojSimple(), ["T1", "T2"])
    for i in range(1, soldados + 1):
        t.agregar_soldado(i, "infanteria")
    p = PresupuestoSimple(presupuesto)
    v = ServicioVuelos(t, Helicoptero(velocidad, 200, usos), p)
    return t, p, v


def _estado(t, p, v):
    return (
        {i: (s.estado, s.posicion) for i, s in t.soldados.items()},
        {i: (x.ocupantes, x.reservas) for i, x in t.torres.items()},
        (p.disponible, p.reservado),
        (v.helicoptero.usos_restantes, v.helicoptero.en_vuelo),
        t.reloj.pendientes, len(t.eventos),
    )


@pytest.mark.parametrize(
    "args",
    [
        ("X", "T1", [1]),  # unknown pickup
        ("B", "X", [1]),  # unknown destination
        ("B", "B", [1]),  # same position
        ("B", "T1", []),  # nobody
        ("B", "T1", [1, 1]),  # repeated
        ("B", "T1", [1, 2, 3, 4, 5]),  # over capacity
        ("B", "T1", [99]),  # unknown soldier
        ("T1", "T2", [1]),  # soldier is not at the pickup
    ],
)
def test_cualquier_verificacion_fallida_deja_todo_igual(args):
    t, p, v = _escenario(soldados=5)
    antes = _estado(t, p, v)
    with pytest.raises(ValueError):
        v.autorizar_vuelo(*args)
    assert _estado(t, p, v) == antes


def test_sin_presupuesto_no_cambia_nada():
    t, p, v = _escenario(presupuesto=199)
    antes = _estado(t, p, v)
    with pytest.raises(ValueError, match="Presupuesto insuficiente"):
        v.autorizar_vuelo("B", "T1", [1])
    assert _estado(t, p, v) == antes


def test_sin_usos_o_en_vuelo_se_rechaza():
    t, p, v = _escenario(usos=1)
    v.autorizar_vuelo("B", "T1", [1])
    antes = _estado(t, p, v)
    with pytest.raises(ValueError, match="en vuelo"):
        v.autorizar_vuelo("B", "T2", [2])
    assert _estado(t, p, v) == antes
    t.reloj.avanzar_hasta(100)
    with pytest.raises(ValueError, match="usos"):
        v.autorizar_vuelo("B", "T2", [2])


def test_la_duracion_es_distancia_euclidiana_sobre_velocidad():
    t, p, v = _escenario(velocidad=5)
    # B=(1,1), H=(8,5): distance sqrt(65)
    assert isclose(v.duracion("B", "H"), 65 ** 0.5 / 5)
    assert v.duracion("B", "T1") == 0.2  # (1,1)->(2,1): 1 / 5


def test_vuelo_a_torre_llega_en_el_instante_exacto_y_confirma_el_gasto():
    t, p, v = _escenario(velocidad=5)
    v.autorizar_vuelo("B", "T2", [1, 2])  # distance 3 -> 0.6 s
    assert (p.disponible, p.reservado) == (800, 200)
    t.reloj.avanzar_hasta(0.59)
    assert t.soldados[1].estado == "transito"
    t.reloj.avanzar_hasta(0.6)
    assert [t.soldados[i].posicion for i in (1, 2)] == ["T2", "T2"]
    assert (p.disponible, p.reservado) == (800, 0)
    assert v.helicoptero.disponible and v.helicoptero.usos_restantes == 1


def test_a_helipuerto_y_a_la_base_son_destinos_validos():
    t, p, v = _escenario()
    v.autorizar_vuelo("B", "H", [1])
    t.reloj.avanzar_hasta(100)
    assert (t.soldados[1].estado, t.soldados[1].posicion) == ("detenido", "H")
    v.autorizar_vuelo("H", "B", [1])
    t.reloj.avanzar_hasta(200)
    assert (t.soldados[1].estado, t.soldados[1].posicion) == (BASE, "B")


def test_desembarco_limitado_por_la_capacidad_libre_y_el_resto_se_redistribuye():
    t, p, v = _escenario(soldados=5)
    for i in (1, 2):  # two seats already taken in T2
        t.torres["T2"].reservar(i)
        t.torres["T2"].ocupar(i)
        t.soldados[i].iniciar_transito()
        t.soldados[i].llegar_a_torre("T2")
    v.autorizar_vuelo("B", "T2", [3, 4, 5])
    t.reloj.avanzar_hasta(100)
    assert t.torres["T2"].capacidad_usada == 3
    assert t.soldados[3].posicion == "T2"
    assert [t.soldados[i].posicion for i in (4, 5)] == ["T1", "T1"]  # nearest tower with room
    assert v.helicoptero.usos_restantes == 1  # the whole operation used one


def test_vuelos_simultaneos_no_superan_tres_por_torre():
    t, p, v = _escenario(soldados=6)
    w = ServicioVuelos(t, Helicoptero(5, 200, 2), p)
    v.autorizar_vuelo("B", "T2", [1, 2, 3, 4])
    w.autorizar_vuelo("B", "T2", [5, 6])
    assert t.torres["T2"].capacidad_usada == 3  # seats held from authorization
    t.reloj.avanzar_hasta(100)
    assert t.torres["T2"].capacidad_usada == 3 and t.torres["T1"].capacidad_usada == 3
    assert sum(1 for s in t.soldados.values() if s.estado == TORRE) == 6


def _grafo_con_tres_torres():
    from dominio.ge import GrafoElevado

    ge = GrafoElevado()
    ge.agregar_posicion("B", 1, 1, "base")
    ge.agregar_posicion("A", 10, 1, "candidato", radio_vigilancia=1)
    ge.agregar_posicion("Z", 12, 1, "candidato", radio_vigilancia=1)  # farther from A
    ge.agregar_posicion("M", 10, 4, "candidato", radio_vigilancia=1)  # 3 from A
    ge.agregar_posicion("N", 10, 4, "candidato", radio_vigilancia=1)  # tie with M
    ge.agregar_camino("c", "B", "A", 1, 1)
    return ge


def _con_tres_torres(soldados):
    t = Transporte(_grafo_con_tres_torres(), RelojSimple(), ["A", "Z", "M", "N"])
    for i in range(1, soldados + 1):
        t.agregar_soldado(i, "infanteria")
    p = PresupuestoSimple(1000)
    return t, p, ServicioVuelos(t, Helicoptero(1, 100, 1), p)


def test_excedentes_a_la_torre_mas_cercana_y_empates_por_id():
    t, p, v = _con_tres_torres(4)
    for i in (5, 6, 7):  # A is full
        t.torres["A"].reservar(i)
    v.autorizar_vuelo("B", "A", [1, 2, 3, 4])
    # A has no seat, so all four are surplus: M and N tie (distance 3), Z is 2 away -> Z first.
    t.reloj.avanzar_hasta(1000)
    ubicados = {i: t.soldados[i].posicion for i in (1, 2, 3, 4)}
    assert ubicados == {1: "Z", 2: "Z", 3: "Z", 4: "M"}
    assert [e.tipo for e in t.eventos].count("excedente") == 2


def test_empate_de_distancia_se_resuelve_por_identificador():
    t, p, v = _con_tres_torres(2)
    t.torres["Z"].reservar(7)
    t.torres["Z"].reservar(8)
    t.torres["Z"].reservar(9)
    for i in (5, 6, 7):
        t.torres["A"].reservar(i)
    v.autorizar_vuelo("B", "A", [1, 2])
    t.reloj.avanzar_hasta(1000)
    assert [t.soldados[i].posicion for i in (1, 2)] == ["M", "M"]  # M < N


def test_si_no_caben_todos_regresan_a_la_base_con_un_solo_uso():
    t, p, v = _con_tres_torres(2)
    for torre in ("A", "Z", "M", "N"):
        for i in (10, 11, 12):
            t.torres[torre].reservar(f"{torre}{i}")
    v.autorizar_vuelo("B", "A", [1, 2])
    t.reloj.avanzar_hasta(1000)
    assert [t.soldados[i].estado for i in (1, 2)] == [BASE, BASE]
    assert v.helicoptero.usos_restantes == 0
    assert "retorno" in [e.tipo for e in t.eventos]
    assert (p.disponible, p.reservado) == (900, 0)


def test_la_distribucion_es_determinista():
    corridas = []
    for _ in range(2):
        t, p, v = _con_tres_torres(4)
        for i in (5, 6, 7):
            t.torres["A"].reservar(i)
        v.autorizar_vuelo("B", "A", [1, 2, 3, 4])
        t.reloj.avanzar_hasta(1000)
        corridas.append([tuple(e) for e in t.eventos])
    assert corridas[0] == corridas[1]


def test_el_vuelo_expone_su_instante_de_llegada():
    t, p, v = _escenario(velocidad=5)
    vuelo = v.autorizar_vuelo("B", "T2", [1])
    assert isclose(vuelo.llegada, 0.6)

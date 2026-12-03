import copy

import pytest

from tests.conftest import grafo_basico, soldados, torres
from transporte.validacion import validar_traslado


def _instantanea(ge, sold, tor):
    return (
        copy.deepcopy(dict(ge.caminos)),
        {i: (s.estado, s.posicion) for i, s in sold.items()},
        {i: (t.ocupantes, t.reservas) for i, t in tor.items()},
    )


def _caso():
    return grafo_basico(), soldados(3), torres("T1", "T2")


def test_solicitud_valida_devuelve_la_ruta():
    ge, sold, tor = _caso()
    ruta = validar_traslado(ge, sold, tor, "B", "T2", "pie", [1])
    assert ruta.vertices == ["B", "T1", "T2"] and ruta.costo_total == 10


@pytest.mark.parametrize(
    "args",
    [
        ("B", "T2", "bici", [1]),  # unknown medium
        ("X", "T2", "pie", [1]),  # origin missing
        ("B", "X", "pie", [1]),  # destination missing
        ("B", "B", "pie", [1]),  # same origin and destination
        ("B", "T2", "pie", []),  # nobody selected
        ("B", "T2", "pie", [1, 2]),  # two on foot
        ("B", "T2", "moto", [1, 2, 3]),  # three on a motorcycle
        ("B", "T2", "moto", [1, 1]),  # repeated soldier
        ("B", "T2", "pie", [99]),  # unknown soldier
        ("T1", "T2", "pie", [1]),  # soldier is not at the origin
        ("B", "H", "pie", [1]),  # destination is neither tower nor base
    ],
)
def test_cada_fallo_deja_el_estado_identico(args):
    ge, sold, tor = _caso()
    antes = _instantanea(ge, sold, tor)
    with pytest.raises(ValueError):
        validar_traslado(ge, sold, tor, *args[:3], args[3])
    assert _instantanea(ge, sold, tor) == antes


def test_soldado_en_transito_no_esta_disponible():
    ge, sold, tor = _caso()
    sold[1].iniciar_transito()
    with pytest.raises(ValueError, match="no está disponible"):
        validar_traslado(ge, sold, tor, "B", "T1", "pie", [1])


def test_torre_sin_cupos_rechaza_y_no_cambia_nada():
    ge, sold, tor = _caso()
    for i in (7, 8, 9):
        tor["T1"].reservar(i)
    antes = _instantanea(ge, sold, tor)
    with pytest.raises(ValueError, match="cupo"):
        validar_traslado(ge, sold, tor, "B", "T1", "moto", [1, 2])
    assert _instantanea(ge, sold, tor) == antes


def test_moto_sin_ruta_por_medio_prohibido():
    ge, sold, tor = _caso()
    ge.agregar_posicion("T3", 9, 9, "candidato", radio_vigilancia=1)
    ge.agregar_camino("c4", "T2", "T3", 5, None)  # foot only
    tor["T3"] = type(tor["T1"])("T3")
    with pytest.raises(ValueError, match="No hay ruta"):
        validar_traslado(ge, sold, tor, "B", "T3", "moto", [1])
    assert validar_traslado(ge, sold, tor, "B", "T3", "pie", [1]).costo_total == 15

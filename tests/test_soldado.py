import pytest

from transporte.soldado import BASE, DETENIDO, TORRE, TRANSITO, Soldado


def _soldado():
    return Soldado(1, "infanteria", "B")


def test_nace_en_la_base():
    s = _soldado()
    assert (s.estado, s.posicion) == (BASE, "B")
    assert s.puede_atacar


def test_en_transito_no_tiene_posicion_ni_ataca():
    s = _soldado()
    s.iniciar_transito()
    assert (s.estado, s.posicion) == (TRANSITO, None)
    assert not s.puede_atacar


def test_ciclo_base_torre_base():
    s = _soldado()
    s.iniciar_transito()
    s.llegar_a_torre("T1")
    assert (s.estado, s.posicion) == (TORRE, "T1")
    s.iniciar_transito()
    s.llegar_a_base("B")
    assert (s.estado, s.posicion) == (BASE, "B")


def test_detenido_reanuda_por_transito():
    s = _soldado()
    s.iniciar_transito()
    s.detener("X")
    assert (s.estado, s.posicion) == (DETENIDO, "X")
    s.iniciar_transito()
    s.llegar_a_torre("T1")
    assert s.estado == TORRE


@pytest.mark.parametrize(
    "accion",
    [
        lambda s: s.llegar_a_torre("T1"),  # base -> torre
        lambda s: s.detener("X"),  # base -> detenido
        lambda s: s.llegar_a_base("B"),  # base -> base
    ],
)
def test_transiciones_invalidas_desde_base_no_cambian_estado(accion):
    s = _soldado()
    with pytest.raises(ValueError):
        accion(s)
    assert (s.estado, s.posicion) == (BASE, "B")


def test_no_puede_iniciar_transito_dos_veces():
    s = _soldado()
    s.iniciar_transito()
    with pytest.raises(ValueError):
        s.iniciar_transito()
    assert s.estado == TRANSITO


def test_posicion_invalida_no_cambia_estado():
    s = _soldado()
    s.iniciar_transito()
    for malo in (None, "", "  ", 1.5, True):
        with pytest.raises(ValueError):
            s.llegar_a_torre(malo)
        assert (s.estado, s.posicion) == (TRANSITO, None)


def test_desde_torre_solo_se_sale_en_transito():
    s = _soldado()
    s.iniciar_transito()
    s.llegar_a_torre("T1")
    for accion in (lambda: s.detener("X"), lambda: s.llegar_a_base("B")):
        with pytest.raises(ValueError):
            accion()
    assert (s.estado, s.posicion) == (TORRE, "T1")


def test_constructor_valida_datos():
    with pytest.raises(ValueError):
        Soldado(1, "ninja", "B")
    with pytest.raises(ValueError):
        Soldado("", "infanteria", "B")
    with pytest.raises(ValueError):
        Soldado(1, "infanteria", None)


def test_obra_ocupa_al_soldado_de_la_base_y_no_ataca():
    from transporte.soldado import OBRA

    s = _soldado()
    s.iniciar_obra()
    assert (s.estado, s.posicion) == (OBRA, "B") and not s.puede_atacar
    with pytest.raises(ValueError):
        s.iniciar_transito()
    with pytest.raises(ValueError):
        s.iniciar_obra()
    s.terminar_obra()
    assert (s.estado, s.posicion) == (BASE, "B") and s.puede_atacar


def test_solo_se_trabaja_en_obra_desde_la_base():
    s = _soldado()
    s.iniciar_transito()
    s.llegar_a_torre("T1")
    with pytest.raises(ValueError):
        s.iniciar_obra()
    with pytest.raises(ValueError):
        s.terminar_obra()
    assert s.estado == TORRE

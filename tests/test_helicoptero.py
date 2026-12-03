import pytest

from transporte.helicoptero import Helicoptero


def test_modela_capacidad_velocidad_costo_y_usos():
    h = Helicoptero(8, 200, 2)
    assert (h.capacidad, h.velocidad, h.costo, h.usos_restantes) == (4, 8, 200, 2)
    assert h.disponible


def test_con_cero_usos_rechaza_una_nueva_operacion():
    h = Helicoptero(8, 200, 0)
    assert not h.disponible
    with pytest.raises(ValueError, match="usos"):
        h.iniciar_operacion("B")
    assert h.usos_restantes == 0 and not h.en_vuelo


def test_una_operacion_consume_un_uso_y_ocupa_el_helicoptero():
    h = Helicoptero(8, 200, 2)
    h.iniciar_operacion("B")
    assert (h.usos_restantes, h.en_vuelo, h.disponible) == (1, True, False)
    with pytest.raises(ValueError, match="en vuelo"):
        h.iniciar_operacion("B")
    assert h.usos_restantes == 1
    h.terminar_operacion()
    assert h.disponible
    with pytest.raises(ValueError):
        h.terminar_operacion()


@pytest.mark.parametrize("args", [(0, 1, 1), (-1, 1, 1), (True, 1, 1), (1, -1, 1), (1, 1, -1), (1, 1, 1.5)])
def test_parametros_invalidos(args):
    with pytest.raises(ValueError):
        Helicoptero(*args)

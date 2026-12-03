import pytest

from transporte.torre import CAPACIDAD_MAXIMA, Torre


def _estado(torre):
    return (torre.ocupantes, torre.reservas, torre.capacidad_usada)


def test_torre_vacia_tiene_los_tres_cupos_libres():
    torre = Torre("T1")
    assert CAPACIDAD_MAXIMA == 3
    assert torre.capacidad_libre == 3
    assert torre.reservas == frozenset()


def test_reserva_descuenta_un_cupo():
    torre = Torre("T1")
    torre.reservar(1)
    assert torre.reservas == frozenset({1})
    assert torre.capacidad_libre == 2


def test_cuarta_solicitud_con_tres_reservas_se_rechaza():
    torre = Torre("T1")
    for id_soldado in (1, 2, 3):
        torre.reservar(id_soldado)
    antes = _estado(torre)
    with pytest.raises(ValueError):
        torre.reservar(4)
    assert _estado(torre) == antes


def test_cuarta_solicitud_con_tres_ocupantes_se_rechaza():
    torre = Torre("T1", ocupantes=(1, 2, 3))
    antes = _estado(torre)
    with pytest.raises(ValueError):
        torre.reservar(4)
    assert _estado(torre) == antes
    assert torre.capacidad_libre == 0


def test_ocupantes_y_reservas_comparten_el_limite():
    torre = Torre("T1", ocupantes=(1, 2))
    torre.reservar(3)
    with pytest.raises(ValueError):
        torre.reservar(4)
    assert torre.capacidad_usada == 3


def test_cancelar_reserva_libera_el_cupo():
    torre = Torre("T1")
    torre.reservar(1)
    torre.cancelar_reserva(1)
    assert torre.reservas == frozenset()
    assert torre.capacidad_libre == 3


def test_no_se_reserva_dos_veces_al_mismo_soldado():
    torre = Torre("T1")
    torre.reservar(1)
    antes = _estado(torre)
    with pytest.raises(ValueError):
        torre.reservar(1)
    assert _estado(torre) == antes


def test_no_se_reserva_a_un_soldado_que_ya_ocupa_la_torre():
    torre = Torre("T1", ocupantes=(1,))
    antes = _estado(torre)
    with pytest.raises(ValueError):
        torre.reservar(1)
    assert _estado(torre) == antes


def test_cancelar_reserva_inexistente_no_cambia_nada():
    torre = Torre("T1", ocupantes=(1,))
    torre.reservar(2)
    antes = _estado(torre)
    with pytest.raises(ValueError):
        torre.cancelar_reserva(99)
    with pytest.raises(ValueError):
        torre.cancelar_reserva(1)  # occupant, not a reservation
    assert _estado(torre) == antes


@pytest.mark.parametrize("malo", [None, "", "  ", 1.5, True])
def test_id_de_soldado_invalido_no_cambia_nada(malo):
    torre = Torre("T1")
    antes = _estado(torre)
    with pytest.raises(ValueError):
        torre.reservar(malo)
    assert _estado(torre) == antes


def test_constructor_rechaza_datos_invalidos():
    with pytest.raises(ValueError):
        Torre("")
    with pytest.raises(ValueError):
        Torre("T1", ocupantes=(1, 1))
    with pytest.raises(ValueError):
        Torre("T1", ocupantes=(1, 2, 3, 4))


def test_ocupar_convierte_la_reserva_sin_cambiar_la_capacidad_usada():
    torre = Torre("T1")
    torre.reservar(1)
    torre.ocupar(1)
    assert torre.ocupantes == frozenset({1}) and torre.reservas == frozenset()
    assert torre.capacidad_usada == 1


def test_ocupar_sin_reserva_no_cambia_nada():
    torre = Torre("T1", ocupantes=(1,))
    antes = _estado(torre)
    for malo in (1, 99):
        with pytest.raises(ValueError):
            torre.ocupar(malo)
    assert _estado(torre) == antes


def test_salir_libera_el_cupo_y_rechaza_a_quien_no_ocupa():
    torre = Torre("T1", ocupantes=(1, 2, 3))
    torre.salir(2)
    assert torre.capacidad_libre == 1
    antes = _estado(torre)
    with pytest.raises(ValueError):
        torre.salir(2)
    assert _estado(torre) == antes

import pytest

from combate.especialidades import (
    ARTILLERO,
    ESPECIALIDADES,
    FRANCOTIRADOR,
    INFANTERIA,
    alcance_efectivo_desde_base,
    calcular_alcance_efectivo,
    distancia_euclidiana,
    esta_en_alcance,
    obtener_especificacion,
    orden_id,
)


def test_parametros_especialidades_del_enunciado():
    assert set(ESPECIALIDADES) == {"infanteria", "francotirador", "artillero"}

    assert (INFANTERIA.costo, INFANTERIA.dano, INFANTERIA.alcance_base, INFANTERIA.frecuencia) == (100, 10, 5, 1.0)
    assert INFANTERIA.periodo == pytest.approx(1.0)
    assert INFANTERIA.tasa_dano == pytest.approx(10.0)
    assert not INFANTERIA.ataque_area

    assert (FRANCOTIRADOR.costo, FRANCOTIRADOR.dano, FRANCOTIRADOR.alcance_base, FRANCOTIRADOR.frecuencia) == (300, 50, 20, 0.5)
    assert FRANCOTIRADOR.periodo == pytest.approx(2.0)
    assert FRANCOTIRADOR.tasa_dano == pytest.approx(25.0)
    assert not FRANCOTIRADOR.ataque_area

    assert (ARTILLERO.costo, ARTILLERO.dano, ARTILLERO.alcance_base, ARTILLERO.frecuencia) == (500, 100, 15, 0.2)
    assert ARTILLERO.periodo == pytest.approx(5.0)
    assert ARTILLERO.tasa_dano == pytest.approx(20.0)
    assert ARTILLERO.ataque_area


def test_obtener_especificacion_valida_entrada():
    assert obtener_especificacion("infanteria") is INFANTERIA
    assert obtener_especificacion(FRANCOTIRADOR) is FRANCOTIRADOR
    for malo in ("", "medico", None, 123):
        with pytest.raises(ValueError):
            obtener_especificacion(malo)


@pytest.mark.parametrize(
    ("especialidad", "altura", "beta", "esperado"),
    [
        ("infanteria", 0, 0.1, 5.0),
        ("infanteria", 3, 0.1, 6.5),
        ("francotirador", 3, 0.1, 26.0),
        ("artillero", 3, 0.1, 19.5),
        ("artillero", 10, 0.0, 15.0),
        ("francotirador", 2.5, 0.2, 30.0),
    ],
)
def test_alcance_efectivo_segun_altura(especialidad, altura, beta, esperado):
    assert calcular_alcance_efectivo(especialidad, altura, beta) == pytest.approx(esperado)


def test_alcance_efectivo_rechaza_parametros_invalidos():
    with pytest.raises(ValueError):
        calcular_alcance_efectivo("infanteria", -1, 0.1)
    with pytest.raises(ValueError):
        calcular_alcance_efectivo("infanteria", 2, -0.1)
    with pytest.raises(ValueError):
        calcular_alcance_efectivo("infanteria", float("inf"), 0.1)
    with pytest.raises(ValueError):
        calcular_alcance_efectivo("infanteria", True, 0.1)
    with pytest.raises(ValueError):
        alcance_efectivo_desde_base(0, 2, 0.1)


def test_distancia_y_frontera_de_alcance():
    assert distancia_euclidiana((1, 2), (4, 6)) == pytest.approx(5.0)
    assert esta_en_alcance((1, 2), (4, 6), 5.0)
    assert not esta_en_alcance((1, 2), (4, 6), 4.999)
    # Exact boundary with floating-point tower height formula
    alcance = calcular_alcance_efectivo("infanteria", 3, 0.1)  # 6.5
    assert esta_en_alcance((2.1, 1.3), (2.1 + alcance, 1.3), alcance)


def test_orden_id_determinista():
    ids = ["R10", "R2", 10, 2, "C1", 1]
    assert sorted(ids, key=orden_id) == [1, 2, 10, "C1", "R10", "R2"]

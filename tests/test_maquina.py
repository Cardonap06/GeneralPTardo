import pytest

from combate.maquina import ESPECIFICACIONES_MAQUINA, Maquina, crear_maquinas_convoy


def test_especificaciones_maquinas_del_enunciado():
    assert ESPECIFICACIONES_MAQUINA["tanque"].resistencia_maxima == 200
    assert ESPECIFICACIONES_MAQUINA["tanque"].recompensa == 150
    assert ESPECIFICACIONES_MAQUINA["camion"].resistencia_maxima == 100
    assert ESPECIFICACIONES_MAQUINA["camion"].recompensa == 100
    assert ESPECIFICACIONES_MAQUINA["robot"].resistencia_maxima == 50
    assert ESPECIFICACIONES_MAQUINA["robot"].recompensa == 50


def test_dano_eliminacion_y_recompensa_unica():
    robot = Maquina("R01", "robot")
    assert robot.viva and not robot.eliminada and not robot.recompensa_entregada

    r1 = robot.recibir_dano(20)
    assert (r1.resistencia_anterior, r1.resistencia_restante) == (50, 30)
    assert not r1.eliminada and r1.recompensa == 0
    assert robot.viva and not robot.recompensa_entregada

    r2 = robot.recibir_dano(100)  # overkill clamps to 0
    assert (r2.resistencia_anterior, r2.resistencia_restante) == (30, 0)
    assert r2.eliminada and r2.recompensa == 50
    assert robot.eliminada and not robot.viva and robot.recompensa_entregada

    with pytest.raises(ValueError, match="eliminada"):
        robot.recibir_dano(10)
    assert robot.resistencia_actual == 0


def test_constructor_y_dano_validan_sin_mutar():
    with pytest.raises(ValueError):
        Maquina("", "robot")
    with pytest.raises(ValueError):
        Maquina(True, "robot")
    with pytest.raises(ValueError):
        Maquina("X1", "dron")
    with pytest.raises(ValueError):
        Maquina("T1", "tanque", resistencia_actual=0)
    with pytest.raises(ValueError):
        Maquina("T1", "tanque", resistencia_actual=201)

    tanque = Maquina("T01", "tanque")
    for dano_malo in (0, -5, float("inf"), float("nan"), True, "10"):
        with pytest.raises(ValueError):
            tanque.recibir_dano(dano_malo)
    assert tanque.resistencia_actual == 200
    assert tanque.viva


def test_crear_maquinas_convoy_desde_configuracion():
    maquinas = crear_maquinas_convoy({"tanques": 1, "camiones": 2, "robots": 3})
    assert list(maquinas) == ["T01", "C01", "C02", "R01", "R02", "R03"]
    assert maquinas["T01"].tipo == "tanque" and maquinas["T01"].resistencia_maxima == 200
    assert maquinas["C02"].tipo == "camion" and maquinas["C02"].resistencia_maxima == 100
    assert maquinas["R03"].tipo == "robot" and maquinas["R03"].resistencia_maxima == 50

    assert crear_maquinas_convoy({"tanques": 0, "camiones": 0, "robots": 0}) == {}

    with pytest.raises(ValueError):
        crear_maquinas_convoy({"tanques": -1, "camiones": 0, "robots": 0})
    with pytest.raises(ValueError):
        crear_maquinas_convoy({"tanques": 1, "camiones": 0})

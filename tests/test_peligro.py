import pytest

from combate import MotorCombate
from convoy import evaluar_corredor, evaluar_corredores
from dominio.ge import GrafoElevado
from dominio.gm import GrafoLaberinto
from transporte.soldado import Soldado


def _escena_corredor():
    ge = GrafoElevado()
    ge.agregar_posicion("B", 1, 1, "base")
    ge.agregar_posicion("T1", 10, 0.1, "candidato", radio_vigilancia=5)
    ge.agregar_posicion("T2", 5, 0.1, "candidato", radio_vigilancia=5)

    gm = GrafoLaberinto()
    gm.agregar_vertice("E", 0, 0.1)
    gm.agregar_vertice("S", 10, 0.1)
    gm.agregar_corredor("ES", "E", "S", longitud=10, velocidad=2)  # t(e) = 5 s
    gm.definir_entrada_salida("E", "S")
    return ge, gm


def _soldado_en_torre(id_soldado, especialidad, torre):
    s = Soldado(id_soldado, especialidad, "B")
    s.iniciar_transito()
    s.llegar_a_torre(torre)
    return s


def test_peligro_sin_defensas_es_cero_y_peso_igual_al_tiempo():
    ge, gm = _escena_corredor()
    motor = MotorCombate(ge, ["T1"], {"T1": 0}, beta=0.1)
    ev = evaluar_corredor(gm, "ES", alfa=0.5, motor_combate=motor, soldados={})
    assert ev.tiempo == pytest.approx(5.0)
    assert (ev.tasa_inicio, ev.tasa_medio, ev.tasa_final) == (0.0, 0.0, 0.0)
    assert ev.peligro_promedio == pytest.approx(0.0)
    assert ev.dano_potencial == pytest.approx(0.0)
    assert ev.peso == pytest.approx(5.0)


def test_peligro_evalua_inicio_medio_y_final_exactamente():
    ge, gm = _escena_corredor()
    # T1 at (10, 0.1), height 0 -> infantry R_ef = 5.0, d*f = 10*1 = 10
    # Start E=(0,0.1): dist 10 (out)
    # Mid=(5,0.1): dist 5 (in!) -> 10
    # End S=(10,0.1): dist 0 (in!) -> 10
    # D_prom = (0 + 10 + 10) / 3 = 20/3
    # P(e) = (20/3) * 5 = 100/3
    # w(e) with alfa=0.3 -> 5 + 0.3 * (100/3) = 15.0
    motor = MotorCombate(ge, ["T1"], {"T1": 0}, beta=0.0)
    soldados = {1: _soldado_en_torre(1, "infanteria", "T1")}

    ev = evaluar_corredor(gm, "ES", alfa=0.3, motor_combate=motor, soldados=soldados)
    assert ev.tasa_inicio == pytest.approx(0.0)
    assert ev.tasa_medio == pytest.approx(10.0)
    assert ev.tasa_final == pytest.approx(10.0)
    assert ev.peligro_promedio == pytest.approx(20.0 / 3.0)
    assert ev.dano_potencial == pytest.approx(100.0 / 3.0)
    assert ev.peso == pytest.approx(15.0)


def test_artillero_cuenta_una_sola_vez_y_altura_amplia_cobertura():
    ge, gm = _escena_corredor()
    # T2 at (5, 0.1) with height 2, beta 0.5 -> infantry R_ef = 5 * (1 + 1) = 10 (reaches E, mid, S)
    # Artillery at T2: d*f = 100 * 0.2 = 20 once per soldier (reaches E, mid, S)
    # Sniper at T2: d*f = 50 * 0.5 = 25 (reaches E, mid, S)
    motor = MotorCombate(ge, ["T2"], {"T2": 2}, beta=0.5)
    soldados = {
        1: _soldado_en_torre(1, "infanteria", "T2"),
        2: _soldado_en_torre(2, "francotirador", "T2"),
        3: _soldado_en_torre(3, "artillero", "T2"),
    }

    ev = evaluar_corredor(gm, "ES", alfa=0.1, motor_combate=motor, soldados=soldados)
    esperada = 10.0 + 25.0 + 20.0  # 55.0 at all 3 sample points
    assert (ev.tasa_inicio, ev.tasa_medio, ev.tasa_final) == pytest.approx((esperada, esperada, esperada))
    assert ev.peligro_promedio == pytest.approx(55.0)
    assert ev.dano_potencial == pytest.approx(275.0)  # 55 * 5
    assert ev.peso == pytest.approx(5.0 + 0.1 * 275.0)  # 32.5


def test_soldados_no_activos_no_aportan_peligro_y_alfa_cero_mantiene_tiempo():
    ge, gm = _escena_corredor()
    motor = MotorCombate(ge, ["T2"], {"T2": 0}, beta=0.0)
    en_base = Soldado(1, "artillero", "B")
    en_transito = Soldado(2, "francotirador", "B")
    en_transito.iniciar_transito()
    en_obra = Soldado(3, "infanteria", "B")
    en_obra.iniciar_obra()

    ev = evaluar_corredor(gm, "ES", alfa=1.0, motor_combate=motor, soldados={1: en_base, 2: en_transito, 3: en_obra})
    assert ev.dano_potencial == 0.0
    assert ev.peso == pytest.approx(5.0)

    activo = _soldado_en_torre(4, "francotirador", "T2")
    ev_alfa_cero = evaluar_corredor(gm, "ES", alfa=0.0, motor_combate=motor, soldados={4: activo})
    assert ev_alfa_cero.dano_potencial > 0
    assert ev_alfa_cero.peso == pytest.approx(5.0)


def test_evaluar_corredores_y_validaciones():
    ge, gm = _escena_corredor()
    todas = evaluar_corredores(gm, alfa=0.1)
    assert set(todas) == {"ES"}

    with pytest.raises(ValueError):
        evaluar_corredor(gm, "NO_EXISTE", alfa=0.1)
    with pytest.raises(ValueError):
        evaluar_corredor(gm, "ES", alfa=-0.1)
    with pytest.raises(ValueError):
        evaluar_corredor(gm, "ES", alfa=True)
    with pytest.raises(ValueError):
        evaluar_corredores(gm, alfa=float("inf"))

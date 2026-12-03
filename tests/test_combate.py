from pathlib import Path

import pytest

from combate import (
    Maquina,
    MotorCombate,
    crear_maquinas_convoy,
    seleccionar_objetivos,
    verificar_invariantes_combate,
)
from dominio.ge import GrafoElevado
from escenarios.carga import cargar_escenario
from transporte.puertos import RelojSimple
from transporte.servicio import Transporte
from transporte.soldado import Soldado

ESCENARIOS = Path(__file__).resolve().parents[1] / "escenarios"


def _ge_torres():
    ge = GrafoElevado()
    ge.agregar_posicion("B", 1, 1, "base")
    ge.agregar_posicion("T1", 10, 10, "candidato", radio_vigilancia=5)
    ge.agregar_posicion("T2", 30, 10, "candidato", radio_vigilancia=5)
    ge.agregar_camino("c1", "B", "T1", 2, 1)
    ge.agregar_camino("c2", "T1", "T2", 2, 1)
    return ge


def _soldado_en_torre(id_soldado, especialidad, torre):
    s = Soldado(id_soldado, especialidad, "B")
    s.iniciar_transito()
    s.llegar_a_torre(torre)
    return s


def test_seleccion_objetivos_menor_resistencia_y_empate_por_id():
    t1 = Maquina("T01", "tanque")  # 200
    c1 = Maquina("C01", "camion")  # 100
    r2 = Maquina("R02", "robot")   # 50
    r1 = Maquina("R01", "robot")   # 50

    assert seleccionar_objetivos("infanteria", [t1, c1, r2, r1]) == (r1,)
    assert seleccionar_objetivos("francotirador", [t1, c1, r2, r1]) == (r1,)

    # Damaged tank with 30 HP beats healthy robots with 50 HP
    t1.recibir_dano(170)
    assert seleccionar_objetivos("infanteria", [t1, c1, r2, r1]) == (t1,)
    assert seleccionar_objetivos("francotirador", [t1, c1, r2, r1]) == (t1,)

    # Eliminated machine is ignored
    t1.recibir_dano(30)
    assert seleccionar_objetivos("infanteria", [t1, c1, r2, r1]) == (r1,)

    # Artillery selects every living machine in deterministic ID order
    assert seleccionar_objetivos("artillero", [t1, c1, r2, r1]) == (c1, r1, r2)


def test_regla_llegada_ataca_en_siguiente_instante():
    ge = _ge_torres()
    motor = MotorCombate(ge, ["T1"], {"T1": 0}, beta=0.1)
    s1 = _soldado_en_torre(1, "infanteria", "T1")
    robot = Maquina("R01", "robot")

    motor.registrar_llegada_torre(1, "T1", instante=2.0)

    # At exact arrival instant t=2.0, soldier cannot attack yet
    res_llegada = motor.actualizar_combate(2.0, {1: s1}, [robot], posicion_convoy=(12, 10))
    assert res_llegada.ataques == ()
    assert robot.resistencia_actual == 50

    # At next combat update t=3.0, soldier attacks
    res_siguiente = motor.actualizar_combate(3.0, {1: s1}, [robot], posicion_convoy=(12, 10))
    assert len(res_siguiente.ataques) == 1
    assert robot.resistencia_actual == 40
    assert verificar_invariantes_combate(motor, [robot]) == []


def test_frecuencias_de_ataque_por_especialidad():
    ge = _ge_torres()
    esperados = {
        "infanteria": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
        "francotirador": [1, 3, 5, 7, 9, 11],
        "artillero": [1, 6, 11],
    }
    for especialidad, tiempos_esperados in esperados.items():
        motor = MotorCombate(ge, ["T1"], {"T1": 0}, beta=0.0)
        soldado = _soldado_en_torre(1, especialidad, "T1")
        motor.registrar_llegada_torre(1, "T1", instante=0.0)

        # Keep enough living targets for the whole 0..11 s window (artillero hits in AoE,
        # so we spawn fresh targets whenever the previous batch is destroyed).
        maquinas = [Maquina("T01", "tanque"), Maquina("T02", "tanque")]
        siguiente = 3
        disparos = []
        for t in range(0, 12):
            if all(m.eliminada for m in maquinas):
                maquinas.append(Maquina(f"T{siguiente:02d}", "tanque"))
                siguiente += 1
            res = motor.actualizar_combate(t, {1: soldado}, maquinas, posicion_convoy=(12, 10))
            if res.ataques:
                disparos.append(int(res.ataques[0].instante))

        assert disparos == tiempos_esperados
        assert verificar_invariantes_combate(motor, maquinas) == []


def test_alcance_efectivo_con_altura_decide_si_puede_atacar():
    ge = _ge_torres()
    # T1 height=0 -> infantry R_ef = 5.0
    # T2 height=4, beta=0.25 -> infantry R_ef = 5 * (1 + 0.25*4) = 10.0
    motor = MotorCombate(ge, ["T1", "T2"], {"T1": 0, "T2": 4}, beta=0.25)
    s1 = _soldado_en_torre(1, "infanteria", "T1")
    s2 = _soldado_en_torre(2, "infanteria", "T2")
    motor.registrar_llegada_torre(1, "T1", instante=0.0)
    motor.registrar_llegada_torre(2, "T2", instante=0.0)

    assert motor.alcance_efectivo("infanteria", "T1") == pytest.approx(5.0)
    assert motor.alcance_efectivo("infanteria", "T2") == pytest.approx(10.0)

    # Enemy at (18, 10): distance 8 from T1 (out of 5), distance 12 from T2 (out of 10)
    robot = Maquina("R01", "robot")
    res1 = motor.actualizar_combate(1.0, {1: s1, 2: s2}, [robot], posicion_convoy=(18, 10))
    assert res1.ataques == ()

    # Enemy at (22, 10): distance 12 from T1 (out), distance 8 from T2 (in of 10!)
    # Because s2 did not waste its cooldown at t=1.0, it fires immediately at t=2.0.
    res2 = motor.actualizar_combate(2.0, {1: s1, 2: s2}, [robot], posicion_convoy=(22, 10))
    assert len(res2.ataques) == 1
    assert res2.ataques[0].id_soldado == 2
    assert robot.resistencia_actual == 40
    assert verificar_invariantes_combate(motor, [robot]) == []


def test_artillero_dana_todas_las_maquinas_en_alcance_y_no_las_fuera():
    ge = _ge_torres()
    motor = MotorCombate(ge, ["T1"], {"T1": 0}, beta=0.0)  # artillero R_ef = 15
    s1 = _soldado_en_torre(1, "artillero", "T1")
    motor.registrar_llegada_torre(1, "T1", instante=0.0)

    t1 = Maquina("T01", "tanque")  # 200 -> 100
    c1 = Maquina("C01", "camion")  # 100 -> 0 (reward 100)
    r1 = Maquina("R01", "robot")   # 50 -> 0 (reward 50)
    lejos = Maquina("R02", "robot")  # out of range (dist 20 > 15)

    recompensas = []
    motor = MotorCombate(
        ge, ["T1"], {"T1": 0}, beta=0.0,
        al_recompensar=lambda mid, monto, t: recompensas.append((mid, monto, t)),
    )
    motor.registrar_llegada_torre(1, "T1", instante=0.0)

    res = motor.actualizar_combate(
        1.0,
        {1: s1},
        [t1, c1, r1, lejos],
        posiciones_maquinas={
            "T01": (15, 10),   # dist 5
            "C01": (20, 10),   # dist 10
            "R01": (25, 10),   # dist 15 (exact boundary)
            "R02": (30, 10),   # dist 20 (outside)
        },
    )
    assert len(res.ataques) == 1
    assert t1.resistencia_actual == 100 and t1.viva
    assert c1.eliminada and r1.eliminada
    assert lejos.resistencia_actual == 50 and lejos.viva
    assert res.eliminadas == ("C01", "R01")
    assert res.recompensa_total == 150
    assert recompensas == [("C01", 100, 1.0), ("R01", 50, 1.0)]
    assert not res.convoy_eliminado
    assert verificar_invariantes_combate(motor, [t1, c1, r1, lejos]) == []


def test_varios_soldados_mismo_instante_no_atacan_maquina_ya_eliminada():
    ge = _ge_torres()
    motor = MotorCombate(ge, ["T1"], {"T1": 0}, beta=0.0)
    s1 = _soldado_en_torre(1, "francotirador", "T1")  # 50 dmg, fires first (ID 1)
    s2 = _soldado_en_torre(2, "infanteria", "T1")     # 10 dmg, fires second (ID 2)
    motor.registrar_llegada_torre(1, "T1", instante=0.0)
    motor.registrar_llegada_torre(2, "T1", instante=0.0)

    r1 = Maquina("R01", "robot")
    r2 = Maquina("R02", "robot")

    res = motor.actualizar_combate(1.0, {1: s1, 2: s2}, [r1, r2], posicion_convoy=(12, 10))
    assert len(res.ataques) == 2
    assert res.ataques[0].id_soldado == 1
    assert res.ataques[0].impactos[0].id_maquina == "R01"
    assert res.ataques[0].impactos[0].eliminada
    # Soldier 2 sees R01 is dead and redirects to R02
    assert res.ataques[1].id_soldado == 2
    assert res.ataques[1].impactos[0].id_maquina == "R02"
    assert r1.eliminada and r2.resistencia_actual == 40
    assert res.recompensa_total == 50

    # When only R02 remains and s1 kills it at t=3.0, s2 must NOT fire at a dead machine
    res2 = motor.actualizar_combate(3.0, {1: s1, 2: s2}, [r1, r2], posicion_convoy=(12, 10))
    assert len(res2.ataques) == 1
    assert res2.ataques[0].id_soldado == 1
    assert res2.eliminadas == ("R02",)
    assert res2.recompensa_total == 50
    assert res2.convoy_eliminado
    assert verificar_invariantes_combate(motor, [r1, r2]) == []


def test_soldados_en_base_transito_detenido_u_obra_no_atacan():
    ge = _ge_torres()
    motor = MotorCombate(ge, ["T1"], {"T1": 0}, beta=0.0)

    en_base = Soldado(1, "francotirador", "B")
    en_transito = Soldado(2, "francotirador", "B")
    en_transito.iniciar_transito()
    detenido = Soldado(3, "francotirador", "B")
    detenido.iniciar_transito()
    detenido.detener("T1")
    en_obra = Soldado(4, "francotirador", "B")
    en_obra.iniciar_obra()

    robot = Maquina("R01", "robot")
    soldados = {1: en_base, 2: en_transito, 3: detenido, 4: en_obra}
    res = motor.actualizar_combate(1.0, soldados, [robot], posicion_convoy=(1, 1))
    assert res.ataques == ()
    assert robot.resistencia_actual == 50
    assert motor.tasa_dano_en_punto(soldados, (10, 10)) == 0.0


def test_salir_de_torre_detiene_ataques_y_volver_respeta_siguiente_instante():
    ge = _ge_torres()
    motor = MotorCombate(ge, ["T1", "T2"], {"T1": 0, "T2": 0}, beta=0.0)
    s1 = _soldado_en_torre(1, "infanteria", "T1")
    motor.registrar_llegada_torre(1, "T1", instante=0.0)
    tanque = Maquina("T01", "tanque")

    assert len(motor.actualizar_combate(1.0, {1: s1}, [tanque], posicion_convoy=(11, 10)).ataques) == 1
    assert tanque.resistencia_actual == 190

    # Soldier enters transit at t=2.0 -> does not attack
    s1.iniciar_transito()
    assert motor.actualizar_combate(2.0, {1: s1}, [tanque], posicion_convoy=(11, 10)).ataques == ()

    # Soldier arrives at T2 at t=3.0 -> observed at t=3.0, cannot attack at t=3.0
    s1.llegar_a_torre("T2")
    assert motor.actualizar_combate(3.0, {1: s1}, [tanque], posicion_convoy=(31, 10)).ataques == ()

    # Attacks at next combat update t=4.0
    assert len(motor.actualizar_combate(4.0, {1: s1}, [tanque], posicion_convoy=(31, 10)).ataques) == 1
    assert tanque.resistencia_actual == 180
    assert verificar_invariantes_combate(motor, [tanque]) == []


def test_tasa_dano_en_punto_cuenta_artillero_una_vez():
    ge = _ge_torres()
    motor = MotorCombate(ge, ["T1"], {"T1": 0}, beta=0.0)
    soldados = {
        1: _soldado_en_torre(1, "infanteria", "T1"),     # R=5,  d*f = 10
        2: _soldado_en_torre(2, "francotirador", "T1"),  # R=20, d*f = 25
        3: _soldado_en_torre(3, "artillero", "T1"),      # R=15, d*f = 20
    }
    # At (12, 10) dist=2 -> all 3 reach: 10 + 25 + 20 = 55
    assert motor.tasa_dano_en_punto(soldados, (12, 10)) == pytest.approx(55.0)
    # At (20, 10) dist=10 -> sniper + artillery reach: 25 + 20 = 45
    assert motor.tasa_dano_en_punto(soldados, (20, 10)) == pytest.approx(45.0)
    # At (28, 10) dist=18 -> only sniper reaches: 25
    assert motor.tasa_dano_en_punto(soldados, (28, 10)) == pytest.approx(25.0)
    # At (35, 10) dist=25 -> none reach: 0
    assert motor.tasa_dano_en_punto(soldados, (35, 10)) == pytest.approx(0.0)


def test_integracion_con_escenario_pequeno_y_transporte():
    escenario = cargar_escenario(ESCENARIOS / "pequeno.json")
    reloj = RelojSimple()
    transporte = Transporte(escenario.ge, reloj, escenario.plan_defensivo.torres)
    motor = MotorCombate.desde_escenario(escenario)
    maquinas = crear_maquinas_convoy(escenario.configuracion["convoy"])

    # Buy and move an artillery soldier to tower "C2" (height=3, beta=0.1 -> R_ef=19.5)
    transporte.agregar_soldado(1, "artillero")
    transporte.ordenar_traslado("B1", "C2", "moto", [1])  # direct C2 edge takes 2s

    # At t=1.0 soldier is still in transit
    reloj.avanzar_hasta(1.0)
    res1 = motor.actualizar_combate(reloj.ahora, transporte.soldados, maquinas, posicion_convoy=(4, 2))
    assert res1.ataques == ()

    # At t=2.0 soldier arrives at tower C2 -> synced at t=2.0, waits for next combat instant
    reloj.avanzar_hasta(2.0)
    res2 = motor.actualizar_combate(reloj.ahora, transporte.soldados, maquinas, posicion_convoy=(4, 2))
    assert res2.ataques == ()

    # At t=3.0 artillery fires on all 4 machines (1 tank, 1 truck, 2 robots)
    reloj.avanzar_hasta(3.0)
    res3 = motor.actualizar_combate(reloj.ahora, transporte.soldados, maquinas, posicion_convoy=(4, 2))
    assert len(res3.ataques) == 1
    assert set(res3.eliminadas) == {"C01", "R01", "R02"}
    assert res3.recompensa_total == 200
    assert maquinas["T01"].resistencia_actual == 100
    assert not res3.convoy_eliminado

    # At t=7.0 still on 5s cooldown (next shot at 8.0)
    reloj.avanzar_hasta(7.0)
    res4 = motor.actualizar_combate(reloj.ahora, transporte.soldados, maquinas, posicion_convoy=(4, 2))
    assert res4.ataques == ()

    # At t=8.0 artillery finishes the last tank -> convoy eliminated!
    reloj.avanzar_hasta(8.0)
    res5 = motor.actualizar_combate(reloj.ahora, transporte.soldados, maquinas, posicion_convoy=(4, 2))
    assert res5.eliminadas == ("T01",)
    assert res5.recompensa_total == 150
    assert res5.convoy_eliminado
    assert verificar_invariantes_combate(motor, maquinas) == []


def test_errores_validacion_no_mutan_estado():
    ge = _ge_torres()
    with pytest.raises(ValueError):
        MotorCombate(ge, ["NO_EXISTE"], {"NO_EXISTE": 0}, beta=0.1)
    with pytest.raises(ValueError):
        MotorCombate(ge, ["T1"], {}, beta=0.1)

    motor = MotorCombate(ge, ["T1"], {"T1": 0}, beta=0.1)
    s1 = _soldado_en_torre(1, "infanteria", "T1")
    robot = Maquina("R01", "robot")
    motor.registrar_llegada_torre(1, "T1", instante=0.0)
    motor.actualizar_combate(2.0, {1: s1}, [robot], posicion_convoy=(11, 10))
    assert robot.resistencia_actual == 40

    # Backward clock rejected without changing state
    with pytest.raises(ValueError):
        motor.actualizar_combate(1.0, {1: s1}, [robot], posicion_convoy=(11, 10))
    # Missing position rejected without changing state
    with pytest.raises(ValueError):
        motor.actualizar_combate(3.0, {1: s1}, [robot])
    assert robot.resistencia_actual == 40
    assert motor.ultimo_instante == 2.0


def test_compatibilidad_con_todos_los_escenarios_del_repositorio():
    for ruta in sorted(ESCENARIOS.glob("*.json")):
        escenario = cargar_escenario(ruta)
        motor = MotorCombate.desde_escenario(escenario)
        maquinas = crear_maquinas_convoy(escenario.configuracion["convoy"])
        assert len(maquinas) == sum(escenario.configuracion["convoy"].values())
        for id_torre in escenario.plan_defensivo.torres:
            assert motor.alcance_efectivo("infanteria", id_torre) >= 5.0
            assert motor.alcance_efectivo("francotirador", id_torre) >= 20.0
            assert motor.alcance_efectivo("artillero", id_torre) >= 15.0


def test_determinismo_en_combate():
    def correr():
        ge = _ge_torres()
        motor = MotorCombate(ge, ["T1"], {"T1": 2}, beta=0.1)
        soldados = {
            2: _soldado_en_torre(2, "infanteria", "T1"),
            1: _soldado_en_torre(1, "francotirador", "T1"),
            3: _soldado_en_torre(3, "artillero", "T1"),
        }
        for sid in soldados:
            motor.registrar_llegada_torre(sid, "T1", instante=0.0)
        maquinas = crear_maquinas_convoy({"tanques": 2, "camiones": 1, "robots": 2})
        resultados = [
            motor.actualizar_combate(t, soldados, maquinas, posicion_convoy=(12, 10))
            for t in range(0, 10)
        ]
        assert verificar_invariantes_combate(motor, maquinas) == []
        return resultados, motor.historial

    r1, h1 = correr()
    r2, h2 = correr()
    assert r1 == r2
    assert h1 == h2


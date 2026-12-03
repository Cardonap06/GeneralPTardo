from pathlib import Path

import pytest

from combate import MotorCombate, verificar_invariantes_combate
from convoy import Convoy, verificar_invariantes_convoy
from dominio.ge import GrafoElevado
from dominio.gm import GrafoLaberinto
from escenarios.carga import cargar_escenario
from transporte.soldado import Soldado

ESCENARIOS = Path(__file__).resolve().parents[1] / "escenarios"


def _soldado_en_torre(id_soldado, especialidad, torre):
    s = Soldado(id_soldado, especialidad, "B")
    s.iniciar_transito()
    s.llegar_a_torre(torre)
    return s


def test_convoy_desde_escenario_formacion_compacta_y_movimiento_lineal():
    escenario = cargar_escenario(ESCENARIOS / "pequeno.json")
    convoy = Convoy.desde_escenario(escenario)

    assert len(convoy.maquinas) == 4
    assert len(convoy.maquinas_vivas) == 4
    assert convoy.vertice_actual == "E"
    assert convoy.posicion == pytest.approx((0.0, 2.0))
    assert not convoy.en_salida

    # EA: E=(0,2) -> A=(4,2), length=4, speed=2 -> duration=2s
    pos_mid = convoy.avanzar_hasta(1.0)
    assert pos_mid == pytest.approx((2.0, 2.0))
    assert convoy.tramo_actual.id_corredor == "EA"
    assert convoy.vertice_actual == "E"

    # At t=2.0 arrives at A=(4,2) and commits to AS (duration=2s -> arrival at 4.0)
    pos_a = convoy.avanzar_hasta(2.0)
    assert pos_a == pytest.approx((4.0, 2.0))
    assert convoy.vertice_actual == "A"
    assert convoy.vertice_anterior == "E"
    assert convoy.tramo_actual.id_corredor == "AS"

    # At t=3.0 halfway through AS -> (6, 2)
    assert convoy.avanzar_hasta(3.0) == pytest.approx((6.0, 2.0))

    # At t=4.0 reaches exit S=(8,2)
    pos_s = convoy.avanzar_hasta(4.0)
    assert pos_s == pytest.approx((8.0, 2.0))
    assert convoy.en_salida and convoy.llego_vivo_a_salida
    assert convoy.historial_vertices == ("E", "A", "S")
    assert convoy.historial_corredores == ("EA", "AS")
    assert verificar_invariantes_convoy(convoy) == []


def test_no_cambia_de_direccion_a_mitad_del_corredor_y_recalcula_en_interseccion():
    # Diamond with mid-junction A having two onward paths: A->S (fast, becomes dangerous) and A->M->S (safe)
    ge = GrafoElevado()
    ge.agregar_posicion("B", 1, 1, "base")
    ge.agregar_posicion("T_AS", 10, 2, "candidato", radio_vigilancia=3)

    gm = GrafoLaberinto()
    gm.agregar_vertice("E", 0, 2)
    gm.agregar_vertice("A", 6, 2)
    gm.agregar_vertice("M", 10, 14)
    gm.agregar_vertice("S", 14, 2)
    gm.agregar_corredor("EA", "E", "A", longitud=6, velocidad=2)   # 3 s
    gm.agregar_corredor("AS", "A", "S", longitud=8, velocidad=2)   # 4 s
    gm.agregar_corredor("AM", "A", "M", longitud=5, velocidad=1)   # 5 s
    gm.agregar_corredor("MS", "M", "S", longitud=5, velocidad=1)   # 5 s (total A->M->S = 10 s)
    gm.definir_entrada_salida("E", "S")

    motor = MotorCombate(ge, ["T_AS"], {"T_AS": 0}, beta=0.0)
    eventos = []
    from combate import crear_maquinas_convoy
    convoy = Convoy(
        gm,
        crear_maquinas_convoy({"tanques": 1, "camiones": 0, "robots": 1}),
        alfa=0.5,
        al_evento=lambda tipo, detalle: eventos.append((tipo, detalle)),
    )

    # At t=0 no soldiers -> chooses E -> A -> S, commits to EA (0..3s)
    convoy.avanzar_hasta(1.5, soldados={}, motor_combate=motor)
    assert convoy.tramo_actual.id_corredor == "EA"
    assert convoy.ruta_actual.vertices == ["E", "A", "S"]

    # Suddenly 3 infantry appear on T_AS=(10,2) while convoy is mid-corridor EA!
    soldados = {i: _soldado_en_torre(i, "infanteria", "T_AS") for i in (1, 2, 3)}
    # Cannot force a route decision mid-corridor
    with pytest.raises(ValueError, match="no puede cambiar de dirección"):
        convoy.decidir_siguiente_tramo(1.5, soldados=soldados, motor_combate=motor)

    # At t=2.5 convoy is STILL finishing EA without turning around
    convoy.avanzar_hasta(2.5, soldados=soldados, motor_combate=motor)
    assert convoy.tramo_actual.id_corredor == "EA"

    # At t=3.0 convoy arrives at intersection A, recalculates weights with active defenses,
    # sees AS is heavily defended (w(AS) = 4 + 0.5*(30*4) = 64 vs A->M->S = 10) and diverts to AM!
    convoy.avanzar_hasta(3.0, soldados=soldados, motor_combate=motor)
    assert convoy.vertice_actual == "A"
    assert convoy.tramo_actual.id_corredor == "AM"
    assert convoy.ruta_actual.vertices == ["A", "M", "S"]

    # Finishes safely via M -> S at t=13.0
    convoy.avanzar_hasta(13.0, soldados=soldados, motor_combate=motor)
    assert convoy.en_salida and convoy.historial_vertices == ("E", "A", "M", "S")
    assert any(tipo == "convoy_salida" for tipo, _ in eventos)
    assert verificar_invariantes_convoy(convoy) == []


def test_convoy_eliminado_en_combate_se_detiene_y_no_llega_a_salida():
    escenario = cargar_escenario(ESCENARIOS / "pequeno.json")
    motor = MotorCombate.desde_escenario(escenario)
    convoy = Convoy.desde_escenario(escenario)

    # Put 3 artilleros on tower "C2" (6, 2, height=3 -> R_ef=19.5 covers whole maze)
    soldados = {i: _soldado_en_torre(i, "artillero", "C2") for i in (1, 2, 3)}
    for sid in soldados:
        motor.registrar_llegada_torre(sid, "C2", instante=0.0)

    # Advance to t=1.0 -> convoy at (2, 2), combat fires 3 artilleros (300 AoE dmg -> wipes all 4 machines!)
    pos = convoy.avanzar_hasta(1.0, soldados=soldados, motor_combate=motor)
    assert pos == pytest.approx((2.0, 2.0))
    res = motor.actualizar_combate(1.0, soldados, convoy.maquinas, posicion_convoy=pos)
    assert res.convoy_eliminado
    assert convoy.eliminado and not convoy.tiene_maquinas_vivas

    # Further clock advancement must NOT move the destroyed convoy or mark exit arrival
    pos_despues = convoy.avanzar_hasta(10.0, soldados=soldados, motor_combate=motor)
    assert pos_despues == pytest.approx((2.0, 2.0))
    assert not convoy.en_salida and not convoy.llego_vivo_a_salida
    assert verificar_invariantes_combate(motor, convoy.maquinas) == []
    assert verificar_invariantes_convoy(convoy) == []


def test_pausa_en_interseccion_con_decidir_al_llegar_false():
    escenario = cargar_escenario(ESCENARIOS / "pequeno.json")
    convoy = Convoy.desde_escenario(escenario)

    # Arrive at A at t=2.0 without immediately departing
    pos = convoy.avanzar_hasta(2.0, decidir_al_llegar=False)
    assert pos == pytest.approx((4.0, 2.0))
    assert convoy.vertice_actual == "A"
    assert convoy.tramo_actual is None

    # Coordinator can inspect/combat at t=2.0 and then explicitly commit next leg
    dec = convoy.decidir_siguiente_tramo(2.0)
    assert dec.corredor_elegido == "AS"
    assert convoy.tramo_actual.instante_llegada == pytest.approx(4.0)
    assert verificar_invariantes_convoy(convoy) == []


def test_todos_los_escenarios_del_repositorio_recorren_hasta_salida_y_son_deterministas():
    for ruta in sorted(ESCENARIOS.glob("*.json")):
        escenario = cargar_escenario(ruta)

        def ejecutar():
            convoy = Convoy.desde_escenario(escenario)
            motor = MotorCombate.desde_escenario(escenario)
            t = 0.0
            while not convoy.en_salida and t < 300.0:
                t += 1.0
                convoy.avanzar_hasta(t, soldados={}, motor_combate=motor)
            assert verificar_invariantes_convoy(convoy) == []
            return convoy.historial_vertices, convoy.historial_corredores, convoy.instante_actual

        h1 = ejecutar()
        h2 = ejecutar()
        assert h1 == h2
        assert h1[0][0] == escenario.gm.entrada
        assert h1[0][-1] == escenario.gm.salida

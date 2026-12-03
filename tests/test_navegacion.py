import pytest

from combate import MotorCombate
from convoy import seleccionar_ruta_reactiva
from dominio.ge import GrafoElevado
from dominio.gm import GrafoLaberinto
from transporte.soldado import Soldado


def _soldado_en_torre(id_soldado, especialidad, torre):
    s = Soldado(id_soldado, especialidad, "B")
    s.iniciar_transito()
    s.llegar_a_torre(torre)
    return s


def _laberinto_dos_rutas():
    """E -- A -- S (fast: 2+2=4s) and E -- D -- S (slow: 6+6=12s), plus A -- M -- S (medium)."""
    ge = GrafoElevado()
    ge.agregar_posicion("B", 1, 1, "base")
    ge.agregar_posicion("T_AS", 6, 2, "candidato", radio_vigilancia=3)

    gm = GrafoLaberinto()
    gm.agregar_vertice("E", 0, 2)
    gm.agregar_vertice("A", 4, 2)
    gm.agregar_vertice("D", 4, 20)
    gm.agregar_vertice("S", 8, 2)
    gm.agregar_corredor("EA", "E", "A", longitud=4, velocidad=2)   # 2 s
    gm.agregar_corredor("AS", "A", "S", longitud=4, velocidad=2)   # 2 s
    gm.agregar_corredor("ED", "E", "D", longitud=6, velocidad=1)   # 6 s
    gm.agregar_corredor("DS", "D", "S", longitud=6, velocidad=1)   # 6 s
    gm.definir_entrada_salida("E", "S")
    return ge, gm


def test_sin_defensas_elige_ruta_mas_rapida():
    ge, gm = _laberinto_dos_rutas()
    motor = MotorCombate(ge, ["T_AS"], {"T_AS": 0}, beta=0.0)
    dec = seleccionar_ruta_reactiva(gm, "E", alfa=0.5, motor_combate=motor, soldados={})
    assert dec.ruta.vertices == ["E", "A", "S"]
    assert dec.corredor_elegido == "EA"
    assert dec.siguiente_vertice == "A"
    assert not dec.evito_retroceso and not dec.retroceso_permitido


def test_desvia_a_ruta_segura_cuando_peligro_supera_ahorro_de_tiempo():
    ge, gm = _laberinto_dos_rutas()
    # 3 infantry at T_AS=(6,2), R_ef=5 -> covers A=(4,2), mid=(6,2), S=(8,2) -> D=30 on AS
    # Also covers A=(4,2) on EA (only end point in range: dist(6,2 to 4,2)=2 <= 5; mid=(2,2) dist 4 <= 5; E=(0,2) dist 6 > 5)
    # With alfa=0.5: w(AS) = 2 + 0.5*(30*2) = 32, so E->D->S (12s, far away at y=20) is much cheaper!
    motor = MotorCombate(ge, ["T_AS"], {"T_AS": 0}, beta=0.0)
    soldados = {i: _soldado_en_torre(i, "infanteria", "T_AS") for i in (1, 2, 3)}
    dec = seleccionar_ruta_reactiva(gm, "E", alfa=0.5, motor_combate=motor, soldados=soldados)
    assert dec.ruta.vertices == ["E", "D", "S"]
    assert dec.corredor_elegido == "ED"
    assert dec.siguiente_vertice == "D"


def test_evita_retroceso_eligiendo_alternativa_de_menor_costo():
    ge, gm = _laberinto_dos_rutas()
    # Add two forward alternatives from A: A->S (heavily defended) and A->M->S (moderately costly)
    gm.agregar_vertice("M", 6, 15)
    gm.agregar_corredor("AM", "A", "M", longitud=10, velocidad=1)  # 10 s
    gm.agregar_corredor("MS", "M", "S", longitud=10, velocidad=1)  # 10 s (total A->M->S = 20 s)

    # Place 3 infantry at T_AS=(6,2), R_ef=5, alfa=1.0:
    # From A (arriving from E):
    # - Optimal unconstrained route backtracks A -> E -> D -> S (cost ~ 2 + 0.5*... + 12 < 20)
    # Wait: make alfa=0.5 and put T_AS right at S=(8,2) so EA has 0 danger and AS has huge danger!
    ge2 = GrafoElevado()
    ge2.agregar_posicion("B", 1, 1, "base")
    ge2.agregar_posicion("T_S", 10, 2, "candidato", radio_vigilancia=3)  # dist to A=6 (>5), mid(AS)=4 (<=5), S=2 (<=5)
    motor = MotorCombate(ge2, ["T_S"], {"T_S": 0}, beta=0.0)
    soldados = {i: _soldado_en_torre(i, "infanteria", "T_S") for i in (1, 2, 3)}  # D=30

    # On AS: start A (out), mid (in: 30), end S (in: 30) -> D_prom=20, P=40 -> with alfa=1.0: w(AS) = 42
    # On EA: E, mid, A all dist >= 6 > 5 -> w(EA) = 2; w(ED)+w(DS) = 12 -> backtrack A->E->D->S costs 14!
    # Alternatives from A without returning to E:
    #   - A -> M -> S: cost 20 (since M=(6,15) out of range, S=(8,2) in range on MS -> D_prom=10, P=100... wait)
    # Let's place M and S cleanly: actually put tower on mid of AS=(6,2) with small beta? No, even cleaner:
    # Put T_AS at (6, 2) with height 0 (R_ef = 5), move A to (0, 2) or use a dedicated small graph!
    gm3 = GrafoLaberinto()
    gm3.agregar_vertice("E", 0, 0)
    gm3.agregar_vertice("A", 10, 0)
    gm3.agregar_vertice("D", 0, 20)
    gm3.agregar_vertice("M", 20, 20)
    gm3.agregar_vertice("N", 20, -20)
    gm3.agregar_vertice("S", 30, 0)
    gm3.agregar_corredor("EA", "E", "A", longitud=2, velocidad=1)   # 2 s
    gm3.agregar_corredor("ED", "E", "D", longitud=3, velocidad=1)   # 3 s
    gm3.agregar_corredor("DS", "D", "S", longitud=3, velocidad=1)   # 3 s (backtrack A->E->D->S = 8 s)
    gm3.agregar_corredor("AS", "A", "S", longitud=50, velocidad=1)  # 50 s (expensive direct)
    gm3.agregar_corredor("AM", "A", "M", longitud=7, velocidad=1)   # 7 s
    gm3.agregar_corredor("MS", "M", "S", longitud=7, velocidad=1)   # 7 s (alt1 = 14 s)
    gm3.agregar_corredor("AN", "A", "N", longitud=12, velocidad=1)  # 12 s
    gm3.agregar_corredor("NS", "N", "S", longitud=12, velocidad=1)  # 12 s (alt2 = 24 s)
    gm3.definir_entrada_salida("E", "S")

    # Convoy at A with previous vertex E:
    # Unconstrained optimal is A -> E -> D -> S (8 s) -> backtracks to E!
    # Alternatives with different first move: A->M->S (14 s), A->N->S (24 s), A->S (50 s).
    # Must pick cheapest non-backtracking alternative: A -> M -> S (14 s).
    dec = seleccionar_ruta_reactiva(gm3, "A", alfa=0.0, vertice_anterior="E")
    assert dec.ruta_optima.vertices == ["A", "E", "D", "S"]
    assert dec.ruta.vertices == ["A", "M", "S"]
    assert dec.corredor_elegido == "AM"
    assert dec.siguiente_vertice == "M"
    assert dec.evito_retroceso and not dec.retroceso_permitido


def test_permite_retroceso_en_callejon_sin_salida_y_no_rebota_en_rama_muerta():
    gm = GrafoLaberinto()
    gm.agregar_vertice("E", 0, 0)
    gm.agregar_vertice("A", 5, 0)
    gm.agregar_vertice("X", 10, 0)  # dead end branch from A
    gm.agregar_vertice("Z", 15, 0)  # deeper dead end from X
    gm.agregar_vertice("S", 5, 10)
    gm.agregar_corredor("EA", "E", "A", longitud=2, velocidad=1)
    gm.agregar_corredor("AS", "A", "S", longitud=2, velocidad=1)
    gm.agregar_corredor("AX", "A", "X", longitud=2, velocidad=1)
    gm.agregar_corredor("XZ", "X", "Z", longitud=1, velocidad=1)
    gm.definir_entrada_salida("E", "S")

    # At X coming from A: Z is a dead end (cannot reach S without returning through X).
    # So there is NO valid simple alternative to S; backtracking X -> A must be allowed!
    dec = seleccionar_ruta_reactiva(gm, "X", alfa=0.0, vertice_anterior="A")
    assert dec.ruta.vertices == ["X", "A", "S"]
    assert dec.corredor_elegido == "AX"
    assert dec.siguiente_vertice == "A"
    assert dec.retroceso_permitido and not dec.evito_retroceso


def test_evita_retroceso_con_corredores_paralelos_al_vertice_anterior():
    gm = GrafoLaberinto()
    gm.agregar_vertice("E", 0, 0)
    gm.agregar_vertice("A", 5, 0)
    gm.agregar_vertice("M", 5, 5)
    gm.agregar_vertice("S", 10, 0)
    gm.agregar_corredor("EA1", "E", "A", longitud=1, velocidad=1)
    gm.agregar_corredor("EA2", "E", "A", longitud=2, velocidad=1)  # parallel corridor to E!
    gm.agregar_corredor("ES", "E", "S", longitud=1, velocidad=1)   # backtrack via E costs 2 or 3
    gm.agregar_corredor("AM", "A", "M", longitud=5, velocidad=1)
    gm.agregar_corredor("MS", "M", "S", longitud=5, velocidad=1)   # non-backtrack costs 10
    gm.definir_entrada_salida("E", "S")

    dec = seleccionar_ruta_reactiva(gm, "A", alfa=0.0, vertice_anterior="E")
    assert dec.ruta.vertices == ["A", "M", "S"]
    assert dec.evito_retroceso


def test_navegacion_valida_errores():
    _, gm = _laberinto_dos_rutas()
    with pytest.raises(ValueError):
        seleccionar_ruta_reactiva(gm, "NO_EXISTE", alfa=0.1)
    with pytest.raises(ValueError):
        seleccionar_ruta_reactiva(gm, "S", alfa=0.1)
    with pytest.raises(ValueError):
        seleccionar_ruta_reactiva(gm, "E", alfa=-1)
    with pytest.raises(ValueError):
        seleccionar_ruta_reactiva(gm, "E", alfa=0.1, vertice_anterior="FANTASMA")

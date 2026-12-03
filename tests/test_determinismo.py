from tests.simulacion_comun import ejecutar


def test_mismo_escenario_y_mismas_entradas_dan_el_mismo_registro():
    for semilla in range(25):
        a = [tuple(e) for e in ejecutar(semilla).eventos]
        b = [tuple(e) for e in ejecutar(semilla).eventos]
        assert a == b


def test_los_eventos_se_registran_en_orden_de_reloj():
    for semilla in range(25):
        instantes = [e.instante for e in ejecutar(semilla).eventos]
        assert instantes == sorted(instantes)

from tests.conftest import grafo_basico
from transporte.puentes import GestorPuentes
from transporte.puertos import RelojSimple
from transporte.servicio import Transporte
from transporte.soldado import DETENIDO, TORRE


def _servicio(n=2):
    t = Transporte(grafo_basico(), RelojSimple(), ["T1", "T2"])
    GestorPuentes(t, 10, 2)
    for i in range(1, n + 1):
        t.agregar_soldado(i, "infanteria")
    return t


def test_quien_no_entro_al_tramo_recalcula_desde_el_siguiente_vertice():
    t = _servicio()
    traslado = t.ordenar_traslado("B", "T2", "pie", [1])
    t.reloj.avanzar_hasta(1)  # still on c1, has not entered the bridge
    t.ge.establecer_resistencia("p1", 0)
    t.reloj.avanzar_hasta(4)  # reaches T1 and finds the bridge down
    assert traslado.ruta.vertices == ["T1", "B", "T2"]
    assert "p1" not in traslado.ruta.aristas
    t.reloj.avanzar_hasta(100)
    assert (t.soldados[1].estado, t.soldados[1].posicion) == (TORRE, "T2")
    assert "ruta" in [e.tipo for e in t.eventos]


def test_sin_alternativa_queda_detenido_y_libera_su_reserva():
    t = _servicio()
    t.ordenar_traslado("B", "T2", "moto", [1])
    t.ge.establecer_resistencia("p1", 0)
    t.reloj.avanzar_hasta(100)
    assert (t.soldados[1].estado, t.soldados[1].posicion) == (DETENIDO, "T1")
    assert t.torres["T2"].reservas == frozenset() and t.torres["T2"].capacidad_libre == 3
    assert t.traslados_activos == () and len(t.detenidos) == 1


def test_el_que_ya_cruza_el_puente_termina_aunque_se_destruya():
    t = _servicio()
    t.ordenar_traslado("B", "T1", "moto", [1])
    t.reloj.avanzar_hasta(2)
    t.ordenar_traslado("T1", "T2", "moto", [1])
    t.ge.establecer_resistencia("p1", 0)  # destroyed while crossing
    t.reloj.avanzar_hasta(100)
    assert t.soldados[1].posicion == "T2"


def test_el_detenido_llega_despues_de_reconstruir_el_puente():
    t = _servicio(3)
    t.ordenar_traslado("B", "T2", "moto", [1])
    t.ge.establecer_resistencia("p1", 0)
    t.reloj.avanzar_hasta(50)
    assert t.soldados[1].estado == DETENIDO
    t.puentes.solicitar_reconstruccion("p1")  # workers 2 and 3
    t.reloj.avanzar_hasta(60)  # rebuilt at 60
    assert t.soldados[1].estado == "transito"
    t.reloj.avanzar_hasta(100)
    assert (t.soldados[1].estado, t.soldados[1].posicion) == (TORRE, "T2")
    assert t.detenidos == () and "reanudado" in [e.tipo for e in t.eventos]


def test_si_la_torre_destino_se_llena_el_detenido_sigue_detenido():
    t = _servicio(5)
    t.ordenar_traslado("B", "T2", "moto", [1])
    t.ge.establecer_resistencia("p1", 0)
    t.reloj.avanzar_hasta(50)
    for i in (2, 3, 4):
        t.torres["T2"].reservar(i)  # someone else filled the tower
    t.puentes.solicitar_reconstruccion("p1")  # workers: 2 and 3 (still at the base)
    t.reloj.avanzar_hasta(100)
    assert t.soldados[1].estado == DETENIDO and len(t.detenidos) == 1
    assert "reintento" in [e.tipo for e in t.eventos]

from escenarios.carga import cargar_escenario
from ui import acciones


def _escenario():
    return cargar_escenario("escenarios/pequeno.json")


def test_flujo_de_compra_traslado_y_reloj():
    escenario = _escenario()
    assert "incorporado" in acciones.comprar(escenario, "infanteria")
    torre = escenario.plan_defensivo.torres[0]
    mensaje = acciones.confirmar_traslado(escenario, "B1", torre, "A pie", (1,))
    assert "en marcha" in mensaje, mensaje
    assert "Reloj lógico en 1" in acciones.controlar_reloj(escenario, "avanzar", 1)
    assert acciones.sesion(escenario).transporte.traslados_activos


def test_una_orden_rechazada_devuelve_el_motivo_exacto():
    escenario = _escenario()
    mensaje = acciones.confirmar_traslado(escenario, "B1", "B1", "Moto", (1,))
    assert mensaje == "Orden rechazada: El origen y el destino deben ser distintos."
    assert "no existe" in acciones.confirmar_traslado(escenario, "B1", escenario.plan_defensivo.torres[0], "A pie", (9,))


def test_vuelo_sin_soldados_o_con_presupuesto_insuficiente_se_rechaza():
    escenario = _escenario()
    assert acciones.confirmar_traslado(escenario, "B1", "C2", "Helicóptero", ()).startswith("Orden rechazada")
    assert acciones.comprar(escenario, "artillero").startswith("Soldado")
    assert acciones.comprar(escenario, "artillero").startswith("Soldado")  # 1000 -> 0
    assert "Presupuesto insuficiente" in acciones.confirmar_traslado(escenario, "B1", "C2", "Helicóptero", (1,))


def test_reconstruccion_de_un_puente_sano_se_rechaza():
    assert "no está destruido" in acciones.solicitar_reconstruccion(_escenario(), "P1")


def test_reiniciar_descarta_la_sesion():
    escenario = _escenario()
    acciones.comprar(escenario, "infanteria")
    acciones.reiniciar(escenario)
    assert acciones.sesion(escenario).transporte.soldados == {}

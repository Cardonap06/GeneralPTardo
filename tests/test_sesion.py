import pytest

from escenarios.carga import cargar_escenario
from transporte.invariantes import verificar_invariantes
from transporte.sesion import Sesion, copiar_ge


@pytest.mark.parametrize("nombre", ["pequeno", "arrayan", "quebrada"])
def test_la_sesion_se_arma_con_cada_escenario(nombre):
    s = Sesion(cargar_escenario(f"escenarios/{nombre}.json"))
    assert s.presupuesto.disponible == s.escenario.configuracion["presupuesto_inicial"]
    assert s.vuelos.helicoptero.usos_restantes == s.escenario.configuracion["helicoptero"]["usos"]
    assert verificar_invariantes(s.transporte, s.presupuesto) == []


def test_la_copia_del_grafo_es_independiente():
    escenario = cargar_escenario("escenarios/pequeno.json")
    s = Sesion(escenario)
    s.ge.establecer_resistencia("P1", 0)
    assert escenario.ge.caminos["P1"].resistencia_actual == 7
    assert copiar_ge(escenario.ge).caminos["P1"].resistencia_actual == 7


def test_compra_descuenta_presupuesto_y_deja_al_soldado_en_la_base():
    s = Sesion(cargar_escenario("escenarios/pequeno.json"))
    id_soldado = s.comprar_soldado("infanteria")
    assert s.transporte.soldados[id_soldado].posicion == s.transporte.base
    assert s.presupuesto.disponible == 900
    s.comprar_soldado("artillero")  # 900 -> 400
    with pytest.raises(ValueError, match="Presupuesto insuficiente"):
        s.comprar_soldado("artillero")
    assert s.presupuesto.disponible == 400 and len(s.transporte.soldados) == 2

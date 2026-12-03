"""Builds a transport session (clock, budget, bridges, helicopter) from a scenario."""

from dominio.ge import GrafoElevado, Puente
from transporte.helicoptero import Helicoptero
from transporte.puentes import GestorPuentes
from transporte.puertos import PresupuestoSimple, RelojSimple
from transporte.servicio import Transporte
from transporte.vuelos import ServicioVuelos


def copiar_ge(ge):
    """Return an independent copy of GE so the session never edits the loaded scenario.

    Uses only the public API; the current bridge state is restored afterwards.
    """
    copia = GrafoElevado()
    for p in ge.posiciones.values():
        copia.agregar_posicion(p.id_posicion, p.x, p.y, p.tipo, radio_vigilancia=p.radio_vigilancia)
    for c in ge.caminos.values():
        if isinstance(c, Puente):
            copia.agregar_puente(
                c.id_camino, c.origen, c.destino, c.tiempo_pie, c.tiempo_moto,
                resistencia_maxima=c.resistencia_maxima, resistencia_actual=c.resistencia_actual,
            )
        else:
            copia.agregar_camino(c.id_camino, c.origen, c.destino, c.tiempo_pie, c.tiempo_moto)
    return copia


class Sesion:
    """Everything the transport UI needs, wired together. Contains no drawing code."""

    def __init__(self, escenario):
        config = escenario.configuracion
        self.escenario = escenario
        self.ge = copiar_ge(escenario.ge)
        self.reloj = RelojSimple()
        self.presupuesto = PresupuestoSimple(config["presupuesto_inicial"])
        self.transporte = Transporte(self.ge, self.reloj, escenario.plan_defensivo.torres)
        self.puentes = GestorPuentes(
            self.transporte, config["reconstruccion"]["tiempo"], config["reconstruccion"]["personal"]
        )
        heli = config["helicoptero"]
        self.vuelos = ServicioVuelos(
            self.transporte, Helicoptero(heli["velocidad"], heli["costo"], heli["usos"]), self.presupuesto
        )
        self._siguiente_soldado = 1

    def comprar_soldado(self, especialidad):
        """Interim purchase: the shared budget module should replace this method.

        Reserves and commits the unit cost, then adds the soldier at the base.
        """
        unidades = self.escenario.configuracion["unidades_defensivas"]
        if especialidad not in unidades:
            raise ValueError("La especialidad debe ser infanteria, francotirador o artillero.")
        token = self.presupuesto.reservar(unidades[especialidad]["costo"])
        id_soldado = self._siguiente_soldado
        self._siguiente_soldado += 1
        self.transporte.agregar_soldado(id_soldado, especialidad)
        self.presupuesto.confirmar(token)
        self.transporte.registrar("compra", f"Soldado {id_soldado} ({especialidad}) incorporado en la base.")
        return id_soldado

    def avanzar(self, segundos):
        """Move the logical clock forward and fire every due event."""
        self.reloj.avanzar_hasta(self.reloj.ahora + segundos)

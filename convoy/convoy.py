"""Enemy convoy entity: compact formation, corridor traversal and reactive updates.

Implements Section 6 composition and movement without importing pygame:
- Individual Maquina instances share one compact 2D position and route.
- No collisions or overtaking are simulated.
- At every intersection the convoy recalculates corridor weights using active
  defenses and commits to the first corridor of the chosen route.
- Direction never changes while traversing a corridor.
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import NamedTuple

from combate.especialidades import TOLERANCIA, _validar_numero
from combate.maquina import Maquina, crear_maquinas_convoy
from convoy.navegacion import DecisionRuta, seleccionar_ruta_reactiva


class TramoConvoy(NamedTuple):
    """Active corridor traversal committed by the convoy."""

    id_corredor: str | int
    origen: str | int
    destino: str | int
    instante_inicio: float
    instante_llegada: float
    duracion: float


def _normalizar_maquinas(maquinas):
    if isinstance(maquinas, Mapping):
        items = list(maquinas.values())
    else:
        items = list(maquinas)
    resultado = {}
    for maquina in items:
        if not isinstance(maquina, Maquina):
            raise ValueError("Todas las unidades del convoy deben ser instancias de Maquina.")
        if maquina.id_maquina in resultado:
            raise ValueError(f"La máquina {maquina.id_maquina!r} está duplicada en el convoy.")
        resultado[maquina.id_maquina] = maquina
    return resultado


class Convoy:
    """Compact formation of enemy machines advancing reactively through GM."""

    def __init__(self, gm, maquinas, alfa, *, al_evento=None):
        _validar_numero(alfa, "El coeficiente alfa")
        if gm.entrada not in gm.vertices or gm.salida not in gm.vertices:
            raise ValueError("GM debe tener entrada y salida válidas configuradas.")
        if gm.entrada == gm.salida:
            raise ValueError("La entrada y la salida de GM deben ser vértices distintos.")
        if al_evento is not None and not callable(al_evento):
            raise ValueError("El manejador al_evento debe ser invocable.")

        self.gm = gm
        self.alfa = float(alfa)
        self._maquinas = _normalizar_maquinas(maquinas)
        self._al_evento = al_evento

        self._vertice_actual = gm.entrada
        self._vertice_anterior = None
        self._tramo_actual = None
        self._instante_actual = 0.0
        self._ultima_decision = None
        self._historial_vertices = [gm.entrada]
        self._historial_corredores = []
        self._historial_decisiones = []

    @classmethod
    def desde_escenario(cls, escenario, *, al_evento=None):
        """Instantiate a convoy directly from a validated Escenario."""
        config = escenario.configuracion
        maquinas = crear_maquinas_convoy(config["convoy"])
        return cls(escenario.gm, maquinas, config["alfa"], al_evento=al_evento)

    # -- state queries -------------------------------------------------

    @property
    def maquinas(self):
        return MappingProxyType(self._maquinas)

    @property
    def maquinas_vivas(self):
        return tuple(m for m in self._maquinas.values() if m.viva)

    @property
    def maquinas_eliminadas(self):
        return tuple(m for m in self._maquinas.values() if m.eliminada)

    @property
    def tiene_maquinas_vivas(self):
        return any(m.viva for m in self._maquinas.values())

    @property
    def eliminado(self):
        return bool(self._maquinas) and not self.tiene_maquinas_vivas

    @property
    def vertice_actual(self):
        return self._vertice_actual

    @property
    def vertice_anterior(self):
        return self._vertice_anterior

    @property
    def tramo_actual(self):
        return self._tramo_actual

    @property
    def en_movimiento(self):
        return self._tramo_actual is not None

    @property
    def en_salida(self):
        return self._vertice_actual == self.gm.salida and self._tramo_actual is None

    @property
    def llego_vivo_a_salida(self):
        return self.en_salida and self.tiene_maquinas_vivas

    @property
    def instante_actual(self):
        return self._instante_actual

    @property
    def posicion(self):
        return self.posicion_en(self._instante_actual)

    @property
    def ruta_actual(self):
        return None if self._ultima_decision is None else self._ultima_decision.ruta

    @property
    def ultima_decision(self):
        return self._ultima_decision

    @property
    def historial_vertices(self):
        return tuple(self._historial_vertices)

    @property
    def historial_corredores(self):
        return tuple(self._historial_corredores)

    @property
    def historial_decisiones(self):
        return tuple(self._historial_decisiones)

    def posicion_en(self, instante):
        """Return the compact formation's 2D coordinates at ``instante``."""
        _validar_numero(instante, "El instante")
        if self._tramo_actual is None:
            vertice = self.gm.vertices[self._vertice_actual]
            return (float(vertice.x), float(vertice.y))

        tramo = self._tramo_actual
        origen = self.gm.vertices[tramo.origen]
        destino = self.gm.vertices[tramo.destino]
        progreso = (instante - tramo.instante_inicio) / tramo.duracion
        progreso = max(0.0, min(1.0, progreso))
        return (
            float(origen.x + progreso * (destino.x - origen.x)),
            float(origen.y + progreso * (destino.y - origen.y)),
        )

    # -- reactive routing & movement -----------------------------------

    def decidir_siguiente_tramo(self, instante, soldados=(), motor_combate=None):
        """Recalculate weights at the current intersection and commit to the first corridor.

        Cannot be called mid-corridor (the convoy never reverses direction mid-edge).
        Returns the DecisionRuta, or None if the convoy is eliminated or at the exit.
        """
        _validar_numero(instante, "El instante")
        instante = float(instante)
        if instante + TOLERANCIA < self._instante_actual:
            raise ValueError("El reloj del convoy no puede retroceder.")
        if self._tramo_actual is not None:
            raise ValueError(
                "El convoy no puede cambiar de dirección durante el recorrido de un corredor."
            )
        if not self.tiene_maquinas_vivas or self.en_salida:
            return None

        decision = seleccionar_ruta_reactiva(
            self.gm,
            self._vertice_actual,
            self.alfa,
            vertice_anterior=self._vertice_anterior,
            motor_combate=motor_combate,
            soldados=soldados,
        )
        corredor = self.gm.corredores[decision.corredor_elegido]
        duracion = float(corredor.tiempo_recorrido)
        self._tramo_actual = TramoConvoy(
            id_corredor=decision.corredor_elegido,
            origen=self._vertice_actual,
            destino=decision.siguiente_vertice,
            instante_inicio=instante,
            instante_llegada=instante + duracion,
            duracion=duracion,
        )
        self._instante_actual = instante
        self._ultima_decision = decision
        self._historial_decisiones.append(decision)

        if self._al_evento is not None:
            camino_txt = " → ".join(map(str, decision.ruta.vertices))
            extra = ""
            if decision.evito_retroceso:
                extra = " (evitó retroceso al vértice anterior)"
            elif decision.retroceso_permitido:
                extra = " (retroceso permitido por falta de alternativa)"
            self._al_evento(
                "convoy_ruta",
                f"Convoy en {self._vertice_actual} elige corredor {decision.corredor_elegido} "
                f"hacia {decision.siguiente_vertice}; ruta {camino_txt} "
                f"(costo {decision.ruta.costo_total:g}){extra}.",
            )
        return decision

    def completar_tramo(self, instante=None):
        """Settle arrival at the destination intersection of the active corridor."""
        if self._tramo_actual is None:
            raise ValueError("El convoy no está recorriendo ningún corredor.")
        tramo = self._tramo_actual
        if instante is not None:
            _validar_numero(instante, "El instante de llegada")
            if abs(instante - tramo.instante_llegada) > TOLERANCIA:
                raise ValueError(
                    f"El tramo termina en t={tramo.instante_llegada:g} s, no en t={instante:g} s."
                )

        self._vertice_anterior = tramo.origen
        self._vertice_actual = tramo.destino
        self._instante_actual = tramo.instante_llegada
        self._tramo_actual = None
        self._historial_vertices.append(self._vertice_actual)
        self._historial_corredores.append(tramo.id_corredor)

        if self._al_evento is not None:
            if self.en_salida:
                self._al_evento(
                    "convoy_salida",
                    f"El convoy llegó a la salida {self._vertice_actual} en t={self._instante_actual:g} s.",
                )
            else:
                self._al_evento(
                    "convoy_interseccion",
                    f"El convoy llegó a la intersección {self._vertice_actual} en t={self._instante_actual:g} s.",
                )
        return self._vertice_actual

    def avanzar_hasta(self, instante, soldados=(), motor_combate=None, *, decidir_al_llegar=True):
        """Advance the convoy continuously up to ``instante``, recalculating at intersections.

        If all machines are already eliminated, the convoy stays frozen at its last
        position. When ``decidir_al_llegar`` is False and the convoy lands exactly on
        an intermediate intersection at ``instante``, it pauses there with
        ``tramo_actual is None`` so a coordinator can run combat before departure.
        """
        _validar_numero(instante, "El instante")
        instante = float(instante)
        if instante + TOLERANCIA < self._instante_actual:
            raise ValueError("El reloj del convoy no puede retroceder.")

        if not self.tiene_maquinas_vivas:
            return self.posicion
        if self.en_salida:
            self._instante_actual = instante
            return self.posicion

        if self._tramo_actual is None:
            self.decidir_siguiente_tramo(self._instante_actual, soldados, motor_combate)

        while (
            self._tramo_actual is not None
            and self._tramo_actual.instante_llegada <= instante + TOLERANCIA
        ):
            t_llegada = self._tramo_actual.instante_llegada
            self.completar_tramo(t_llegada)
            if self.en_salida:
                break
            if t_llegada < instante - TOLERANCIA or decidir_al_llegar:
                self.decidir_siguiente_tramo(t_llegada, soldados, motor_combate)

        self._instante_actual = instante
        return self.posicion

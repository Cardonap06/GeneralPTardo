"""Ground transport service: orders, leg-by-leg travel and arrivals.

The service owns the soldiers and towers it moves, schedules every leg on the
logical clock and records each change in an event log that the UI can show.
It never imports pygame.
"""

from typing import NamedTuple

from algoritmos.dijkstra import ruta_terrestre
from dominio.ge import Puente
from transporte.soldado import Soldado
from transporte.torre import Torre
from transporte.validacion import validar_traslado


class Evento(NamedTuple):
    instante: float
    tipo: str
    detalle: str


class Traslado:
    """A group of one or two soldiers moving along a route with one medium."""

    def __init__(self, id_traslado, ids, medio, origen, destino, ruta):
        self.id_traslado = id_traslado
        self.ids = tuple(ids)
        self.medio = medio
        self.origen = origen
        self.destino = destino
        self.ruta = ruta
        self.indice = 0  # index of the leg being crossed
        self.llegada_tramo = None  # clock time when the current leg ends
        self.activo = True

    @property
    def vertice_actual(self):
        return self.ruta.vertices[self.indice]

    def __repr__(self):
        return f"Traslado({self.id_traslado}, {self.ids}, {self.medio}, {self.origen!r}->{self.destino!r})"


def tiempo_tramo(arista, medio):
    return arista.tiempo_pie if medio == "pie" else arista.tiempo_moto


class Transporte:
    """Moves soldiers between GE positions; towers are limited to three."""

    def __init__(self, ge, reloj, ids_torres):
        self.ge = ge
        self.reloj = reloj
        self.base = next(i for i, p in ge.posiciones.items() if p.tipo == "base")
        for id_torre in ids_torres:
            if id_torre not in ge.posiciones:
                raise ValueError(f"La torre {id_torre!r} no existe en GE.")
        self.torres = {i: Torre(i) for i in ids_torres}
        self.soldados = {}
        self.eventos = []
        self.puentes = None  # set by GestorPuentes
        self._traslados = {}
        self._detenidos = []
        self._siguiente = 1

    # -- state ---------------------------------------------------------

    def agregar_soldado(self, id_soldado, especialidad):
        """Register a purchased soldier; it appears at the base."""
        if id_soldado in self.soldados:
            raise ValueError(f"Ya existe el soldado {id_soldado!r}.")
        self.soldados[id_soldado] = Soldado(id_soldado, especialidad, self.base)

    @property
    def traslados_activos(self):
        return tuple(self._traslados.values())

    @property
    def detenidos(self):
        return tuple(self._detenidos)

    def registrar(self, tipo, detalle):
        self.eventos.append(Evento(self.reloj.ahora, tipo, detalle))

    # -- ordering ------------------------------------------------------

    def ordenar_traslado(self, origen, destino, medio, ids):
        """Validate and start a ground transfer; any failure changes nothing."""
        ids = tuple(ids)
        ruta = validar_traslado(self.ge, self.soldados, self.torres, origen, destino, medio, ids)
        traslado = Traslado(self._siguiente, ids, medio, origen, destino, ruta)
        self._siguiente += 1
        # Everything below was validated, so it cannot fail halfway.
        self._despegar(traslado)
        self.registrar(
            "traslado",
            f"Traslado {traslado.id_traslado} en {_nombre_medio(medio)}: soldados {list(ids)} "
            f"de {origen} a {destino} por {' → '.join(map(str, ruta.vertices))} "
            f"({ruta.costo_total:g} s).",
        )
        return traslado

    def reintentar_detenidos(self):
        """Resume stopped groups after a connectivity change, in order of arrival.

        Each group is validated like a new order; if it still cannot go it stays
        stopped and the reason is logged. Cost: one route search per group.
        """
        for traslado in list(self._detenidos):
            # Drop groups whose soldiers were re-ordered or moved since they stopped.
            vertice = self.soldados[traslado.ids[0]].posicion
            if any(
                self.soldados[i].estado != "detenido" or self.soldados[i].posicion != vertice
                for i in traslado.ids
            ):
                self._detenidos.remove(traslado)
                continue
            try:
                ruta = validar_traslado(
                    self.ge, self.soldados, self.torres, vertice, traslado.destino,
                    traslado.medio, traslado.ids,
                )
            except ValueError as error:
                self.registrar(
                    "reintento",
                    f"Traslado {traslado.id_traslado}: sigue detenido en {vertice}: {error}",
                )
                continue
            self._detenidos.remove(traslado)
            traslado.origen, traslado.ruta, traslado.indice, traslado.activo = vertice, ruta, 0, True
            self._despegar(traslado)
            self.registrar(
                "reanudado",
                f"Traslado {traslado.id_traslado}: la conectividad cambió; reanuda desde {vertice} "
                f"por {' → '.join(map(str, ruta.vertices))} ({ruta.costo_total:g} s).",
            )

    def soltar_detenidos(self, ids):
        """Remove soldiers that received a new order from every stopped group."""
        ids = set(ids)
        for grupo in list(self._detenidos):
            restantes = tuple(i for i in grupo.ids if i not in ids)
            if len(restantes) == len(grupo.ids):
                continue
            if restantes:
                grupo.ids = restantes
            else:
                self._detenidos.remove(grupo)

    def _despegar(self, traslado):
        """Reserve the seats, leave the current position and start moving."""
        self.soltar_detenidos(traslado.ids)
        torre = self.torres.get(traslado.destino)
        for id_soldado in traslado.ids:
            if torre is not None:
                torre.reservar(id_soldado)
            soldado = self.soldados[id_soldado]
            origen = self.torres.get(soldado.posicion)
            if origen is not None and id_soldado in origen.ocupantes:
                origen.salir(id_soldado)
            soldado.iniciar_transito()
        self._traslados[traslado.id_traslado] = traslado
        self._iniciar_tramo(traslado)

    # -- legs ----------------------------------------------------------

    def _iniciar_tramo(self, traslado):
        arista = self.ge.caminos[traslado.ruta.aristas[traslado.indice]]
        if not arista.habilitado:
            # A destroyed bridge never starts a new crossing; callers check first.
            raise RuntimeError(f"Se intentó iniciar un cruce por {arista.id_camino!r}, inhabilitado.")
        llegada = self.reloj.ahora + tiempo_tramo(arista, traslado.medio)
        traslado.llegada_tramo = llegada
        self.reloj.programar(llegada, lambda: self._llegar_a_vertice(traslado))

    def _llegar_a_vertice(self, traslado):
        arista = self.ge.caminos[traslado.ruta.aristas[traslado.indice]]
        traslado.indice += 1
        vertice = traslado.vertice_actual
        if isinstance(arista, Puente) and traslado.medio == "moto" and self.puentes is not None:
            self.puentes.cruce_terminado(arista.id_camino)
        if vertice == traslado.destino:
            self._finalizar(traslado)
            return
        siguiente = self.ge.caminos[traslado.ruta.aristas[traslado.indice]]
        if siguiente.habilitado and tiempo_tramo(siguiente, traslado.medio) is not None:
            self._iniciar_tramo(traslado)
        else:
            self._recalcular(traslado, siguiente.id_camino)

    def _recalcular(self, traslado, id_perdido):
        """Search again from the current vertex after a connection was lost."""
        vertice = traslado.vertice_actual
        nueva = ruta_terrestre(self.ge, vertice, traslado.destino, traslado.medio)
        if nueva is None:
            self._detener(traslado, vertice, id_perdido)
            return
        traslado.ruta = nueva
        traslado.indice = 0
        self.registrar(
            "ruta",
            f"Traslado {traslado.id_traslado}: se perdió la conexión {id_perdido}; "
            f"nueva ruta desde {vertice}: {' → '.join(map(str, nueva.vertices))} "
            f"({nueva.costo_total:g} s).",
        )
        self._iniciar_tramo(traslado)

    def _detener(self, traslado, vertice, id_perdido):
        torre = self.torres.get(traslado.destino)
        for id_soldado in traslado.ids:
            if torre is not None:
                torre.cancelar_reserva(id_soldado)
            self.soldados[id_soldado].detener(vertice)
        del self._traslados[traslado.id_traslado]
        traslado.activo = False
        self._detenidos.append(traslado)
        self.registrar(
            "detenido",
            f"Traslado {traslado.id_traslado}: sin ruta tras perder {id_perdido}; "
            f"soldados {list(traslado.ids)} detenidos en {vertice}.",
        )

    def _finalizar(self, traslado):
        torre = self.torres.get(traslado.destino)
        for id_soldado in traslado.ids:
            soldado = self.soldados[id_soldado]
            if torre is not None:
                torre.ocupar(id_soldado)
                soldado.llegar_a_torre(traslado.destino)
            else:
                soldado.llegar_a_base(traslado.destino)
        del self._traslados[traslado.id_traslado]
        traslado.activo = False
        self.registrar(
            "llegada",
            f"Traslado {traslado.id_traslado}: soldados {list(traslado.ids)} llegaron a {traslado.destino}.",
        )


def _nombre_medio(medio):
    return "moto" if medio == "moto" else "a pie"

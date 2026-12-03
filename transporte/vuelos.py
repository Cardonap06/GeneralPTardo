"""Helicopter operations: authorization, flight, landing and surplus handling."""

from math import dist

from transporte.soldado import BASE, DETENIDO, TORRE

ESTADOS_RECOGIBLES = (BASE, TORRE, DETENIDO)


def _orden_id(identificador):
    return str(identificador), isinstance(identificador, str)


class Vuelo:
    """One helicopter operation: every leg and the final return share it."""

    def __init__(self, id_vuelo, ids, origen, destino, token):
        self.id_vuelo = id_vuelo
        self.pendientes = list(ids)  # onboard, not yet placed
        self.origen = origen
        self.destino = destino  # target of the leg in progress
        self.token = token  # budget reservation
        self.reservas = set()  # soldiers holding a seat at ``destino``
        self.visitadas = set()  # towers already tried in this operation
        self.regreso = False
        self.llegada = None  # clock time when the current leg lands


class ServicioVuelos:
    """Authorizes and runs helicopter flights for a Transporte service."""

    def __init__(self, transporte, helicoptero, presupuesto):
        self.transporte = transporte
        self.helicoptero = helicoptero
        self.presupuesto = presupuesto
        self.vuelo = None
        self._siguiente = 1

    # -- authorization -------------------------------------------------

    def validar_vuelo(self, origen, destino, ids):
        """Check helicopter, pickup and positions. Does not touch the budget or state."""
        t = self.transporte
        self.helicoptero.comprobar_disponible()
        for nombre, vertice in (("origen", origen), ("destino", destino)):
            if type(vertice) not in (str, int) or vertice not in t.ge.posiciones:
                raise ValueError(f"La posición de {nombre} {vertice!r} no existe en GE.")
        if origen == destino:
            raise ValueError("El origen y el destino deben ser distintos.")
        if destino != t.base and destino not in t.torres and t.ge.posiciones[destino].tipo != "helipuerto":
            raise ValueError("El helicóptero aterriza en una torre, un helipuerto o la base.")
        ids = tuple(ids)
        if not ids:
            raise ValueError("Selecciona al menos un soldado.")
        if len(set(ids)) != len(ids):
            raise ValueError("Un soldado no puede repetirse en la misma orden.")
        if len(ids) > self.helicoptero.capacidad:
            raise ValueError(
                f"El helicóptero transporta como máximo {self.helicoptero.capacidad} soldados."
            )
        for id_soldado in ids:
            soldado = t.soldados.get(id_soldado)
            if soldado is None:
                raise ValueError(f"El soldado {id_soldado!r} no existe.")
            if soldado.estado not in ESTADOS_RECOGIBLES:
                raise ValueError(f"El soldado {id_soldado!r} no está disponible: {soldado.estado}.")
            if soldado.posicion != origen:
                raise ValueError(
                    f"El soldado {id_soldado!r} no está en la recogida {origen!r}: "
                    f"está en {soldado.posicion!r}."
                )

    def autorizar_vuelo(self, origen, destino, ids):
        """Authorize a flight atomically.

        Every check runs first; the budget is reserved last among the checks, so
        a rejection leaves helicopter, budget, soldiers and towers untouched.
        """
        ids = tuple(ids)
        self.validar_vuelo(origen, destino, ids)
        token = self.presupuesto.reservar(self.helicoptero.costo)  # may raise: nothing changed yet
        t = self.transporte
        vuelo = Vuelo(self._siguiente, ids, origen, destino, token)
        self._siguiente += 1
        self.helicoptero.iniciar_operacion(origen)
        t.soltar_detenidos(ids)
        for id_soldado in ids:
            soldado = t.soldados[id_soldado]
            torre_origen = t.torres.get(origen)
            if torre_origen is not None and id_soldado in torre_origen.ocupantes:
                torre_origen.salir(id_soldado)
            soldado.iniciar_transito()
        self.vuelo = vuelo
        t.registrar(
            "vuelo",
            f"Vuelo {vuelo.id_vuelo} autorizado: soldados {list(ids)} de {origen} a {destino} "
            f"({self.helicoptero.costo:g} cr reservados, {self.helicoptero.usos_restantes} uso(s) restante(s)).",
        )
        self._volar(vuelo, destino)
        return vuelo

    # -- flight --------------------------------------------------------

    def duracion(self, a, b):
        """Flight time in seconds: Euclidean distance over constant speed."""
        pos = self.transporte.ge.posiciones
        return dist((pos[a].x, pos[a].y), (pos[b].x, pos[b].y)) / self.helicoptero.velocidad

    def _volar(self, vuelo, destino):
        """Hold seats at a tower destination and schedule the landing."""
        t = self.transporte
        desde = self.helicoptero.posicion
        vuelo.destino = destino
        vuelo.reservas = set()
        torre = t.torres.get(destino)
        if torre is not None:
            for id_soldado in vuelo.pendientes[: torre.capacidad_libre]:
                torre.reservar(id_soldado)
                vuelo.reservas.add(id_soldado)
        vuelo.llegada = t.reloj.ahora + self.duracion(desde, destino)
        t.reloj.programar(vuelo.llegada, lambda: self._aterrizar(vuelo))

    def _aterrizar(self, vuelo):
        t = self.transporte
        destino = vuelo.destino
        self.helicoptero.posicion = destino
        torre = t.torres.get(destino)
        colocados = []
        if torre is not None:
            vuelo.visitadas.add(destino)
            for id_soldado in list(vuelo.pendientes):
                if id_soldado not in vuelo.reservas:
                    if torre.capacidad_libre == 0:
                        continue
                    torre.reservar(id_soldado)
                torre.ocupar(id_soldado)
                t.soldados[id_soldado].llegar_a_torre(destino)
                colocados.append(id_soldado)
        else:
            for id_soldado in vuelo.pendientes:
                if destino == t.base:
                    t.soldados[id_soldado].llegar_a_base(destino)
                else:
                    t.soldados[id_soldado].detener(destino)
                colocados.append(id_soldado)
        vuelo.pendientes = [i for i in vuelo.pendientes if i not in colocados]
        vuelo.reservas = set()
        if colocados:
            t.registrar("desembarco", f"Vuelo {vuelo.id_vuelo}: {colocados} desembarcaron en {destino}.")
        if not vuelo.pendientes:
            self._cerrar(vuelo)
            return
        siguiente = self._siguiente_torre(vuelo)
        if siguiente is None:
            vuelo.regreso = True
            siguiente = t.base
            t.registrar(
                "retorno",
                f"Vuelo {vuelo.id_vuelo}: no hay cupo para {vuelo.pendientes}; regresan a la base.",
            )
        else:
            t.registrar(
                "excedente",
                f"Vuelo {vuelo.id_vuelo}: excedente {vuelo.pendientes} se redirige a {siguiente}.",
            )
        self._volar(vuelo, siguiente)

    def _siguiente_torre(self, vuelo):
        """Nearest tower with free capacity, by Euclidean distance from the helicopter.

        Ties go to the lowest ID. Towers already tried in this operation are
        skipped. Free capacity counts reservations, so simultaneous flights
        cannot overbook. O(T) per stop for T towers.
        """
        t = self.transporte
        actual = t.ge.posiciones[self.helicoptero.posicion]
        mejor = None
        for id_torre, torre in t.torres.items():
            if id_torre in vuelo.visitadas or torre.capacidad_libre == 0:
                continue
            posicion = t.ge.posiciones[id_torre]
            clave = (dist((actual.x, actual.y), (posicion.x, posicion.y)), _orden_id(id_torre))
            if mejor is None or clave < mejor[0]:
                mejor = (clave, id_torre)
        return None if mejor is None else mejor[1]

    def _cerrar(self, vuelo):
        self.helicoptero.terminar_operacion()
        self.presupuesto.confirmar(vuelo.token)
        self.vuelo = None
        self.transporte.registrar("vuelo", f"Vuelo {vuelo.id_vuelo} completado.")

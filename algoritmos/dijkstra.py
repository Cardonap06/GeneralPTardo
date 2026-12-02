from math import inf
from numbers import Real
from operator import attrgetter
from typing import NamedTuple


class Ruta(NamedTuple):
    vertices: list[str | int]
    aristas: list[str | int]
    costo_total: Real


def _dijkstra(adyacencia, aristas, origen, destino, costo_arista):
    for nombre, vertice in (("origen", origen), ("destino", destino)):
        if type(vertice) not in (str, int) or vertice not in adyacencia:
            raise ValueError(f"El vértice de {nombre} {vertice!r} no existe.")

    distancias = {origen: 0}
    predecesores = {}
    pendientes = {origen: None}

    while pendientes:
        # Use insertion order to break ties between equal costs.
        actual = min(pendientes, key=distancias.__getitem__)
        del pendientes[actual]
        costo = distancias[actual]
        if actual == destino:
            vertices_ruta = [destino]
            aristas_ruta = []
            while actual != origen:
                actual, id_arista = predecesores[actual]
                vertices_ruta.append(actual)
                aristas_ruta.append(id_arista)
            return Ruta(vertices_ruta[::-1], aristas_ruta[::-1], costo)

        for id_arista in adyacencia[actual]:
            arista = aristas[id_arista]
            if not arista.habilitado:
                continue
            peso = costo_arista(arista)
            if peso is None:
                continue
            if isinstance(peso, bool) or not isinstance(peso, Real) or not 0 <= peso < inf:
                raise ValueError(f"El costo de {id_arista!r} debe ser finito y no negativo.")

            vecino = arista.destino if actual == arista.origen else arista.origen
            nuevo_costo = costo + peso
            if vecino not in distancias or nuevo_costo < distancias[vecino]:
                distancias[vecino] = nuevo_costo
                predecesores[vecino] = (actual, id_arista)
                # Move an improved vertex to the end of the tie order.
                pendientes.pop(vecino, None)
                pendientes[vecino] = None

    return None


def ruta_laberinto(gm, origen, destino, costo_corredor=None):
    """Find a maze route using travel time or a custom corridor cost."""
    if costo_corredor is None:
        costo_corredor = attrgetter("tiempo_recorrido")
    return _dijkstra(gm.adyacencia, gm.corredores, origen, destino, costo_corredor)


def validar_ruta_inicial(gm):
    """Return the fastest route between the configured entrance and exit."""
    entrada, salida = gm.entrada, gm.salida
    if entrada not in gm.vertices or salida not in gm.vertices:
        raise ValueError("Escenario inválido: configura una entrada y una salida válidas en GM.")

    ruta = ruta_laberinto(gm, entrada, salida)
    if ruta is None:
        raise ValueError("Escenario inválido: la entrada y la salida de GM están desconectadas.")
    return ruta


def ruta_terrestre(ge, origen, destino, medio):
    """Find the fastest land route for the requested travel mode."""
    if medio not in ("pie", "moto"):
        raise ValueError("El medio debe ser 'pie' o 'moto'.")
    costo_camino = attrgetter("tiempo_pie" if medio == "pie" else "tiempo_moto")
    return _dijkstra(ge.adyacencia, ge.caminos, origen, destino, costo_camino)

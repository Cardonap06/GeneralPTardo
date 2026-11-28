from math import inf
from numbers import Real
from types import MappingProxyType
from typing import NamedTuple


class Vertice(NamedTuple):
    id_vertice: str | int
    x: Real
    y: Real


class Corredor(NamedTuple):
    id_corredor: str | int
    origen: str | int
    destino: str | int
    longitud: Real
    velocidad: Real
    habilitado: bool

    @property
    def tiempo_recorrido(self):
        return self.longitud / self.velocidad


class GrafoLaberinto:
    def __init__(self):
        self._vertices = {}
        self._corredores = {}
        self._adyacencia = {}
        self._entrada_salida = (None, None)

    @property
    def vertices(self):
        return MappingProxyType(self._vertices)

    @property
    def corredores(self):
        return MappingProxyType(self._corredores)

    @property
    def adyacencia(self):
        # Expose immutable copies of the adjacency lists.
        return {vertice: tuple(vecinos) for vertice, vecinos in self._adyacencia.items()}

    @property
    def entrada(self):
        return self._entrada_salida[0]

    @property
    def salida(self):
        return self._entrada_salida[1]

    def agregar_vertice(self, id_vertice, x, y):
        if type(id_vertice) is not int and not (
            type(id_vertice) is str and id_vertice.strip()
        ):
            raise ValueError("El ID debe ser un entero o un texto no vacío.")
        if id_vertice in self._vertices:
            raise ValueError(f"Ya existe un vértice con el ID {id_vertice!r}.")

        for nombre, valor in (("x", x), ("y", y)):
            if (
                isinstance(valor, bool)
                or not isinstance(valor, Real)
                or not -inf < valor < inf
            ):
                raise ValueError(f"La coordenada {nombre} debe ser un número finito.")

        self._vertices[id_vertice] = Vertice(id_vertice, x, y)
        self._adyacencia[id_vertice] = []

    def definir_entrada_salida(self, entrada, salida):
        for nombre, id_vertice in (("entrada", entrada), ("salida", salida)):
            if type(id_vertice) not in (str, int) or id_vertice not in self._vertices:
                raise ValueError(f"El vértice de {nombre} {id_vertice!r} no existe en GM.")
        if entrada == salida:
            raise ValueError("La entrada y la salida deben ser vértices distintos.")

        self._entrada_salida = (entrada, salida)

    def agregar_corredor(self, id_corredor, origen, destino, longitud, velocidad):
        if type(id_corredor) is not int and not (
            type(id_corredor) is str and id_corredor.strip()
        ):
            raise ValueError("El ID del corredor debe ser un entero o un texto no vacío.")
        if id_corredor in self._corredores:
            raise ValueError(f"Ya existe un corredor con el ID {id_corredor!r}.")

        for nombre, id_vertice in (("origen", origen), ("destino", destino)):
            if type(id_vertice) not in (str, int) or id_vertice not in self._vertices:
                raise ValueError(f"El vértice de {nombre} {id_vertice!r} no existe en GM.")

        for nombre, valor in (("longitud", longitud), ("velocidad", velocidad)):
            if (
                isinstance(valor, bool)
                or not isinstance(valor, Real)
                or not 0 < valor < inf
            ):
                raise ValueError(f"La {nombre} debe ser un número finito mayor que cero.")

        self._corredores[id_corredor] = Corredor(
            id_corredor, origen, destino, longitud, velocidad, habilitado=True
        )
        self._adyacencia[origen].append(id_corredor)
        if origen != destino:
            self._adyacencia[destino].append(id_corredor)

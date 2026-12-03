from math import inf
from numbers import Real
from types import MappingProxyType
from typing import NamedTuple


class Posicion(NamedTuple):
    id_posicion: str | int
    x: Real
    y: Real
    tipo: str
    radio_vigilancia: Real | None = None


class Camino(NamedTuple):
    id_camino: str | int
    origen: str | int
    destino: str | int
    tiempo_pie: Real | None
    tiempo_moto: Real | None
    habilitado: bool


class Puente(NamedTuple):
    id_camino: str | int
    origen: str | int
    destino: str | int
    tiempo_pie: Real | None
    tiempo_moto: Real | None
    habilitado: bool
    resistencia_maxima: int
    resistencia_actual: int


class GrafoElevado:
    def __init__(self):
        self._posiciones = {}
        self._caminos = {}
        self._adyacencia = {}

    @property
    def posiciones(self):
        # Keep writes behind validation.
        return MappingProxyType(self._posiciones)

    @property
    def caminos(self):
        return MappingProxyType(self._caminos)

    @property
    def adyacencia(self):
        # Expose immutable copies of the adjacency lists.
        return {posicion: tuple(caminos) for posicion, caminos in self._adyacencia.items()}

    def agregar_posicion(self, id_posicion, x, y, tipo, *, radio_vigilancia=None):
        if type(id_posicion) is not int and not (
            type(id_posicion) is str and id_posicion.strip()
        ):
            raise ValueError("El ID debe ser un entero o un texto no vacío.")
        if id_posicion in self._posiciones:
            raise ValueError(f"Ya existe una posición con el ID {id_posicion!r}.")

        for nombre, valor in (("x", x), ("y", y)):
            if (
                isinstance(valor, bool)
                or not isinstance(valor, Real)
                or not 0 < valor < inf
            ):
                raise ValueError(
                    f"La coordenada {nombre} debe ser un número finito mayor que cero."
                )

        if tipo not in ("base", "candidato", "transito", "helipuerto"):
            raise ValueError("El tipo debe ser base, candidato, transito o helipuerto.")
        if tipo == "base" and any(pos.tipo == "base" for pos in self._posiciones.values()):
            raise ValueError("Ya existe una base en GE.")

        if radio_vigilancia is not None and (
            isinstance(radio_vigilancia, bool)
            or not isinstance(radio_vigilancia, Real)
            or not 0 <= radio_vigilancia < inf
        ):
            raise ValueError("El radio de vigilancia debe ser finito y no negativo.")

        self._posiciones[id_posicion] = Posicion(id_posicion, x, y, tipo, radio_vigilancia)
        self._adyacencia[id_posicion] = []

    def agregar_camino(self, id_camino, origen, destino, tiempo_pie=None, tiempo_moto=None):
        self._validar_camino(id_camino, origen, destino, tiempo_pie, tiempo_moto)
        self._guardar_camino(
            Camino(id_camino, origen, destino, tiempo_pie, tiempo_moto, habilitado=True)
        )

    def agregar_puente(
        self,
        id_camino,
        origen,
        destino,
        tiempo_pie=None,
        tiempo_moto=None,
        *,
        resistencia_maxima,
        resistencia_actual,
    ):
        self._validar_camino(id_camino, origen, destino, tiempo_pie, tiempo_moto)
        if type(resistencia_maxima) is not int or resistencia_maxima <= 0:
            raise ValueError("La resistencia máxima debe ser un entero positivo.")
        if type(resistencia_actual) is not int or resistencia_actual <= 0:
            raise ValueError("La resistencia actual debe ser un entero positivo.")
        if resistencia_actual > resistencia_maxima:
            raise ValueError("La resistencia actual no puede superar la máxima.")

        self._guardar_camino(
            Puente(
                id_camino,
                origen,
                destino,
                tiempo_pie,
                tiempo_moto,
                habilitado=True,
                resistencia_maxima=resistencia_maxima,
                resistencia_actual=resistencia_actual,
            )
        )

    def establecer_resistencia(self, id_camino, resistencia):
        """Set a bridge's current resistance; it is enabled exactly when it is above zero.

        Zero means destroyed. The edge keeps its identity and data so it can be
        rebuilt later. Validation happens before the edge is replaced.
        """
        puente = self._caminos.get(id_camino)
        if not isinstance(puente, Puente):
            raise ValueError(f"El camino {id_camino!r} no es un puente.")
        if type(resistencia) is not int or not 0 <= resistencia <= puente.resistencia_maxima:
            raise ValueError(
                f"La resistencia debe ser un entero entre 0 y {puente.resistencia_maxima}."
            )
        self._caminos[id_camino] = puente._replace(
            resistencia_actual=resistencia, habilitado=resistencia > 0
        )

    def _validar_camino(self, id_camino, origen, destino, tiempo_pie, tiempo_moto):
        if type(id_camino) is not int and not (
            type(id_camino) is str and id_camino.strip()
        ):
            raise ValueError("El ID del camino debe ser un entero o un texto no vacío.")
        if id_camino in self._caminos:
            raise ValueError(f"Ya existe un camino con el ID {id_camino!r}.")

        for nombre, posicion in (("origen", origen), ("destino", destino)):
            if type(posicion) not in (str, int) or posicion not in self._posiciones:
                raise ValueError(f"La posición de {nombre} {posicion!r} no existe en GE.")

        if tiempo_pie is None and tiempo_moto is None:
            raise ValueError("El camino debe permitir al menos un medio de transporte.")
        for medio, tiempo in (("a pie", tiempo_pie), ("en moto", tiempo_moto)):
            if tiempo is not None and (
                isinstance(tiempo, bool)
                or not isinstance(tiempo, Real)
                or not 0 < tiempo < inf
            ):
                raise ValueError(
                    f"El tiempo {medio} debe ser un número finito mayor que cero."
                )

    def _guardar_camino(self, camino):
        self._caminos[camino.id_camino] = camino
        self._adyacencia[camino.origen].append(camino.id_camino)
        if camino.origen != camino.destino:
            self._adyacencia[camino.destino].append(camino.id_camino)

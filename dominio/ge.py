from math import inf
from numbers import Real
from types import MappingProxyType
from typing import NamedTuple


class Posicion(NamedTuple):
    id_posicion: str | int
    x: Real
    y: Real
    tipo: str


class GrafoElevado:
    def __init__(self):
        self._posiciones = {}

    @property
    def posiciones(self):
        # Keep writes behind validation.
        return MappingProxyType(self._posiciones)

    def agregar_posicion(self, id_posicion, x, y, tipo):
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

        self._posiciones[id_posicion] = Posicion(id_posicion, x, y, tipo)

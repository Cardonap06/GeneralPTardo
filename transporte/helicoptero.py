"""Helicopter entity: capacity, constant speed, fixed cost and limited uses."""

from math import inf
from numbers import Real

CAPACIDAD_HELICOPTERO = 4


class Helicoptero:
    """One helicopter. A full operation (delivery, surplus legs, return) is one use."""

    def __init__(self, velocidad, costo, usos):
        if isinstance(velocidad, bool) or not isinstance(velocidad, Real) or not 0 < velocidad < inf:
            raise ValueError("La velocidad del helicóptero debe ser positiva y finita.")
        if isinstance(costo, bool) or not isinstance(costo, Real) or not 0 <= costo < inf:
            raise ValueError("El costo del helicóptero debe ser finito y no negativo.")
        if type(usos) is not int or usos < 0:
            raise ValueError("Los usos del helicóptero deben ser un entero no negativo.")
        self.capacidad = CAPACIDAD_HELICOPTERO
        self.velocidad = velocidad
        self.costo = costo
        self._usos = usos
        self._en_vuelo = False
        self.posicion = None

    @property
    def usos_restantes(self):
        return self._usos

    @property
    def en_vuelo(self):
        return self._en_vuelo

    @property
    def disponible(self):
        return not self._en_vuelo and self._usos > 0

    def comprobar_disponible(self):
        if self._en_vuelo:
            raise ValueError("El helicóptero está en vuelo.")
        if self._usos == 0:
            raise ValueError("El helicóptero no tiene usos restantes.")

    def iniciar_operacion(self, posicion):
        """Consume one use and mark the helicopter busy at ``posicion``."""
        self.comprobar_disponible()
        self._usos -= 1
        self._en_vuelo = True
        self.posicion = posicion

    def terminar_operacion(self):
        if not self._en_vuelo:
            raise ValueError("El helicóptero no está en una operación.")
        self._en_vuelo = False

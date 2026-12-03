"""Minimal contracts with the clock and budget modules owned by the team.

The transport code only depends on the three methods of each port. The simple
implementations below let it run and be tested alone until the shared clock and
budget are integrated.
"""

from heapq import heappop, heappush
from itertools import count
from math import inf
from numbers import Real


class RelojSimple:
    """Logical clock in seconds with a deterministic event queue.

    Events fire in (time, insertion order). ``programar`` and ``paso`` are
    O(log n); ``avanzar_hasta`` is O(k log n) for k fired events.
    """

    def __init__(self):
        self._ahora = 0
        self._cola = []
        self._orden = count()

    @property
    def ahora(self):
        return self._ahora

    @property
    def pendientes(self):
        return len(self._cola)

    @property
    def proximo(self):
        """Time of the next event, or None if the queue is empty."""
        return self._cola[0][0] if self._cola else None

    def programar(self, instante, accion):
        if isinstance(instante, bool) or not isinstance(instante, Real) or not self._ahora <= instante < inf:
            raise ValueError("El instante debe ser finito y no anterior al reloj.")
        heappush(self._cola, (instante, next(self._orden), accion))

    def paso(self):
        """Fire the next event and return True, or return False if none is left."""
        if not self._cola:
            return False
        instante, _, accion = heappop(self._cola)
        self._ahora = instante
        accion()
        return True

    def avanzar_hasta(self, instante):
        """Fire every event up to and including ``instante``, then set the time."""
        if instante < self._ahora:
            raise ValueError("El reloj no puede retroceder.")
        while self._cola and self._cola[0][0] <= instante:
            self.paso()
        self._ahora = instante


class PresupuestoSimple:
    """Budget with available and reserved balances; never goes negative."""

    def __init__(self, inicial):
        if isinstance(inicial, bool) or not isinstance(inicial, Real) or not 0 <= inicial < inf:
            raise ValueError("El presupuesto inicial debe ser finito y no negativo.")
        self._disponible = inicial
        self._reservado = {}
        self._orden = count(1)

    @property
    def disponible(self):
        return self._disponible

    @property
    def reservado(self):
        return sum(self._reservado.values())

    def reservar(self, monto):
        if isinstance(monto, bool) or not isinstance(monto, Real) or not 0 <= monto < inf:
            raise ValueError("El monto debe ser finito y no negativo.")
        if monto > self._disponible:
            raise ValueError(
                f"Presupuesto insuficiente: se requieren {monto:g} y hay {self._disponible:g}."
            )
        token = next(self._orden)
        self._disponible -= monto
        self._reservado[token] = monto
        return token

    def confirmar(self, token):
        if token not in self._reservado:
            raise ValueError("La reserva de presupuesto no existe.")
        del self._reservado[token]

    def liberar(self, token):
        if token not in self._reservado:
            raise ValueError("La reserva de presupuesto no existe.")
        self._disponible += self._reservado.pop(token)

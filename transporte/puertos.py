"""Contracts for services owned by other team members.

The transport module only depends on these protocols. Budget and clock are
implemented by Companero 2; tests use in-memory doubles.
"""

from typing import Any, Callable, Protocol


class Presupuesto(Protocol):
    """Budget with available and reserved funds. Never goes negative."""

    def reserve(self, monto) -> bool:
        """Move funds from available to reserved. Return False if not enough."""

    def commit(self, monto) -> None:
        """Spend previously reserved funds."""

    def release(self, monto) -> None:
        """Return previously reserved funds to available."""


class Planificador(Protocol):
    """Logical clock (seconds) with an event queue."""

    def ahora(self) -> float:
        """Current logical time in seconds."""

    def programar(self, instante: float, evento: Callable[[], Any]) -> None:
        """Run `evento` when the clock reaches `instante`."""

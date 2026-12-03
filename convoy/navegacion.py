"""Reactive convoy routing over GM using the shared Dijkstra implementation.

Implements Section 6 navigation rules:
- At every intersection, recalculate corridor weights w(e) = t(e) + alfa * P(e).
- Find the minimum-cost path to GM's exit using ``algoritmos.dijkstra.ruta_laberinto``.
- If the optimal route's first step returns to the immediately previous vertex,
  check whether an alternative simple route exists whose first move goes to a
  different vertex; use the cheapest such alternative if available, otherwise
  allow backtracking.
"""

from types import MappingProxyType
from typing import NamedTuple

from algoritmos.dijkstra import Ruta, ruta_laberinto
from combate.especialidades import _validar_numero
from convoy.peligro import EvaluacionCorredor, evaluar_corredores


class DecisionRuta(NamedTuple):
    """Result of one intersection routing decision for the convoy."""

    ruta: Ruta
    ruta_optima: Ruta
    corredor_elegido: str | int
    siguiente_vertice: str | int
    evito_retroceso: bool
    retroceso_permitido: bool
    evaluaciones: MappingProxyType


def seleccionar_ruta_reactiva(
    gm,
    vertice_actual,
    alfa,
    *,
    vertice_anterior=None,
    motor_combate=None,
    soldados=(),
):
    """Select the next route from ``vertice_actual`` to ``gm.salida``.

    Uses the shared ``ruta_laberinto`` algorithm with danger-penalized weights.
    To check non-backtracking alternatives without dead-end bouncing, direct
    corridors between ``vertice_actual`` and ``vertice_anterior`` are omitted
    in a second ``ruta_laberinto`` call (returning None for their cost). Because
    Dijkstra only explores simple paths starting at ``vertice_actual``, it never
    revisits ``vertice_actual`` and finds the minimum-cost alternative whose
    first move avoids ``vertice_anterior`` if one exists.

    Cost: O(E * S + V^2) (two calls to shared Dijkstra in the backtracking case).
    """
    _validar_numero(alfa, "El coeficiente alfa")
    if type(vertice_actual) not in (str, int) or vertice_actual not in gm.vertices:
        raise ValueError(f"El vértice actual {vertice_actual!r} no existe en GM.")
    if gm.salida not in gm.vertices:
        raise ValueError("El laberinto GM no tiene una salida válida configurada.")
    if vertice_actual == gm.salida:
        raise ValueError("El convoy ya se encuentra en la salida del laberinto.")
    if vertice_anterior is not None and (
        type(vertice_anterior) not in (str, int) or vertice_anterior not in gm.vertices
    ):
        raise ValueError(f"El vértice anterior {vertice_anterior!r} no existe en GM.")

    evaluaciones = evaluar_corredores(
        gm, alfa, motor_combate=motor_combate, soldados=soldados
    )

    def costo_corredor(arista):
        return evaluaciones[arista.id_corredor].peso

    ruta_optima = ruta_laberinto(gm, vertice_actual, gm.salida, costo_corredor=costo_corredor)
    if ruta_optima is None:
        raise ValueError(
            f"No existe una ruta disponible desde {vertice_actual!r} hasta la salida {gm.salida!r}."
        )

    evito_retroceso = False
    retroceso_permitido = False
    ruta_elegida = ruta_optima

    if vertice_anterior is not None and ruta_optima.vertices[1] == vertice_anterior:
        par_prohibido = {vertice_actual, vertice_anterior}

        def costo_sin_retroceso(arista):
            if {arista.origen, arista.destino} == par_prohibido:
                return None
            return evaluaciones[arista.id_corredor].peso

        alternativa = ruta_laberinto(
            gm, vertice_actual, gm.salida, costo_corredor=costo_sin_retroceso
        )
        if alternativa is not None:
            ruta_elegida = alternativa
            evito_retroceso = True
        else:
            retroceso_permitido = True

    return DecisionRuta(
        ruta=ruta_elegida,
        ruta_optima=ruta_optima,
        corredor_elegido=ruta_elegida.aristas[0],
        siguiente_vertice=ruta_elegida.vertices[1],
        evito_retroceso=evito_retroceso,
        retroceso_permitido=retroceso_permitido,
        evaluaciones=MappingProxyType(evaluaciones),
    )

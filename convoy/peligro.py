"""Corridor danger estimation and weighted traversal cost for the enemy convoy.

Implements the Section 6 formulas:
    D(q) = sum(d_s * f_s) for every active tower-stationed soldier reaching q
    D_prom(e) = (D(start) + D(midpoint) + D(end)) / 3
    P(e) = D_prom(e) * t(e)
    w(e) = t(e) + alfa * P(e)

Artillery damage rate counts once per soldier in D(q), matching the specification.
"""

from typing import NamedTuple

from combate.especialidades import _validar_numero


class EvaluacionCorredor(NamedTuple):
    """Breakdown of travel time, estimated danger and final routing weight for a corridor."""

    id_corredor: str | int
    tiempo: float
    tasa_inicio: float
    tasa_medio: float
    tasa_final: float
    peligro_promedio: float
    dano_potencial: float
    peso: float


def evaluar_corredor(gm, id_corredor, alfa, *, motor_combate=None, soldados=()):
    """Evaluate travel time, danger P(e) and routing weight w(e) for one GM corridor.

    Evaluates start, midpoint and end coordinates of the corridor. When
    ``motor_combate`` is None or ``soldados`` is empty, danger is zero and
    ``w(e) == t(e)``. Cost: O(S) for S active soldiers.
    """
    _validar_numero(alfa, "El coeficiente alfa")
    if id_corredor not in gm.corredores:
        raise ValueError(f"El corredor {id_corredor!r} no existe en GM.")

    corredor = gm.corredores[id_corredor]
    origen = gm.vertices[corredor.origen]
    destino = gm.vertices[corredor.destino]
    p_inicio = (origen.x, origen.y)
    p_medio = ((origen.x + destino.x) / 2.0, (origen.y + destino.y) / 2.0)
    p_final = (destino.x, destino.y)

    if motor_combate is None or not soldados:
        tasa_inicio = tasa_medio = tasa_final = 0.0
    else:
        tasa_inicio = motor_combate.tasa_dano_en_punto(soldados, p_inicio)
        tasa_medio = motor_combate.tasa_dano_en_punto(soldados, p_medio)
        tasa_final = motor_combate.tasa_dano_en_punto(soldados, p_final)

    tiempo = float(corredor.tiempo_recorrido)
    peligro_promedio = (tasa_inicio + tasa_medio + tasa_final) / 3.0
    dano_potencial = peligro_promedio * tiempo
    peso = tiempo + alfa * dano_potencial

    return EvaluacionCorredor(
        id_corredor=id_corredor,
        tiempo=tiempo,
        tasa_inicio=tasa_inicio,
        tasa_medio=tasa_medio,
        tasa_final=tasa_final,
        peligro_promedio=peligro_promedio,
        dano_potencial=dano_potencial,
        peso=peso,
    )


def evaluar_corredores(gm, alfa, *, motor_combate=None, soldados=()):
    """Evaluate all corridors of GM under the current active defenses.

    Cost: O(E * S) for E corridors and S soldiers.
    """
    _validar_numero(alfa, "El coeficiente alfa")
    return {
        id_corredor: evaluar_corredor(
            gm, id_corredor, alfa, motor_combate=motor_combate, soldados=soldados
        )
        for id_corredor in gm.corredores
    }

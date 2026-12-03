"""Read-only consistency checks for combat state and attack history."""

from collections.abc import Mapping

from combate.especialidades import TOLERANCIA, obtener_especificacion


def verificar_invariantes_combate(motor, maquinas):
    """Return a list of violated combat rules (empty when fully consistent).

    Checks:
    1. Every machine's resistance is within [0, resistencia_maxima] and agrees with viva/eliminada.
    2. Living machines have not emitted rewards; eliminated machines match reward tracking.
    3. No recorded attack targeted an already-eliminated machine.
    4. No machine ID received more than one elimination reward across the history.
    5. Consecutive attacks by the same soldier respect its specialty period (1 / frequency).
    6. Every recorded attack originated from a selected tower of the engine.
    """
    fallos = []
    lista = list(maquinas.values()) if isinstance(maquinas, Mapping) else list(maquinas)

    for maquina in lista:
        if not 0 <= maquina.resistencia_actual <= maquina.resistencia_maxima:
            fallos.append(
                f"La máquina {maquina.id_maquina!r} tiene resistencia fuera de rango "
                f"({maquina.resistencia_actual})."
            )
        if maquina.viva != (maquina.resistencia_actual > 0):
            fallos.append(f"La máquina {maquina.id_maquina!r} tiene estado viva incoherente.")
        if maquina.eliminada != (maquina.resistencia_actual == 0):
            fallos.append(f"La máquina {maquina.id_maquina!r} tiene estado eliminada incoherente.")
        if maquina.viva and maquina.recompensa_entregada:
            fallos.append(
                f"La máquina viva {maquina.id_maquina!r} aparece con recompensa entregada."
            )
        if maquina.eliminada and not maquina.recompensa_entregada:
            fallos.append(
                f"La máquina eliminada {maquina.id_maquina!r} no marcó su recompensa."
            )

    ultimo_por_soldado = {}
    recompensadas = set()
    for ataque in motor.historial:
        spec = obtener_especificacion(ataque.especialidad)
        if ataque.id_torre not in motor.torres:
            fallos.append(
                f"El ataque del soldado {ataque.id_soldado!r} salió de {ataque.id_torre!r}, "
                "que no es una torre seleccionada."
            )
        if not ataque.impactos:
            fallos.append(f"El ataque del soldado {ataque.id_soldado!r} no registró impactos.")
        if not spec.ataque_area and len(ataque.impactos) > 1:
            fallos.append(
                f"El soldado {ataque.id_soldado!r} ({ataque.especialidad}) impactó múltiples objetivos."
            )

        anterior = ultimo_por_soldado.get(ataque.id_soldado)
        if anterior is not None and ataque.instante - anterior + TOLERANCIA < spec.periodo:
            fallos.append(
                f"El soldado {ataque.id_soldado!r} ({ataque.especialidad}) violó su frecuencia "
                f"entre t={anterior:g} y t={ataque.instante:g}."
            )
        ultimo_por_soldado[ataque.id_soldado] = ataque.instante

        for impacto in ataque.impactos:
            if impacto.resistencia_anterior <= 0:
                fallos.append(
                    f"La máquina {impacto.id_maquina!r} recibió daño estando ya eliminada."
                )
            if impacto.recompensa > 0:
                if impacto.id_maquina in recompensadas:
                    fallos.append(
                        f"La máquina {impacto.id_maquina!r} generó recompensa más de una vez."
                    )
                recompensadas.add(impacto.id_maquina)

    return fallos

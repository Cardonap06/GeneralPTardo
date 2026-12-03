"""Read-only consistency checks for the enemy convoy state."""

from combate.especialidades import TOLERANCIA


def verificar_invariantes_convoy(convoy):
    """Return a list of violated convoy rules (empty when fully consistent).

    Checks:
    1. Current and previous vertices exist in GM.
    2. Active corridor traversal matches an enabled GM corridor and valid time bounds.
    3. Every historical step followed a real GM corridor (no teleporting across non-adjacent vertices).
    4. Exit state never coexists with an active corridor traversal.
    5. Every machine has valid resistance and consistent alive/eliminated flags.
    """
    fallos = []
    gm = convoy.gm

    if convoy.vertice_actual not in gm.vertices:
        fallos.append(f"El vértice actual {convoy.vertice_actual!r} no existe en GM.")
    if convoy.vertice_anterior is not None and convoy.vertice_anterior not in gm.vertices:
        fallos.append(f"El vértice anterior {convoy.vertice_anterior!r} no existe en GM.")

    tramo = convoy.tramo_actual
    if tramo is not None:
        if tramo.id_corredor not in gm.corredores:
            fallos.append(f"El tramo activo usa un corredor inexistente {tramo.id_corredor!r}.")
        else:
            corredor = gm.corredores[tramo.id_corredor]
            if {tramo.origen, tramo.destino} != {corredor.origen, corredor.destino}:
                fallos.append(
                    f"El tramo activo {tramo.id_corredor!r} no coincide con los extremos del corredor."
                )
        if tramo.origen != convoy.vertice_actual:
            fallos.append("El origen del tramo activo no coincide con vertice_actual.")
        if tramo.instante_inicio > convoy.instante_actual + TOLERANCIA:
            fallos.append("El instante actual del convoy es anterior al inicio del tramo.")
        if convoy.instante_actual > tramo.instante_llegada + TOLERANCIA:
            fallos.append("El instante actual del convoy supera la llegada del tramo sin completarlo.")

    if convoy.en_salida and tramo is not None:
        fallos.append("El convoy figura en la salida con un tramo aún activo.")

    vertices = convoy.historial_vertices
    corredores = convoy.historial_corredores
    if len(vertices) != len(corredores) + 1:
        fallos.append("El historial de vértices y corredores tiene longitudes incoherentes.")
    else:
        for i, id_corredor in enumerate(corredores):
            corredor = gm.corredores.get(id_corredor)
            if corredor is None:
                fallos.append(f"El corredor histórico {id_corredor!r} no existe en GM.")
            elif {vertices[i], vertices[i + 1]} != {corredor.origen, corredor.destino}:
                fallos.append(
                    f"Salto inválido entre {vertices[i]!r} y {vertices[i + 1]!r} "
                    f"por corredor {id_corredor!r}."
                )

    for maquina in convoy.maquinas.values():
        if not 0 <= maquina.resistencia_actual <= maquina.resistencia_maxima:
            fallos.append(f"La máquina {maquina.id_maquina!r} tiene resistencia fuera de rango.")
        if maquina.viva != (maquina.resistencia_actual > 0):
            fallos.append(f"La máquina {maquina.id_maquina!r} tiene estado viva incoherente.")

    return fallos

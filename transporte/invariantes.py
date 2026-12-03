"""Consistency checks for the transport state; they only read, never fix."""

from dominio.ge import Puente
from transporte.soldado import TORRE, TRANSITO
from transporte.torre import CAPACIDAD_MAXIMA


def verificar_invariantes(transporte, presupuesto=None):
    """Return a list of violated rules (empty when the state is consistent).

    Cost: O(S + T + E) for S soldiers, T towers and E edges.
    """
    fallos = []
    ocupa = {}
    for id_torre, torre in transporte.torres.items():
        if torre.capacidad_usada > CAPACIDAD_MAXIMA:
            fallos.append(f"La torre {id_torre!r} supera {CAPACIDAD_MAXIMA} soldados.")
        if torre.ocupantes & torre.reservas:
            fallos.append(f"La torre {id_torre!r} cuenta a alguien como ocupante y reserva.")
        for id_soldado in torre.ocupantes:
            ocupa.setdefault(id_soldado, []).append(id_torre)

    for id_soldado, soldado in transporte.soldados.items():
        if (soldado.estado == TRANSITO) != (soldado.posicion is None):
            fallos.append(f"El soldado {id_soldado!r} tiene estado y posición incoherentes.")
        sitios = ocupa.get(id_soldado, [])
        if len(sitios) > 1:
            fallos.append(f"El soldado {id_soldado!r} ocupa varias torres: {sitios}.")
        if soldado.estado == TORRE and sitios != [soldado.posicion]:
            fallos.append(f"El soldado {id_soldado!r} está en la torre {soldado.posicion!r} sin ocuparla.")
        if soldado.estado != TORRE and sitios:
            fallos.append(f"El soldado {id_soldado!r} ocupa {sitios} sin estar en una torre.")

    for traslado in transporte.traslados_activos:
        for id_soldado in traslado.ids:
            if transporte.soldados[id_soldado].estado != TRANSITO:
                fallos.append(f"El soldado {id_soldado!r} del traslado {traslado.id_traslado} no está en tránsito.")

    for id_camino, camino in transporte.ge.caminos.items():
        if isinstance(camino, Puente):
            if not 0 <= camino.resistencia_actual <= camino.resistencia_maxima:
                fallos.append(f"El puente {id_camino!r} tiene resistencia fuera de rango.")
            if camino.habilitado != (camino.resistencia_actual > 0):
                fallos.append(f"El puente {id_camino!r} no coincide entre estado y resistencia.")

    if presupuesto is not None and (presupuesto.disponible < 0 or presupuesto.reservado < 0):
        fallos.append("El presupuesto quedó negativo.")
    return fallos

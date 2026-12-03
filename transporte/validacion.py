"""Validation of ground transfer requests. Nothing here mutates state."""

from algoritmos.dijkstra import ruta_terrestre
from transporte.soldado import BASE, DETENIDO, TORRE

CAPACIDAD_MEDIO = {"pie": 1, "moto": 2}


def validar_traslado(ge, soldados, torres, origen, destino, medio, ids):
    """Check a ground transfer request and return its route.

    Raises ValueError with the exact reason on the first failed check. The
    route search is O(E log V); the remaining checks are O(len(ids)).
    """
    if medio not in CAPACIDAD_MEDIO:
        raise ValueError("El medio debe ser 'pie' o 'moto'.")
    for nombre, vertice in (("origen", origen), ("destino", destino)):
        if type(vertice) not in (str, int) or vertice not in ge.posiciones:
            raise ValueError(f"La posición de {nombre} {vertice!r} no existe en GE.")
    if origen == destino:
        raise ValueError("El origen y el destino deben ser distintos.")

    ids = tuple(ids)
    if not ids:
        raise ValueError("Selecciona al menos un soldado.")
    if len(set(ids)) != len(ids):
        raise ValueError("Un soldado no puede repetirse en la misma orden.")
    maximo = CAPACIDAD_MEDIO[medio]
    if len(ids) > maximo:
        raise ValueError(f"A pie viaja 1 soldado y en moto hasta 2; se pidieron {len(ids)}."
                         if medio == "moto" else "A pie se traslada un soldado por operación.")

    for id_soldado in ids:
        soldado = soldados.get(id_soldado)
        if soldado is None:
            raise ValueError(f"El soldado {id_soldado!r} no existe.")
        if soldado.estado not in (BASE, TORRE, DETENIDO):
            raise ValueError(f"El soldado {id_soldado!r} no está disponible: {soldado.estado}.")
        if soldado.posicion != origen:
            raise ValueError(
                f"El soldado {id_soldado!r} está en {soldado.posicion!r}, no en {origen!r}."
            )

    torre = torres.get(destino)
    if torre is not None and torre.capacidad_libre < len(ids):
        raise ValueError(
            f"La torre {destino!r} tiene {torre.capacidad_libre} cupo(s) libre(s) "
            f"y se necesitan {len(ids)}."
        )
    if torre is None and destino != _base(ge):
        raise ValueError("Los traslados terrestres terminan en una torre o en la base.")

    ruta = ruta_terrestre(ge, origen, destino, medio)
    if ruta is None:
        raise ValueError(f"No hay ruta habilitada {'a pie' if medio == 'pie' else 'en moto'} "
                         f"de {origen!r} a {destino!r}.")
    return ruta


def _base(ge):
    return next(i for i, p in ge.posiciones.items() if p.tipo == "base")

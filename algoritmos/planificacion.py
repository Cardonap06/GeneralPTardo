from math import hypot, inf
from numbers import Real
from typing import NamedTuple


class PlanDefensa(NamedTuple):
    vertices_te: tuple[str | int, ...]
    aristas_te: tuple[str | int, ...]
    torres: tuple[str | int, ...]
    corredores_vigilados: tuple[str | int, ...]
    longitud_total: Real


def _orden_id(identificador):
    # Put integers first when their text matches a string ID.
    return str(identificador), isinstance(identificador, str)


def _tiempos_desde_base(adyacencia, base):
    tiempos = {base: 0}
    pendientes = [base]
    while pendientes:
        actual = pendientes.pop()
        for vecino, peso in adyacencia[actual]:
            if vecino not in tiempos:
                tiempos[vecino] = tiempos[actual] + peso
                pendientes.append(vecino)
    return tiempos


def _kruskal(ge, posiciones, base):
    caminables = [
        camino for camino in ge.caminos.values()
        if camino.habilitado and camino.tiempo_pie is not None
    ]
    adyacencia = {vertice: [] for vertice in posiciones}
    for camino in caminables:
        adyacencia[camino.origen].append((camino.destino, camino.tiempo_pie))
        adyacencia[camino.destino].append((camino.origen, camino.tiempo_pie))

    componente = _tiempos_desde_base(adyacencia, base).keys()
    padres = {vertice: vertice for vertice in componente}
    arbol = {vertice: [] for vertice in componente}
    elegidas = []

    def raiz(vertice):
        while vertice != padres[vertice]:
            padres[vertice] = padres[padres[vertice]]
            vertice = padres[vertice]
        return vertice

    aristas = (camino for camino in caminables if camino.origen in componente)
    for camino in sorted(aristas, key=lambda arista: (arista.tiempo_pie, _orden_id(arista.id_camino))):
        origen, destino = camino.origen, camino.destino
        raiz_origen, raiz_destino = raiz(origen), raiz(destino)
        if raiz_origen != raiz_destino:
            padres[raiz_destino] = raiz_origen
            elegidas.append(camino.id_camino)
            arbol[origen].append((destino, camino.tiempo_pie))
            arbol[destino].append((origen, camino.tiempo_pie))
    return arbol, elegidas


def planificar_defensa(ge, gm, k, d0, *, registrar_torre=None):
    """Build the walking tree and optionally report each tower's selection score."""
    if type(k) is not int or k <= 0:
        raise ValueError("k debe ser un entero positivo.")
    if isinstance(d0, bool) or not isinstance(d0, Real) or not 0 < d0 < inf:
        raise ValueError("d0 debe ser finito y positivo.")

    posiciones = ge.posiciones
    bases = [pos.id_posicion for pos in posiciones.values() if pos.tipo == "base"]
    if len(bases) != 1:
        raise ValueError("GE debe tener exactamente una base.")
    base = bases[0]
    arbol, aristas = _kruskal(ge, posiciones, base)
    tiempos = _tiempos_desde_base(arbol, base)

    vertices_gm = gm.vertices
    corredores = gm.corredores
    puntos_medios = {}
    for identificador, corredor in corredores.items():
        origen, destino = vertices_gm[corredor.origen], vertices_gm[corredor.destino]
        puntos_medios[identificador] = (
            origen.x / 2 + destino.x / 2,
            origen.y / 2 + destino.y / 2,
        )

    cobertura = {}
    for identificador in tiempos:
        posicion = posiciones[identificador]
        if posicion.tipo != "candidato":
            continue
        radio = posicion.radio_vigilancia
        if isinstance(radio, bool) or not isinstance(radio, Real) or not 0 <= radio < inf:
            raise ValueError(f"La candidata {identificador!r} requiere un radio finito y no negativo.")
        cobertura[identificador] = [
            corredor for corredor, (x, y) in puntos_medios.items()
            if hypot(posicion.x - x, posicion.y - y) <= radio
        ]

    torres = []
    cubiertos = set()
    while len(torres) < k and cobertura:
        puntajes = {
            candidata: sum(corredores[c].longitud for c in ids if c not in cubiertos)
            / (1 + tiempos[candidata] / d0)
            for candidata, ids in cobertura.items()
        }
        elegida = min(puntajes, key=lambda c: (-puntajes[c], tiempos[c], _orden_id(c)))
        if puntajes[elegida] <= 0:
            break
        if registrar_torre is not None:
            longitud_nueva = sum(corredores[c].longitud for c in cobertura[elegida] if c not in cubiertos)
            registrar_torre(elegida, longitud_nueva, tiempos[elegida], puntajes[elegida])
        torres.append(elegida)
        cubiertos.update(cobertura.pop(elegida))

    vigilados = tuple(sorted(cubiertos, key=_orden_id))
    return PlanDefensa(
        tuple(sorted(arbol, key=_orden_id)),
        tuple(aristas),
        tuple(torres),
        vigilados,
        sum(corredores[c].longitud for c in vigilados),
    )

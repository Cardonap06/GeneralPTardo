from dominio.ge import GrafoElevado
from transporte.soldado import Soldado
from transporte.torre import Torre


def grafo_basico():
    """B -c1- T1 -puente- T2, plus a slow detour B -c3- T2 (foot only)."""
    ge = GrafoElevado()
    ge.agregar_posicion("B", 1, 1, "base")
    ge.agregar_posicion("T1", 2, 1, "candidato", radio_vigilancia=1)
    ge.agregar_posicion("T2", 4, 1, "candidato", radio_vigilancia=1)
    ge.agregar_posicion("H", 8, 5, "helipuerto")
    ge.agregar_camino("c1", "B", "T1", 4, 2)
    ge.agregar_puente("p1", "T1", "T2", 6, 3, resistencia_maxima=2, resistencia_actual=2)
    ge.agregar_camino("c3", "B", "T2", 30, None)
    return ge


def soldados(n):
    return {i: Soldado(i, "infanteria", "B") for i in range(1, n + 1)}


def torres(*ids):
    return {i: Torre(i) for i in ids}

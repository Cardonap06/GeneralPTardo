"""Helpers that build random transport scenarios for the consistency tests."""

import random

from dominio.ge import GrafoElevado
from transporte.helicoptero import Helicoptero
from transporte.puentes import GestorPuentes
from transporte.puertos import PresupuestoSimple, RelojSimple
from transporte.servicio import Transporte
from transporte.vuelos import ServicioVuelos


def construir(semilla):
    rng = random.Random(semilla)
    ge = GrafoElevado()
    n = rng.randint(4, 7)
    ge.agregar_posicion(0, 1, 1, "base")
    for i in range(1, n):
        tipo = "helipuerto" if i == n - 1 else "candidato"
        ge.agregar_posicion(i, rng.randint(1, 20), rng.randint(1, 20), tipo, radio_vigilancia=1)
    for k in range(rng.randint(n, 2 * n)):
        a, b = rng.sample(range(n), 2)
        pie, moto = rng.choice((None, rng.randint(1, 6))), rng.randint(1, 6)
        if rng.random() < 0.4:
            ge.agregar_puente(f"p{k}", a, b, pie, moto, resistencia_maxima=2, resistencia_actual=rng.randint(1, 2))
        else:
            ge.agregar_camino(f"c{k}", a, b, pie, moto)
    torres = [i for i in range(1, n - 1)]
    reloj = RelojSimple()
    t = Transporte(ge, reloj, torres)
    GestorPuentes(t, rng.randint(2, 8), rng.randint(1, 2))
    for i in range(1, rng.randint(5, 9)):
        t.agregar_soldado(i, "infanteria")
    presupuesto = PresupuestoSimple(600)
    vuelos = ServicioVuelos(t, Helicoptero(rng.randint(2, 6), 100, 3), presupuesto)
    return rng, t, vuelos, presupuesto


def accion_aleatoria(rng, t, vuelos):
    """Try one random order; rejected orders are legal and simply change nothing."""
    posiciones = list(t.ge.posiciones)
    ids = rng.sample(sorted(t.soldados), rng.randint(1, 3))
    try:
        eleccion = rng.random()
        if eleccion < 0.5:
            t.ordenar_traslado(rng.choice(posiciones), rng.choice(posiciones), rng.choice(("pie", "moto")), ids[:2])
        elif eleccion < 0.7:
            vuelos.autorizar_vuelo(rng.choice(posiciones), rng.choice(posiciones), ids)
        else:
            puentes = [i for i, c in t.ge.caminos.items() if hasattr(c, "resistencia_maxima")]
            if puentes:
                t.puentes.solicitar_reconstruccion(rng.choice(puentes))
    except ValueError:
        pass


def ejecutar(semilla, pasos=40, despues_de_cada_evento=None):
    """Run a scripted random scenario one event at a time; return the service."""
    rng, t, vuelos, presupuesto = construir(semilla)

    def correr_hasta(limite):
        while t.reloj.pendientes and t.reloj._cola[0][0] <= limite:
            t.reloj.paso()
            if despues_de_cada_evento:
                despues_de_cada_evento(t, presupuesto)
        t.reloj.avanzar_hasta(limite)

    for _ in range(pasos):
        accion_aleatoria(rng, t, vuelos)
        if despues_de_cada_evento:
            despues_de_cada_evento(t, presupuesto)
        correr_hasta(t.reloj.ahora + rng.randint(0, 3))
    correr_hasta(t.reloj.ahora + 10_000)
    return t

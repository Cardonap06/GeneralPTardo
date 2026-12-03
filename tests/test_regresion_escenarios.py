"""Run each shipped scenario end to end through the transport session."""

from pathlib import Path

import pytest

from dominio.ge import Puente
from escenarios.carga import cargar_escenario
from transporte.invariantes import verificar_invariantes
from transporte.sesion import Sesion

ESCENARIOS = sorted(Path("escenarios").glob("*.json"))


def _revisar(s):
    fallos = verificar_invariantes(s.transporte, s.presupuesto)
    assert not fallos, fallos


@pytest.mark.parametrize("ruta", ESCENARIOS, ids=lambda p: p.stem)
def test_escenario_completo_con_traslados_vuelo_y_puente(ruta):
    s = Sesion(cargar_escenario(ruta))
    t, base = s.transporte, s.transporte.base
    torres = list(s.escenario.plan_defensivo.torres)
    personal = s.puentes.personal

    for _ in range(personal + 3):
        s.comprar_soldado("infanteria")
    ids = sorted(t.soldados)

    # A flight with the first soldier, and ground trips for two others.
    s.vuelos.autorizar_vuelo(base, torres[0], [ids[0]])
    for id_soldado in ids[1:3]:
        for destino in torres:
            try:
                t.ordenar_traslado(base, destino, "pie", [id_soldado])
                break
            except ValueError:
                continue
    s.avanzar(200)
    _revisar(s)
    assert t.soldados[ids[0]].posicion == torres[0]

    # Wear every bridge down, rebuild one with workers from the base, and check it recovers.
    puentes = [k for k, c in s.ge.caminos.items() if isinstance(c, Puente)]
    assert puentes, "the scenario should define at least one bridge"
    objetivo = puentes[0]
    for _ in range(s.ge.caminos[objetivo].resistencia_maxima):
        s.puentes.cruce_terminado(objetivo)
    assert not s.ge.caminos[objetivo].habilitado
    _revisar(s)
    s.puentes.solicitar_reconstruccion(objetivo)
    s.avanzar(s.puentes.tiempo)
    puente = s.ge.caminos[objetivo]
    assert puente.habilitado and puente.resistencia_actual == puente.resistencia_maxima
    _revisar(s)
    tipos = {e.tipo for e in t.eventos}
    assert {"vuelo", "desgaste", "colapso", "obra", "reconstruido"} <= tipos
    assert s.presupuesto.reservado == 0

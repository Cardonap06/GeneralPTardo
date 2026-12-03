import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pytest

from ui import acciones
from ui.game import VistaPlanificacion


@pytest.fixture
def vista():
    v = VistaPlanificacion()
    yield v
    acciones.reiniciar(v.escenario)


def _pulsar(vista, etiqueta):
    vista.render()
    for _, accion, nombre in reversed(vista.hits):
        if nombre == etiqueta:
            accion()
            return
    raise AssertionError(f"No hay botón {etiqueta!r}")


def test_todas_las_paginas_se_dibujan_con_un_escenario_real(vista):
    for pagina in ("Escenarios", "Planificación", "Simulación", "Personal", "Transportes", "Puentes", "Bitácora"):
        vista.nav(pagina)
        vista.render()


def test_un_rechazo_muestra_el_motivo_exacto(vista):
    vista.nav("Transportes")
    vista.dest = vista.origin
    _pulsar(vista, "Confirmar traslado   →")
    assert vista.modal == "Orden inválida"
    vista.close_dialog()
    vista.dest = vista.escenario.plan_defensivo.torres[0]
    _pulsar(vista, "Confirmar traslado   →")
    assert vista.modal == "Resultado de la orden"
    assert vista.rows == ["Orden rechazada: Selecciona al menos un soldado."]


def test_flujo_comprar_ordenar_y_ver_traslados_en_curso(vista):
    acciones.comprar(vista.escenario, "infanteria")
    vista.nav("Transportes")
    vista.dest = vista.escenario.plan_defensivo.torres[0]
    vista.render()
    assert [key for key, _ in vista.available_soldiers()] == [1]
    vista.toggle_soldier(1)
    _pulsar(vista, "Confirmar traslado   →")
    assert vista.rows[0].startswith("Traslado 1 en marcha")
    assert vista.selected == []
    vista.close_dialog()
    _pulsar(vista, "Ver traslados en curso")
    assert vista.modal == "Traslados en curso" and "Traslado 1" in vista.rows[0]
    vista.render()

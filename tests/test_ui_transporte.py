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


def _primer_puente(vista):
    from dominio.ge import Puente

    return next(k for k, c in vista.escenario.ge.caminos.items() if isinstance(c, Puente))


def _pixeles(vista):
    """Pixels of the map area only (the side panels change with the clock)."""
    return vista.render().crop((245, 240, 929, 575)).tobytes()


def test_el_mapa_muestra_rutas_activas_y_puentes_colapsados(vista):
    sesion = acciones.sesion(vista.escenario)
    torre = vista.escenario.plan_defensivo.torres[0]
    acciones.comprar(vista.escenario, "infanteria")
    vista.nav("Simulación")
    sin_ruta = _pixeles(vista)
    assert "en marcha" in acciones.confirmar_traslado(vista.escenario, vista.base, torre, "Moto", (1,))
    con_ruta = _pixeles(vista)
    assert con_ruta != sin_ruta
    vista.layers["Traslados"] = False
    assert _pixeles(vista) == sin_ruta  # the route layer can be switched off
    vista.layers["Traslados"] = True
    sesion.ge.establecer_resistencia(_primer_puente(vista), 0)
    assert _pixeles(vista) != con_ruta  # the destroyed bridge changes color and bar


def test_la_pantalla_de_puentes_refleja_colapso_y_obra(vista):
    sesion = acciones.sesion(vista.escenario)
    puente = _primer_puente(vista)
    sesion.ge.establecer_resistencia(puente, 0)
    for _ in range(sesion.puentes.personal):
        acciones.comprar(vista.escenario, "infanteria")
    vista.nav("Puentes")
    antes = _pixeles(vista)
    assert acciones.solicitar_reconstruccion(vista.escenario, puente).startswith("Reconstrucción del puente")
    assert _pixeles(vista) != antes  # the card now reads "En obra"
    sesion.avanzar(sesion.puentes.tiempo)
    assert sesion.ge.caminos[puente].habilitado


def test_la_bitacora_registra_cada_evento_de_puente_y_vuelo(vista):
    sesion = acciones.sesion(vista.escenario)
    puente = _primer_puente(vista)
    torre = vista.escenario.plan_defensivo.torres[0]
    for _ in range(3):
        acciones.comprar(vista.escenario, "infanteria")
    acciones.confirmar_traslado(vista.escenario, vista.base, torre, "Helicóptero", (1,))
    sesion.ge.establecer_resistencia(puente, 0)
    acciones.solicitar_reconstruccion(vista.escenario, puente)
    sesion.avanzar(60)
    filas = vista.journal_rows()
    texto = "\n".join(filas)
    for tipo in ("compra", "vuelo", "desembarco", "obra", "reconstruido"):
        assert any(e.tipo == tipo for e in sesion.transporte.eventos)
    assert len(filas) == len(sesion.transporte.eventos) + 1  # plus the scenario line
    assert "Puente" in texto and "Vuelo 1" in texto and "reconstruido" in texto
    assert filas[0].startswith("0") and "000 s     Escenario validado" in filas[-1]
    vista.nav("Bitácora")
    vista.render()

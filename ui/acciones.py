"""Integration points between the UI and the game logic.

Transport, bridges, helicopter and the interim purchase run on a per-scenario
session. Simulation start and clock control still wait for the shared clock.
"""

from transporte.sesion import Sesion

_sesiones = {}
_PENDIENTE_RELOJ = "El reloj estará disponible al integrar Simulación."


def sesion(escenario):
    """Return the transport session of a scenario, creating it on first use."""
    actual = _sesiones.get(id(escenario))
    if actual is None or actual.escenario is not escenario:
        actual = _sesiones[id(escenario)] = Sesion(escenario)
    return actual


def reiniciar(escenario):
    """Drop the session so the next access starts from the scenario file state."""
    _sesiones.pop(id(escenario), None)


def comprar(escenario, especialidad):
    """Buy a soldier (interim version; the shared budget module should replace it)."""
    try:
        id_soldado = sesion(escenario).comprar_soldado(especialidad)
    except ValueError as error:
        return f"Compra rechazada: {error}"
    return f"Soldado {id_soldado} incorporado en la base."


def confirmar_traslado(escenario, origen, destino, medio, soldados):
    """Order a ground transfer or a helicopter flight; return what happened or why not."""
    actual = sesion(escenario)
    try:
        if medio == "Helicóptero":
            vuelo = actual.vuelos.autorizar_vuelo(origen, destino, soldados)
            return (f"Vuelo {vuelo.id_vuelo} autorizado: {len(soldados)} soldado(s) de {origen} a {destino}. "
                    f"Llegada en {actual.vuelos.duracion(origen, destino):.1f} s.")
        traslado = actual.transporte.ordenar_traslado(
            origen, destino, "moto" if medio == "Moto" else "pie", soldados,
        )
    except ValueError as error:
        return f"Orden rechazada: {error}"
    return (f"Traslado {traslado.id_traslado} en marcha por {' → '.join(map(str, traslado.ruta.vertices))} "
            f"({traslado.ruta.costo_total:g} s).")


def iniciar_simulacion(escenario):
    """Connect the clock and plan confirmation from Simulación here."""
    return _PENDIENTE_RELOJ


def controlar_reloj(escenario, comando, velocidad):
    """Advance the transport clock by one second; the other commands await Simulación."""
    if comando == "avanzar":
        actual = sesion(escenario)
        actual.avanzar(1)
        return f"Reloj lógico en {actual.reloj.ahora:g} s."
    return _PENDIENTE_RELOJ


def solicitar_reconstruccion(escenario, puente):
    """Start rebuilding a destroyed bridge; return what happened or why not."""
    try:
        sesion(escenario).puentes.solicitar_reconstruccion(puente)
    except ValueError as error:
        return f"Reconstrucción rechazada: {error}"
    return f"Reconstrucción del puente {puente} iniciada."

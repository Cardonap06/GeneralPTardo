"""Integration points for modules that are still under development."""


def comprar(escenario, especialidad):
    """Connect the purchase command from Personal here."""
    return "La compra estará disponible al integrar Personal."


def confirmar_traslado(escenario, origen, destino, medio, soldados):
    """Connect the dispatch command from Transportes here."""
    return "El traslado estará disponible al integrar Transportes."


def iniciar_simulacion(escenario):
    """Connect the clock and plan confirmation from Simulación here."""
    return "El reloj estará disponible al integrar Simulación."


def controlar_reloj(escenario, comando, velocidad):
    """Connect pause, resume, speed, and single-step commands here."""
    return "El reloj estará disponible al integrar Simulación."


def solicitar_reconstruccion(escenario, puente):
    """Connect the repair request from Puentes here."""
    return "La reconstrucción estará disponible al integrar Puentes."

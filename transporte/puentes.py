"""Dynamic bridges: wear from motorcycle crossings and collapse at zero."""


class GestorPuentes:
    """Applies bridge wear for a Transporte service and reports collapses."""

    def __init__(self, transporte):
        self.transporte = transporte
        transporte.puentes = self

    def cruce_terminado(self, id_puente):
        """A motorcycle finished crossing: one point of resistance, whatever its riders.

        A crossing that started before the collapse may still finish; it does not
        wear a bridge that is already destroyed. O(1).
        """
        ge = self.transporte.ge
        puente = ge.caminos[id_puente]
        if puente.resistencia_actual == 0:
            return
        nueva = puente.resistencia_actual - 1
        ge.establecer_resistencia(id_puente, nueva)
        self.transporte.registrar(
            "desgaste",
            f"Puente {id_puente}: resistencia {nueva} / {puente.resistencia_maxima} "
            "tras un cruce en moto.",
        )
        if nueva == 0:
            self.transporte.registrar(
                "colapso",
                f"Puente {id_puente} colapsó: no admite nuevos cruces; los iniciados terminan.",
            )

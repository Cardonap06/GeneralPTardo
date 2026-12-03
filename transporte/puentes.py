"""Dynamic bridges: wear, collapse at zero and timed rebuilds."""

from dominio.ge import Puente
from transporte.soldado import BASE


def _orden_id(identificador):
    return str(identificador), isinstance(identificador, str)


class GestorPuentes:
    """Applies bridge wear for a Transporte service and reports collapses."""

    def __init__(self, transporte, tiempo, personal):
        if isinstance(tiempo, bool) or not isinstance(tiempo, (int, float)) or not 0 < tiempo < float("inf"):
            raise ValueError("El tiempo de reconstrucción debe ser positivo y finito.")
        if type(personal) is not int or personal <= 0:
            raise ValueError("El personal de reconstrucción debe ser un entero positivo.")
        self.transporte = transporte
        self.tiempo = tiempo
        self.personal = personal
        self._obras = {}  # bridge ID -> (finish time, worker IDs)
        transporte.puentes = self

    @property
    def obras(self):
        """Bridges being rebuilt: ID -> (finish time, worker IDs)."""
        return dict(self._obras)

    def solicitar_reconstruccion(self, id_puente):
        """Start rebuilding a destroyed bridge with soldiers taken from the base.

        Decision 1: the N workers are soldiers idle at the base, so they cannot
        be sent anywhere or attack while the work lasts. All checks run before
        any change. Cost: O(S log S) to pick the lowest IDs.
        """
        t = self.transporte
        puente = t.ge.caminos.get(id_puente)
        if not isinstance(puente, Puente):
            raise ValueError(f"El camino {id_puente!r} no es un puente.")
        if puente.resistencia_actual > 0:
            raise ValueError(f"El puente {id_puente!r} no está destruido.")
        if id_puente in self._obras:
            raise ValueError(f"El puente {id_puente!r} ya está en reconstrucción.")
        libres = sorted(
            (i for i, s in t.soldados.items() if s.estado == BASE and s.posicion == t.base),
            key=_orden_id,
        )
        if len(libres) < self.personal:
            raise ValueError(
                f"La reconstrucción requiere {self.personal} soldado(s) libre(s) en la base "
                f"y hay {len(libres)}."
            )
        obreros = tuple(libres[: self.personal])
        for id_soldado in obreros:
            t.soldados[id_soldado].iniciar_obra()
        fin = t.reloj.ahora + self.tiempo
        self._obras[id_puente] = (fin, obreros)
        t.reloj.programar(fin, lambda: self._terminar(id_puente))
        t.registrar(
            "obra",
            f"Puente {id_puente}: reconstrucción iniciada con {list(obreros)}; "
            f"termina en {fin:g} s.",
        )

    def _terminar(self, id_puente):
        t = self.transporte
        _, obreros = self._obras.pop(id_puente)
        t.ge.establecer_resistencia(id_puente, t.ge.caminos[id_puente].resistencia_maxima)
        for id_soldado in obreros:
            t.soldados[id_soldado].terminar_obra()
        t.registrar(
            "reconstruido",
            f"Puente {id_puente} reconstruido y habilitado; {list(obreros)} vuelven a la base.",
        )
        t.reintentar_detenidos()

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

"""Soldier entity with a single, always-consistent location."""

BASE = "base"
TRANSITO = "transito"
TORRE = "torre"
DETENIDO = "detenido"
OBRA = "obra"

ESPECIALIDADES = ("infanteria", "francotirador", "artillero")

# A soldier can only leave a stationary state through TRANSITO, and can only
# settle again from TRANSITO. This keeps "one position at a time" by design.
_TRANSICIONES = {
    BASE: (TRANSITO, OBRA),
    OBRA: (BASE,),
    TORRE: (TRANSITO,),
    DETENIDO: (TRANSITO,),
    TRANSITO: (BASE, TORRE, DETENIDO),
}


class Soldado:
    """A soldier is at exactly one vertex, or in transit (no vertex)."""

    def __init__(self, id_soldado, especialidad, base):
        if type(id_soldado) is not int and not (
            type(id_soldado) is str and id_soldado.strip()
        ):
            raise ValueError("El ID del soldado debe ser un entero o un texto no vacío.")
        if especialidad not in ESPECIALIDADES:
            raise ValueError(
                "La especialidad debe ser infanteria, francotirador o artillero."
            )
        self._validar_vertice(base)
        self.id_soldado = id_soldado
        self.especialidad = especialidad
        self._estado = BASE
        self._posicion = base

    @property
    def estado(self):
        return self._estado

    @property
    def posicion(self):
        """Vertex ID where the soldier stands, or None while in transit."""
        return self._posicion

    @property
    def puede_atacar(self):
        """Soldiers in transit or rebuilding a bridge do not attack."""
        return self._estado not in (TRANSITO, OBRA)

    def iniciar_transito(self):
        self._validar_transicion(TRANSITO)
        self._estado = TRANSITO
        self._posicion = None

    def iniciar_obra(self):
        """Leave the base roster to work on a bridge rebuild."""
        self._validar_transicion(OBRA)
        self._estado = OBRA

    def terminar_obra(self):
        """Return to the base after the rebuild."""
        self._validar_transicion(BASE)
        self._estado = BASE

    def llegar_a_base(self, base):
        self._asentar(BASE, base)

    def llegar_a_torre(self, torre):
        self._asentar(TORRE, torre)

    def detener(self, vertice):
        self._asentar(DETENIDO, vertice)

    def _asentar(self, estado, vertice):
        # Validate everything first so a failure leaves the soldier untouched.
        self._validar_transicion(estado)
        self._validar_vertice(vertice)
        self._estado = estado
        self._posicion = vertice

    def _validar_transicion(self, nuevo):
        if nuevo not in _TRANSICIONES[self._estado]:
            raise ValueError(
                f"Transición inválida del soldado {self.id_soldado!r}: "
                f"{self._estado} -> {nuevo}."
            )

    @staticmethod
    def _validar_vertice(vertice):
        if type(vertice) is not int and not (type(vertice) is str and vertice.strip()):
            raise ValueError("La posición debe ser un entero o un texto no vacío.")

    def __repr__(self):
        return f"Soldado({self.id_soldado!r}, {self.especialidad}, {self._estado}, {self._posicion!r})"

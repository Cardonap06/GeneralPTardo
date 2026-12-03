"""Tower capacity, counting occupants and reservations for incoming soldiers."""

CAPACIDAD_MAXIMA = 3


def _validar_id(valor, nombre):
    if type(valor) is not int and not (type(valor) is str and valor.strip()):
        raise ValueError(f"El ID del {nombre} debe ser un entero o un texto no vacío.")


class Torre:
    """A tower holds at most CAPACIDAD_MAXIMA soldiers, reserved or occupying."""

    def __init__(self, id_torre, ocupantes=()):
        _validar_id(id_torre, "torre")
        ocupantes = tuple(ocupantes)
        for id_soldado in ocupantes:
            _validar_id(id_soldado, "soldado")
        if len(set(ocupantes)) != len(ocupantes):
            raise ValueError("Un soldado no puede ocupar dos cupos en la misma torre.")
        if len(ocupantes) > CAPACIDAD_MAXIMA:
            raise ValueError(f"La torre admite como máximo {CAPACIDAD_MAXIMA} soldados.")
        self.id_torre = id_torre
        self._ocupantes = set(ocupantes)
        self._reservas = set()

    @property
    def ocupantes(self):
        return frozenset(self._ocupantes)

    @property
    def reservas(self):
        return frozenset(self._reservas)

    @property
    def capacidad_usada(self):
        return len(self._ocupantes) + len(self._reservas)

    @property
    def capacidad_libre(self):
        return CAPACIDAD_MAXIMA - self.capacidad_usada

    def reservar(self, id_soldado):
        # Validate everything before mutating so a failure leaves the tower untouched.
        _validar_id(id_soldado, "soldado")
        if id_soldado in self._ocupantes or id_soldado in self._reservas:
            raise ValueError(f"El soldado {id_soldado!r} ya tiene cupo en la torre {self.id_torre!r}.")
        if self.capacidad_libre == 0:
            raise ValueError(f"La torre {self.id_torre!r} no tiene cupos libres.")
        self._reservas.add(id_soldado)

    def cancelar_reserva(self, id_soldado):
        if id_soldado not in self._reservas:
            raise ValueError(f"El soldado {id_soldado!r} no tiene reserva en la torre {self.id_torre!r}.")
        self._reservas.remove(id_soldado)

    def ocupar(self, id_soldado):
        """Turn a reservation into an occupant; the used capacity does not change."""
        if id_soldado not in self._reservas:
            raise ValueError(f"El soldado {id_soldado!r} no tiene reserva en la torre {self.id_torre!r}.")
        self._reservas.remove(id_soldado)
        self._ocupantes.add(id_soldado)

    def salir(self, id_soldado):
        """Free the seat of an occupant that leaves the tower."""
        if id_soldado not in self._ocupantes:
            raise ValueError(f"El soldado {id_soldado!r} no ocupa la torre {self.id_torre!r}.")
        self._ocupantes.remove(id_soldado)

    def __repr__(self):
        return f"Torre({self.id_torre!r}, usada={self.capacidad_usada}/{CAPACIDAD_MAXIMA})"

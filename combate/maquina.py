"""Enemy machine entities, damage handling, elimination and unique rewards.

Machine parameters from Section 6:
    - tanque: 200 HP, 150 reward
    - camion: 100 HP, 100 reward
    - robot:  50 HP,  50 reward

An eliminated machine never accepts additional attacks and grants its reward once.
"""

from math import inf
from numbers import Real
from types import MappingProxyType
from typing import NamedTuple

from combate.especialidades import validar_id


class EspecificacionMaquina(NamedTuple):
    """Immutable base stats for an enemy machine type."""

    tipo: str
    resistencia_maxima: int
    recompensa: int


ESPECIFICACIONES_MAQUINA = MappingProxyType(
    {
        "tanque": EspecificacionMaquina("tanque", 200, 150),
        "camion": EspecificacionMaquina("camion", 100, 100),
        "robot": EspecificacionMaquina("robot", 50, 50),
    }
)

# Maps scenario JSON convoy config keys to singular machine types and ID prefixes.
CLAVES_CONVOY = MappingProxyType(
    {
        "tanques": ("tanque", "T"),
        "camiones": ("camion", "C"),
        "robots": ("robot", "R"),
    }
)


class ResultadoImpacto(NamedTuple):
    """Outcome of a single damage application to an enemy machine."""

    dano_aplicado: Real
    resistencia_anterior: Real
    resistencia_restante: Real
    eliminada: bool
    recompensa: int


class Maquina:
    """Enemy convoy unit with individual identity, resistance and single reward."""

    def __init__(self, id_maquina, tipo, *, resistencia_actual=None):
        validar_id(id_maquina, "máquina")
        if not isinstance(tipo, str) or tipo not in ESPECIFICACIONES_MAQUINA:
            raise ValueError("El tipo de máquina debe ser tanque, camion o robot.")
        spec = ESPECIFICACIONES_MAQUINA[tipo]
        if resistencia_actual is None:
            actual = spec.resistencia_maxima
        else:
            if (
                isinstance(resistencia_actual, bool)
                or not isinstance(resistencia_actual, Real)
                or not 0 < resistencia_actual <= spec.resistencia_maxima
            ):
                raise ValueError(
                    f"La resistencia inicial debe ser un número mayor que 0 y como máximo "
                    f"{spec.resistencia_maxima}."
                )
            actual = resistencia_actual

        self.id_maquina = id_maquina
        self.tipo = tipo
        self.resistencia_maxima = spec.resistencia_maxima
        self.recompensa = spec.recompensa
        self._resistencia_actual = actual
        self._recompensa_entregada = False

    @property
    def resistencia_actual(self):
        return self._resistencia_actual

    @property
    def viva(self):
        return self._resistencia_actual > 0

    @property
    def eliminada(self):
        return self._resistencia_actual == 0

    @property
    def recompensa_entregada(self):
        return self._recompensa_entregada

    def recibir_dano(self, dano):
        """Apply positive damage to a living machine; return elimination and reward.

        An eliminated machine cannot receive further attacks and never grants a
        second reward. Validation runs before any state change.
        """
        if isinstance(dano, bool) or not isinstance(dano, Real) or not 0 < dano < inf:
            raise ValueError("El daño debe ser un número finito positivo.")
        if not self.viva:
            raise ValueError(
                f"La máquina {self.id_maquina!r} ya fue eliminada y no puede recibir nuevos ataques."
            )

        anterior = self._resistencia_actual
        restante = anterior - dano
        if restante <= 0:
            restante = 0
        self._resistencia_actual = restante

        eliminada_ahora = restante == 0
        recompensa = 0
        if eliminada_ahora and not self._recompensa_entregada:
            self._recompensa_entregada = True
            recompensa = self.recompensa

        return ResultadoImpacto(
            dano_aplicado=dano,
            resistencia_anterior=anterior,
            resistencia_restante=restante,
            eliminada=eliminada_ahora,
            recompensa=recompensa,
        )

    def __repr__(self):
        estado = "viva" if self.viva else "eliminada"
        return (
            f"Maquina({self.id_maquina!r}, {self.tipo}, "
            f"{self._resistencia_actual:g}/{self.resistencia_maxima}, {estado})"
        )


def crear_maquinas_convoy(convoy_config):
    """Instantiate individual Maquina units from a scenario's convoy config dict.

    Expected keys: 'tanques', 'camiones', 'robots' with non-negative integers.
    Generates deterministic zero-padded IDs (e.g. 'T01', 'C01', 'R01').
    """
    if not isinstance(convoy_config, dict):
        raise ValueError("La configuración del convoy debe ser un diccionario.")

    cantidades = {}
    for clave in CLAVES_CONVOY:
        if clave not in convoy_config:
            raise ValueError(f"Falta la cantidad de {clave} en la configuración del convoy.")
        cantidad = convoy_config[clave]
        if type(cantidad) is not int or cantidad < 0:
            raise ValueError(f"La cantidad de {clave} debe ser un entero no negativo.")
        cantidades[clave] = cantidad

    maquinas = {}
    for clave, (tipo, prefijo) in CLAVES_CONVOY.items():
        cantidad = cantidades[clave]
        ancho = max(2, len(str(cantidad)))
        for indice in range(1, cantidad + 1):
            id_maquina = f"{prefijo}{indice:0{ancho}d}"
            maquinas[id_maquina] = Maquina(id_maquina, tipo)
    return maquinas

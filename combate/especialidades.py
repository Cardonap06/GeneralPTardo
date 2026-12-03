"""Defensive unit specialties and height-based effective range rules.

Implements the unit parameters and effective range formula from Section 5:
    R_ef = R_base * (1 + beta * z)
where beta >= 0 is scenario-defined and z >= 0 is the tower height.
"""

from math import hypot, inf
from numbers import Real
from types import MappingProxyType
from typing import NamedTuple

TOLERANCIA = 1e-9


def validar_id(valor, nombre="elemento"):
    """Validate an integer or non-empty string identifier."""
    if type(valor) is not int and not (type(valor) is str and valor.strip()):
        raise ValueError(f"El ID del {nombre} debe ser un entero o un texto no vacío.")


def orden_id(identificador):
    """Deterministic sort key for mixed integer and string identifiers.

    Integers sort numerically before strings, and strings sort lexicographically.
    """
    if type(identificador) is int:
        return (0, identificador, "")
    return (1, 0, str(identificador))


def _validar_numero(valor, nombre, *, positivo=False):
    """Validate a finite non-negative (or strictly positive) real number."""
    if isinstance(valor, bool) or not isinstance(valor, Real) or not 0 <= valor < inf:
        rango = "positivo" if positivo else "no negativo"
        raise ValueError(f"{nombre} debe ser un número finito {rango}.")
    if positivo and valor == 0:
        raise ValueError(f"{nombre} debe ser un número finito positivo.")


def _validar_punto(punto, nombre):
    """Validate a 2D point (x, y) with finite real coordinates."""
    if not isinstance(punto, tuple) and not isinstance(punto, list):
        raise ValueError(f"{nombre} debe ser una tupla o lista (x, y).")
    if len(punto) != 2:
        raise ValueError(f"{nombre} debe contener exactamente dos coordenadas (x, y).")
    x, y = punto
    for coord_nombre, valor in (("x", x), ("y", y)):
        if isinstance(valor, bool) or not isinstance(valor, Real) or not -inf < valor < inf:
            raise ValueError(f"La coordenada {coord_nombre} de {nombre} debe ser un número finito.")
    return float(x), float(y)


class EspecificacionUnidad(NamedTuple):
    """Immutable combat specification for a defensive unit specialty."""

    nombre: str
    costo: Real
    dano: Real
    alcance_base: Real
    frecuencia: Real
    ataque_area: bool

    @property
    def periodo(self):
        """Minimum time in seconds between consecutive attacks (1 / frequency)."""
        return 1.0 / self.frecuencia

    @property
    def tasa_dano(self):
        """Estimated damage per second (damage * frequency), used for danger estimation."""
        return self.dano * self.frecuencia


INFANTERIA = EspecificacionUnidad(
    nombre="infanteria",
    costo=100,
    dano=10,
    alcance_base=5,
    frecuencia=1.0,
    ataque_area=False,
)
FRANCOTIRADOR = EspecificacionUnidad(
    nombre="francotirador",
    costo=300,
    dano=50,
    alcance_base=20,
    frecuencia=0.5,
    ataque_area=False,
)
ARTILLERO = EspecificacionUnidad(
    nombre="artillero",
    costo=500,
    dano=100,
    alcance_base=15,
    frecuencia=0.2,
    ataque_area=True,
)

ESPECIALIDADES = MappingProxyType(
    {
        "infanteria": INFANTERIA,
        "francotirador": FRANCOTIRADOR,
        "artillero": ARTILLERO,
    }
)


def obtener_especificacion(especialidad):
    """Return the immutable specification for a specialty name or instance."""
    if isinstance(especialidad, EspecificacionUnidad):
        if especialidad.nombre not in ESPECIALIDADES:
            raise ValueError("La especialidad debe ser infanteria, francotirador o artillero.")
        return especialidad
    if not isinstance(especialidad, str) or especialidad not in ESPECIALIDADES:
        raise ValueError("La especialidad debe ser infanteria, francotirador o artillero.")
    return ESPECIALIDADES[especialidad]


def alcance_efectivo_desde_base(alcance_base, altura, beta):
    """Compute effective range R_ef = R_base * (1 + beta * z)."""
    _validar_numero(alcance_base, "El alcance base", positivo=True)
    _validar_numero(altura, "La altura de la torre")
    _validar_numero(beta, "El coeficiente beta")
    return float(alcance_base * (1.0 + beta * altura))


def calcular_alcance_efectivo(especialidad, altura, beta):
    """Compute effective range for a defensive specialty stationed at a tower of height z."""
    spec = obtener_especificacion(especialidad)
    return alcance_efectivo_desde_base(spec.alcance_base, altura, beta)


def distancia_euclidiana(origen, objetivo):
    """Return the 2D Euclidean distance between two finite coordinate pairs."""
    ox, oy = _validar_punto(origen, "la posición de origen")
    tx, ty = _validar_punto(objetivo, "la posición objetivo")
    return hypot(ox - tx, oy - ty)


def esta_en_alcance(pos_origen, pos_objetivo, alcance_efectivo):
    """Return True when pos_objetivo lies within alcance_efectivo of pos_origen."""
    _validar_numero(alcance_efectivo, "El alcance efectivo")
    return distancia_euclidiana(pos_origen, pos_objetivo) <= alcance_efectivo + TOLERANCIA

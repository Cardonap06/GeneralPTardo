"""Combat package: specialties, height-based range, target selection and elimination."""

from combate.especialidades import (
    ARTILLERO,
    ESPECIALIDADES,
    FRANCOTIRADOR,
    INFANTERIA,
    EspecificacionUnidad,
    alcance_efectivo_desde_base,
    calcular_alcance_efectivo,
    distancia_euclidiana,
    esta_en_alcance,
    obtener_especificacion,
    orden_id,
)
from combate.invariantes import verificar_invariantes_combate
from combate.maquina import (
    CLAVES_CONVOY,
    ESPECIFICACIONES_MAQUINA,
    EspecificacionMaquina,
    Maquina,
    ResultadoImpacto,
    crear_maquinas_convoy,
)
from combate.motor import (
    EstadoCombateSoldado,
    ImpactoAtaque,
    MotorCombate,
    RegistroAtaque,
    ResultadoCombate,
    seleccionar_objetivos,
)

__all__ = [
    "ARTILLERO",
    "CLAVES_CONVOY",
    "ESPECIALIDADES",
    "ESPECIFICACIONES_MAQUINA",
    "EstadoCombateSoldado",
    "EspecificacionMaquina",
    "EspecificacionUnidad",
    "FRANCOTIRADOR",
    "INFANTERIA",
    "ImpactoAtaque",
    "Maquina",
    "MotorCombate",
    "RegistroAtaque",
    "ResultadoCombate",
    "ResultadoImpacto",
    "alcance_efectivo_desde_base",
    "calcular_alcance_efectivo",
    "crear_maquinas_convoy",
    "distancia_euclidiana",
    "esta_en_alcance",
    "obtener_especificacion",
    "orden_id",
    "seleccionar_objetivos",
    "verificar_invariantes_combate",
]

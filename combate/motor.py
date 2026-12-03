"""Combat engine: arrival readiness, attack frequency, target selection and elimination.

Implements Section 5 rules without importing pygame:
- Only soldiers stationed in selected towers attack (never in base, transit, stopped or rebuild).
- After arriving at a tower, a soldier can attack starting on the next combat update instant.
- Attack cadence follows each specialty's frequency (1/s, 0.5/s, 0.2/s).
- Infantry and sniper target the living in-range enemy with the lowest current resistance
  (ties broken deterministically by machine ID).
- Artillery deals damage to every living enemy within its effective range.
- Eliminated machines never receive further attacks and grant their reward once.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from math import inf
from numbers import Real
from types import MappingProxyType
from typing import NamedTuple

from combate.especialidades import (
    TOLERANCIA,
    _validar_numero,
    _validar_punto,
    calcular_alcance_efectivo,
    esta_en_alcance,
    obtener_especificacion,
    orden_id,
    validar_id,
)
from combate.maquina import Maquina
from transporte.soldado import TORRE

_EPS_LLEGADA = 1e-12


class ImpactoAtaque(NamedTuple):
    """Damage and elimination outcome against one enemy machine."""

    id_maquina: str | int
    tipo_maquina: str
    dano_aplicado: Real
    resistencia_anterior: Real
    resistencia_restante: Real
    eliminada: bool
    recompensa: int


class RegistroAtaque(NamedTuple):
    """Immutable log record of one executed attack by a soldier."""

    instante: float
    id_soldado: str | int
    especialidad: str
    id_torre: str | int
    alcance_efectivo: float
    dano: Real
    impactos: tuple[ImpactoAtaque, ...]
    recompensa_total: int


class ResultadoCombate(NamedTuple):
    """Summary returned by a single combat update tick."""

    instante: float
    ataques: tuple[RegistroAtaque, ...]
    eliminadas: tuple[str | int, ...]
    recompensa_total: int
    convoy_eliminado: bool


class EstadoCombateSoldado(NamedTuple):
    """Read-only snapshot of a soldier's combat readiness state."""

    id_torre: str | int | None
    instante_llegada: float | None
    ultimo_ataque: float | None
    proximo_ataque: float | None


@dataclass
class _EstadoInternoSoldado:
    id_torre: str | int | None = None
    instante_llegada: float | None = None
    ultimo_ataque: float | None = None
    proximo_ataque: float | None = None


def seleccionar_objetivos(especialidad, maquinas_en_alcance):
    """Select target machine(s) among in-range candidates according to specialty.

    - Infanteria / francotirador: single living machine with lowest current
      resistance, breaking ties by deterministic ID order.
    - Artillero: all living in-range machines, ordered deterministically by ID.

    Cost: O(M log M) for artillero, O(M) for single-target units, with M machines.
    """
    spec = obtener_especificacion(especialidad)
    vivas = [maquina for maquina in maquinas_en_alcance if maquina.viva]
    if not vivas:
        return ()
    if spec.ataque_area:
        return tuple(sorted(vivas, key=lambda m: orden_id(m.id_maquina)))
    elegida = min(vivas, key=lambda m: (m.resistencia_actual, orden_id(m.id_maquina)))
    return (elegida,)


def _normalizar_soldados(soldados):
    if isinstance(soldados, Mapping):
        return dict(soldados)
    resultado = {}
    for soldado in soldados:
        if soldado.id_soldado in resultado:
            raise ValueError(f"El soldado {soldado.id_soldado!r} está duplicado.")
        resultado[soldado.id_soldado] = soldado
    return resultado


def _normalizar_maquinas(maquinas):
    if isinstance(maquinas, Mapping):
        lista = list(maquinas.values())
    else:
        lista = list(maquinas)
    vistos = set()
    for maquina in lista:
        if not isinstance(maquina, Maquina):
            raise ValueError("Todas las unidades enemigas deben ser instancias de Maquina.")
        if maquina.id_maquina in vistos:
            raise ValueError(f"La máquina {maquina.id_maquina!r} está duplicada.")
        vistos.add(maquina.id_maquina)
    return lista


class MotorCombate:
    """Coordinates defensive range checks, attack cadence, targeting and eliminations."""

    def __init__(self, ge, torres, alturas, beta, *, al_recompensar=None, al_evento=None):
        _validar_numero(beta, "El coeficiente beta")
        if not isinstance(alturas, dict) and not isinstance(alturas, MappingProxyType):
            raise ValueError("Las alturas de las torres deben proporcionarse como un diccionario.")
        if al_recompensar is not None and not callable(al_recompensar):
            raise ValueError("El manejador al_recompensar debe ser invocable.")
        if al_evento is not None and not callable(al_evento):
            raise ValueError("El manejador al_evento debe ser invocable.")

        torres_unicas = []
        alturas_validadas = {}
        for id_torre in torres:
            if id_torre not in ge.posiciones:
                raise ValueError(f"La torre {id_torre!r} no existe en GE.")
            if id_torre not in alturas:
                raise ValueError(f"Falta la altura z de la torre {id_torre!r}.")
            _validar_numero(alturas[id_torre], f"La altura de la torre {id_torre!r}")
            if id_torre not in alturas_validadas:
                torres_unicas.append(id_torre)
                alturas_validadas[id_torre] = float(alturas[id_torre])

        self.ge = ge
        self.torres = frozenset(torres_unicas)
        self.alturas = MappingProxyType(alturas_validadas)
        self.beta = float(beta)
        self._al_recompensar = al_recompensar
        self._al_evento = al_evento
        self._estados = {}
        self._historial = []
        self._recompensas_otorgadas = set()
        self._ultimo_instante = None

    @classmethod
    def desde_escenario(cls, escenario, *, ge=None, al_recompensar=None, al_evento=None):
        """Build a combat engine directly from a validated Escenario."""
        config = escenario.configuracion
        return cls(
            ge if ge is not None else escenario.ge,
            escenario.plan_defensivo.torres,
            config["alturas"],
            config["beta"],
            al_recompensar=al_recompensar,
            al_evento=al_evento,
        )

    @property
    def historial(self):
        """Immutable tuple of every executed attack."""
        return tuple(self._historial)

    @property
    def ultimo_instante(self):
        return self._ultimo_instante

    @property
    def recompensas_otorgadas(self):
        """IDs of machines whose unique elimination reward has been emitted."""
        return frozenset(self._recompensas_otorgadas)

    def estado_soldado(self, id_soldado):
        """Return a read-only snapshot of a soldier's combat state, or None."""
        estado = self._estados.get(id_soldado)
        if estado is None:
            return None
        return EstadoCombateSoldado(
            id_torre=estado.id_torre,
            instante_llegada=estado.instante_llegada,
            ultimo_ataque=estado.ultimo_ataque,
            proximo_ataque=estado.proximo_ataque,
        )

    # -- tower presence tracking ---------------------------------------

    def registrar_llegada_torre(self, id_soldado, id_torre, instante):
        """Record that a soldier settled in a selected tower at ``instante``.

        The soldier becomes eligible to attack strictly after ``instante``
        (on the next combat update instant), while preserving any active
        weapon cooldown from a prior shot.
        """
        validar_id(id_soldado, "soldado")
        if id_torre not in self.torres:
            raise ValueError(f"La posición {id_torre!r} no es una torre defensiva seleccionada.")
        _validar_numero(instante, "El instante de llegada")

        estado = self._estados.setdefault(id_soldado, _EstadoInternoSoldado())
        estado.id_torre = id_torre
        estado.instante_llegada = float(instante)

    def registrar_salida_torre(self, id_soldado):
        """Clear a soldier's active tower assignment when it leaves a tower."""
        estado = self._estados.get(id_soldado)
        if estado is not None:
            estado.id_torre = None
            estado.instante_llegada = None

    def sincronizar_soldados(self, soldados, instante):
        """Align combat tower tracking with the current transport soldier states."""
        _validar_numero(instante, "El instante")
        mapa = _normalizar_soldados(soldados)

        for id_soldado, estado in list(self._estados.items()):
            if id_soldado not in mapa:
                estado.id_torre = None
                estado.instante_llegada = None

        for id_soldado, soldado in mapa.items():
            if self._en_torre_activa(soldado):
                estado = self._estados.get(id_soldado)
                if estado is None or estado.id_torre != soldado.posicion:
                    self.registrar_llegada_torre(id_soldado, soldado.posicion, instante)
            else:
                self.registrar_salida_torre(id_soldado)

    # -- range and readiness queries -----------------------------------

    def _en_torre_activa(self, soldado):
        return (
            soldado.estado == TORRE
            and soldado.puede_atacar
            and soldado.posicion in self.torres
        )

    def alcance_efectivo(self, especialidad, id_torre):
        """Compute R_ef = R_base * (1 + beta * z) for a specialty at a selected tower."""
        if id_torre not in self.torres:
            raise ValueError(f"La posición {id_torre!r} no es una torre defensiva seleccionada.")
        return calcular_alcance_efectivo(especialidad, self.alturas[id_torre], self.beta)

    def alcance_efectivo_soldado(self, soldado):
        """Return effective range for a tower-stationed soldier, or None otherwise."""
        if not self._en_torre_activa(soldado):
            return None
        return self.alcance_efectivo(soldado.especialidad, soldado.posicion)

    def soldado_listo_para_atacar(self, soldado, instante):
        """Check whether a soldier may attack at ``instante``."""
        _validar_numero(instante, "El instante")
        if not self._en_torre_activa(soldado):
            return False
        estado = self._estados.get(soldado.id_soldado)
        if estado is None or estado.id_torre != soldado.posicion or estado.instante_llegada is None:
            return False
        # Must wait until the next combat update strictly after arriving at the tower.
        if instante <= estado.instante_llegada + _EPS_LLEGADA:
            return False
        if estado.proximo_ataque is not None and instante + TOLERANCIA < estado.proximo_ataque:
            return False
        return True

    def _posicion_torre(self, id_torre):
        pos = self.ge.posiciones[id_torre]
        return (pos.x, pos.y)

    def _resolver_posiciones(self, lista_maquinas, posicion_convoy, posiciones_maquinas):
        if posicion_convoy is not None and posiciones_maquinas is not None:
            raise ValueError("Indica posicion_convoy o posiciones_maquinas, no ambos.")
        if posicion_convoy is not None:
            punto = _validar_punto(posicion_convoy, "la posición del convoy")
            return {m.id_maquina: punto for m in lista_maquinas}
        if posiciones_maquinas is not None:
            if not isinstance(posiciones_maquinas, dict):
                raise ValueError("posiciones_maquinas debe ser un diccionario de ID a (x, y).")
            resueltas = {}
            for maquina in lista_maquinas:
                if not maquina.viva:
                    continue
                if maquina.id_maquina not in posiciones_maquinas:
                    raise ValueError(f"Falta la posición de la máquina {maquina.id_maquina!r}.")
                resueltas[maquina.id_maquina] = _validar_punto(
                    posiciones_maquinas[maquina.id_maquina],
                    f"la posición de la máquina {maquina.id_maquina!r}",
                )
            return resueltas
        if any(m.viva for m in lista_maquinas):
            raise ValueError("Debe indicarse la posición del convoy o las posiciones de las máquinas.")
        return {}

    def maquinas_en_alcance(self, soldado, maquinas, posicion_convoy=None, *, posiciones_maquinas=None):
        """Return living machines within a soldier's effective range, ordered by ID."""
        alcance = self.alcance_efectivo_soldado(soldado)
        if alcance is None:
            return ()
        lista_maquinas = _normalizar_maquinas(maquinas)
        posiciones = self._resolver_posiciones(lista_maquinas, posicion_convoy, posiciones_maquinas)
        origen = self._posicion_torre(soldado.posicion)
        en_alcance = [
            maquina
            for maquina in lista_maquinas
            if maquina.viva and esta_en_alcance(origen, posiciones[maquina.id_maquina], alcance)
        ]
        return tuple(sorted(en_alcance, key=lambda m: orden_id(m.id_maquina)))

    def tasa_dano_en_punto(self, soldados, punto):
        """Compute estimated damage rate D(q) = sum(d_s * f_s) at a 2D point.

        Only active tower-stationed soldiers reaching ``punto`` contribute.
        Artillery counts once per soldier, matching Section 6.
        """
        objetivo = _validar_punto(punto, "el punto de evaluación")
        mapa = _normalizar_soldados(soldados)
        total = 0.0
        for soldado in mapa.values():
            if not self._en_torre_activa(soldado):
                continue
            alcance = self.alcance_efectivo(soldado.especialidad, soldado.posicion)
            if esta_en_alcance(self._posicion_torre(soldado.posicion), objetivo, alcance):
                total += obtener_especificacion(soldado.especialidad).tasa_dano
        return total

    # -- combat execution ----------------------------------------------

    def actualizar_combate(
        self,
        instante,
        soldados,
        maquinas,
        posicion_convoy=None,
        *,
        posiciones_maquinas=None,
    ):
        """Run one deterministic combat update at logical clock time ``instante``.

        Validation runs completely before any state mutation. Ready soldiers fire
        in deterministic ID order so a machine eliminated earlier in the tick is
        never targeted again by subsequent soldiers in the same tick.
        """
        _validar_numero(instante, "El instante de combate")
        instante = float(instante)
        if self._ultimo_instante is not None and instante + TOLERANCIA < self._ultimo_instante:
            raise ValueError("El reloj de combate no puede retroceder.")

        mapa_soldados = _normalizar_soldados(soldados)
        lista_maquinas = _normalizar_maquinas(maquinas)
        posiciones = self._resolver_posiciones(lista_maquinas, posicion_convoy, posiciones_maquinas)

        # Validate every active soldier specialty before mutating anything.
        for soldado in mapa_soldados.values():
            obtener_especificacion(soldado.especialidad)

        self.sincronizar_soldados(mapa_soldados, instante)

        ataques = []
        eliminadas = []
        recompensa_paso = 0

        for id_soldado in sorted(mapa_soldados, key=orden_id):
            soldado = mapa_soldados[id_soldado]
            if not self.soldado_listo_para_atacar(soldado, instante):
                continue

            spec = obtener_especificacion(soldado.especialidad)
            alcance = self.alcance_efectivo(spec, soldado.posicion)
            origen = self._posicion_torre(soldado.posicion)
            en_alcance = [
                maquina
                for maquina in lista_maquinas
                if maquina.viva and esta_en_alcance(origen, posiciones[maquina.id_maquina], alcance)
            ]
            objetivos = seleccionar_objetivos(spec, en_alcance)
            if not objetivos:
                continue

            impactos = []
            recompensa_ataque = 0
            for maquina in objetivos:
                resultado = maquina.recibir_dano(spec.dano)
                recompensa = 0
                if resultado.eliminada and maquina.id_maquina not in self._recompensas_otorgadas:
                    self._recompensas_otorgadas.add(maquina.id_maquina)
                    recompensa = resultado.recompensa
                    eliminadas.append(maquina.id_maquina)
                    recompensa_ataque += recompensa
                    if self._al_recompensar is not None:
                        self._al_recompensar(maquina.id_maquina, recompensa, instante)
                impactos.append(
                    ImpactoAtaque(
                        id_maquina=maquina.id_maquina,
                        tipo_maquina=maquina.tipo,
                        dano_aplicado=resultado.dano_aplicado,
                        resistencia_anterior=resultado.resistencia_anterior,
                        resistencia_restante=resultado.resistencia_restante,
                        eliminada=resultado.eliminada,
                        recompensa=recompensa,
                    )
                )

            estado = self._estados[id_soldado]
            estado.ultimo_ataque = instante
            estado.proximo_ataque = instante + spec.periodo

            registro = RegistroAtaque(
                instante=instante,
                id_soldado=id_soldado,
                especialidad=spec.nombre,
                id_torre=soldado.posicion,
                alcance_efectivo=alcance,
                dano=spec.dano,
                impactos=tuple(impactos),
                recompensa_total=recompensa_ataque,
            )
            self._historial.append(registro)
            ataques.append(registro)
            recompensa_paso += recompensa_ataque

            if self._al_evento is not None:
                objetivos_txt = ", ".join(str(imp.id_maquina) for imp in impactos)
                detalle = (
                    f"Soldado {id_soldado} ({spec.nombre}) en torre {soldado.posicion} "
                    f"atacó a [{objetivos_txt}] por {spec.dano:g} de daño."
                )
                if recompensa_ataque:
                    detalle += f" Recompensa: +{recompensa_ataque}."
                self._al_evento("ataque", detalle)

        self._ultimo_instante = instante
        convoy_eliminado = bool(lista_maquinas) and all(m.eliminada for m in lista_maquinas)
        return ResultadoCombate(
            instante=instante,
            ataques=tuple(ataques),
            eliminadas=tuple(eliminadas),
            recompensa_total=recompensa_paso,
            convoy_eliminado=convoy_eliminado,
        )

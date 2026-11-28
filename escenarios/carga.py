import json
from math import inf, isfinite
from pathlib import Path
from typing import NamedTuple

from algoritmos.dijkstra import Ruta, validar_ruta_inicial
from algoritmos.planificacion import PlanDefensa, planificar_defensa
from dominio.ge import GrafoElevado
from dominio.gm import GrafoLaberinto


class Escenario(NamedTuple):
    ge: GrafoElevado
    gm: GrafoLaberinto
    ruta_inicial: Ruta
    plan_defensivo: PlanDefensa
    configuracion: dict


UNIDADES_DEFENSIVAS = {
    "infanteria": (100, 10, 5, 1),
    "francotirador": (300, 50, 20, 0.5),
    "artillero": (500, 100, 15, 0.2),
}


def _campos(objeto, etiqueta, *nombres):
    if not isinstance(objeto, dict):
        raise ValueError(f"{etiqueta} debe ser un objeto JSON.")
    for nombre in nombres:
        if nombre not in objeto:
            raise ValueError(f"Falta el campo {etiqueta}.{nombre}.")
    return tuple(objeto[nombre] for nombre in nombres)


def _registros(datos, campo, grafo):
    etiqueta = f"{grafo}.{campo}"
    (registros,) = _campos(datos, grafo, campo)
    if not isinstance(registros, list):
        raise ValueError(f"{etiqueta} debe ser una lista de registros.")
    for indice, registro in enumerate(registros):
        (identificador,) = _campos(registro, f"{etiqueta}[{indice}]", "id")
        yield f"{etiqueta}[{identificador!r}]", identificador, registro


def _aplicar(etiqueta, operacion, *args, **kwargs):
    try:
        return operacion(*args, **kwargs)
    except (ValueError, OverflowError) as error:
        mensaje = str(error) if isinstance(error, ValueError) else "Valor numérico fuera de rango."
        raise ValueError(f"{etiqueta}: {mensaje}") from error


def _validar_finitos(valor, etiqueta):
    if isinstance(valor, float) and not isfinite(valor):
        raise ValueError(f"{etiqueta} debe ser finito.")
    if isinstance(valor, dict):
        for nombre, dato in valor.items():
            _validar_finitos(dato, f"{etiqueta}.{nombre}")
    elif isinstance(valor, list):
        for indice, dato in enumerate(valor):
            clave = repr(dato.get("id", indice)) if isinstance(dato, dict) else indice
            _validar_finitos(dato, f"{etiqueta}[{clave}]")


def _numero(valor, etiqueta, *, positivo=False, entero=False):
    tipos = (int,) if entero else (int, float)
    if type(valor) not in tipos or not 0 <= valor < inf or (positivo and valor == 0):
        tipo = "entero" if entero else "número finito"
        rango = "positivo" if positivo else "no negativo"
        raise ValueError(f"{etiqueta} debe ser un {tipo} {rango}.")


def _validar_configuracion(config):
    etiqueta = "configuracion"
    k, d0, alfa, beta, presupuesto, unidades, convoy, helicoptero, reconstruccion = _campos(
        config, etiqueta, "k", "d0", "alfa", "beta", "presupuesto_inicial",
        "unidades_defensivas", "convoy", "helicoptero", "reconstruccion",
    )
    for campo, valor in (("alfa", alfa), ("beta", beta), ("presupuesto_inicial", presupuesto)):
        _numero(valor, f"{etiqueta}.{campo}")

    nombres = ("costo", "dano", "alcance_base", "frecuencia")
    for tipo, valores in UNIDADES_DEFENSIVAS.items():
        seccion = f"{etiqueta}.unidades_defensivas"
        (unidad,) = _campos(unidades, seccion, tipo)
        ruta = f"{seccion}.{tipo}"
        for campo, valor, esperado in zip(nombres, _campos(unidad, ruta, *nombres), valores):
            if type(valor) not in (int, float) or valor != esperado:
                raise ValueError(f"{ruta}.{campo} debe tener el valor {esperado} del enunciado.")

    seccion = f"{etiqueta}.convoy"
    tipos = ("tanques", "camiones", "robots")
    for campo, cantidad in zip(tipos, _campos(convoy, seccion, *tipos)):
        _numero(cantidad, f"{seccion}.{campo}", entero=True)

    seccion = f"{etiqueta}.helicoptero"
    velocidad, costo, usos = _campos(helicoptero, seccion, "velocidad", "costo", "usos")
    _numero(velocidad, f"{seccion}.velocidad", positivo=True)
    _numero(costo, f"{seccion}.costo")
    _numero(usos, f"{seccion}.usos", entero=True)

    seccion = f"{etiqueta}.reconstruccion"
    tiempo, personal = _campos(reconstruccion, seccion, "tiempo", "personal")
    _numero(tiempo, f"{seccion}.tiempo", positivo=True)
    _numero(personal, f"{seccion}.personal", positivo=True, entero=True)
    return k, d0


def _construir(datos):
    ge_json, gm_json, config = _campos(datos, "escenario", "ge", "gm", "configuracion")
    k, d0 = _validar_configuracion(config)
    ge, gm = GrafoElevado(), GrafoLaberinto()
    alturas = {}

    for etiqueta, identificador, posicion in _registros(ge_json, "posiciones", "ge"):
        x, y, tipo = _campos(posicion, etiqueta, "x", "y", "tipo")
        radio = None
        if tipo == "candidato":
            radio, altura = _campos(posicion, etiqueta, "radio_vigilancia", "altura")
            _numero(radio, f"{etiqueta}.radio_vigilancia")
            _numero(altura, f"{etiqueta}.altura")
        _aplicar(etiqueta, ge.agregar_posicion, identificador, x, y, tipo, radio_vigilancia=radio)
        if tipo == "candidato":
            alturas[identificador] = altura

    for etiqueta, identificador, vertice in _registros(gm_json, "vertices", "gm"):
        x, y = _campos(vertice, etiqueta, "x", "y")
        _aplicar(etiqueta, gm.agregar_vertice, identificador, x, y)

    campos_camino = ("origen", "destino", "tiempo_pie", "tiempo_moto")
    for etiqueta, identificador, camino in _registros(ge_json, "caminos", "ge"):
        _aplicar(etiqueta, ge.agregar_camino, identificador, *_campos(camino, etiqueta, *campos_camino))
    for etiqueta, identificador, puente in _registros(ge_json, "puentes", "ge"):
        extremos_y_tiempos = _campos(puente, etiqueta, *campos_camino)
        maxima, actual = _campos(puente, etiqueta, "resistencia_maxima", "resistencia_actual")
        _aplicar(
            etiqueta, ge.agregar_puente, identificador, *extremos_y_tiempos,
            resistencia_maxima=maxima, resistencia_actual=actual,
        )
    for etiqueta, identificador, corredor in _registros(gm_json, "corredores", "gm"):
        campos = _campos(corredor, etiqueta, "origen", "destino", "longitud", "velocidad")
        _aplicar(etiqueta, gm.agregar_corredor, identificador, *campos)

    _aplicar("gm", gm.definir_entrada_salida, *_campos(gm_json, "gm", "entrada", "salida"))
    ruta = _aplicar("Ruta inicial", validar_ruta_inicial, gm)
    plan = _aplicar("Planificación defensiva", planificar_defensa, ge, gm, k, d0)
    return Escenario(ge, gm, ruta, plan, {**config, "alturas": alturas})


def cargar_escenario(ruta):
    """Load and validate a UTF-8 scenario or raise ValueError in Spanish."""
    try:
        contenido = Path(ruta).read_text(encoding="utf-8")
    except (OSError, UnicodeError, TypeError, ValueError) as error:
        raise ValueError(f"No se pudo leer {ruta!s} como archivo UTF-8.") from error

    try:
        datos = json.loads(contenido)
    except json.JSONDecodeError as error:
        raise ValueError(f"JSON inválido en la línea {error.lineno}, columna {error.colno}.") from error
    except (ValueError, RecursionError) as error:
        raise ValueError("JSON inválido: un número o el anidamiento excede el límite.") from error

    try:
        _validar_finitos(datos, "escenario")
        return _construir(datos)
    except RecursionError as error:
        raise ValueError("Escenario inválido: el anidamiento excede el límite.") from error

from collections import defaultdict
from math import hypot

import pygame

from dominio.ge import Puente


CAMINO = (113, 137, 164)
PUENTE = (221, 151, 108)
CORREDOR = (81, 126, 145)
BASE = (243, 174, 104)
CANDIDATA = (167, 178, 201)
TORRE = (226, 153, 241)
ENTRADA = (114, 224, 169)
SALIDA = (255, 143, 160)
ARBOL = (189, 139, 255)
RUTA = (255, 221, 119)
COBERTURA = (73, 211, 194)
FONDO_MAPA = (13, 26, 37)
CUADRICULA = (17, 32, 43)


def encuadrar(puntos, area, radios=()):
    """Fit both graphs to one viewport with a shared scale."""
    limites = list(puntos)
    for x, y, radio in radios:
        limites.extend(((x - radio, y - radio), (x + radio, y + radio)))
    xs, ys = zip(*limites)
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)
    escala = min((area.width - 76) / max(1, x_max - x_min),
                 (area.height - 76) / max(1, y_max - y_min))
    centro_x = (x_min + x_max) / 2
    centro_y = (y_min + y_max) / 2

    def proyectar(vertice):
        return (round(area.centerx + (vertice.x - centro_x) * escala),
                round(area.centery - (vertice.y - centro_y) * escala))

    return proyectar, escala


def _marcas(pantalla, trazo, color, *, lateral=0, salto=15):
    for inicio, fin in zip(trazo, trazo[1:]):
        a, b = pygame.Vector2(inicio), pygame.Vector2(fin)
        largo = a.distance_to(b)
        if largo < 2:
            continue
        direccion = (b - a) / largo
        a += pygame.Vector2(-direccion.y, direccion.x) * lateral
        for paso in range(1, max(2, int(largo)), salto):
            pygame.draw.line(pantalla, color, a + direccion * paso,
                             a + direccion * min(paso + 7, largo), 3)


def _flecha(pantalla, trazo):
    inicio, fin = max(zip(trazo, trazo[1:]), key=lambda par: pygame.Vector2(par[0]).distance_to(par[1]))
    a, b = pygame.Vector2(inicio), pygame.Vector2(fin)
    if a.distance_to(b) < 4:
        return
    direccion = (b - a).normalize()
    punta = a.lerp(b, 0.65) + direccion * 6
    centro = punta - direccion * 13
    lateral = pygame.Vector2(-direccion.y, direccion.x) * 7
    pygame.draw.polygon(pantalla, RUTA, (punta, centro + lateral, centro - lateral))


def _cruza(rectangulo, segmentos):
    return any(rectangulo.clipline(inicio, fin) for inicio, fin in segmentos)


def dibujar_nodo(pantalla, centro, tipo, color):
    x, y = centro
    pygame.draw.circle(pantalla, FONDO_MAPA, centro, 9)
    if tipo == "base":
        pygame.draw.line(pantalla, color, (x - 4, y - 7), (x - 4, y + 7), 2)
        pygame.draw.polygon(pantalla, color, ((x - 3, y - 7), (x + 7, y - 4), (x - 3, y)))
    elif tipo == "torre":
        pygame.draw.polygon(pantalla, color, ((x - 7, y - 7), (x + 7, y - 7),
                            (x + 4, y - 1), (x + 4, y + 7), (x - 4, y + 7), (x - 4, y - 1)))
        for dx in (-4, 3):
            pygame.draw.rect(pantalla, FONDO_MAPA, (x + dx, y - 7, 2, 3))
    elif tipo == "entrada":
        pygame.draw.polygon(pantalla, color, ((x - 5, y - 6), (x + 7, y), (x - 5, y + 6)))
    elif tipo == "salida":
        pygame.draw.rect(pantalla, color, (x - 6, y - 6, 13, 13), 2)
        pygame.draw.rect(pantalla, color, (x - 2, y - 2, 5, 5))
    elif tipo == "ruta":
        pygame.draw.circle(pantalla, RUTA, centro, 7, 3)
    elif tipo == "corredor":
        pygame.draw.circle(pantalla, color, centro, 5, 2)
    else:
        pygame.draw.polygon(pantalla, color, ((x, y - 6), (x + 6, y), (x, y + 6), (x - 6, y)), 2)


class Mapa:
    """Cache the projected geometry of a loaded scenario."""

    def __init__(self, escenario, area):
        self.escenario = escenario
        self.area = area
        ge, gm = escenario.ge, escenario.gm
        vertices = [*ge.posiciones.values(), *gm.vertices.values()]
        torres = [ge.posiciones[i] for i in escenario.plan_defensivo.torres]
        proyectar, self.escala = encuadrar(
            [(v.x, v.y) for v in vertices], area,
            [(v.x, v.y, v.radio_vigilancia) for v in torres],
        )
        self.ge = {i: proyectar(v) for i, v in ge.posiciones.items()}
        self.gm = {i: proyectar(v) for i, v in gm.vertices.items()}
        self.trazos = {}
        grupos = defaultdict(list)
        for red, nodos, aristas in (("GE", self.ge, ge.caminos), ("GM", self.gm, gm.corredores)):
            for identificador, arista in aristas.items():
                extremos = tuple(sorted((nodos[arista.origen], nodos[arista.destino])))
                grupos[extremos].append((red, identificador))

        # Fan out parallel edges while retaining their original IDs.
        for (a, b), llaves in grupos.items():
            dx, dy = b[0] - a[0], b[1] - a[1]
            distancia = hypot(dx, dy)
            for indice, llave in enumerate(llaves):
                if distancia == 0:
                    radio = 9 + 5 * indice
                    self.trazos[llave] = (a, (a[0] - radio, a[1] - radio),
                                          (a[0] + radio, a[1] - radio), a)
                else:
                    offset = (indice - (len(llaves) - 1) / 2) * 16
                    # Separate elevated traces from collinear maze corridors.
                    if llave[0] == "GE":
                        offset += 12
                    medio = ((a[0] + b[0]) / 2 - dy * offset / distancia,
                             (a[1] + b[1]) / 2 + dx * offset / distancia)
                    self.trazos[llave] = (a, medio, b)

        self.segmentos_ruta = []
        for identificador in escenario.ruta_inicial.aristas:
            trazo = self.trazos["GM", identificador]
            self.segmentos_ruta.extend(zip(trazo, trazo[1:]))
        self.ge_sobre_ruta = {
            identificador for identificador, (x, y) in self.ge.items()
            if _cruza(pygame.Rect(x - 10, y - 10, 21, 21), self.segmentos_ruta)
        }

    def dibujar(self, pantalla, fuente, capas):
        escenario = self.escenario
        plan = escenario.plan_defensivo
        recorte = pantalla.get_clip()
        pantalla.set_clip(self.area)
        pantalla.fill(FONDO_MAPA, self.area)
        for x in range(self.area.left + 20, self.area.right, 28):
            pygame.draw.line(pantalla, CUADRICULA, (x, self.area.top), (x, self.area.bottom))
        for y in range(self.area.top + 20, self.area.bottom, 28):
            pygame.draw.line(pantalla, CUADRICULA, (self.area.left, y), (self.area.right, y))
        if capas["Cobertura"]:
            transparencia = pygame.Surface(pantalla.get_size(), pygame.SRCALPHA)
            for identificador in plan.torres:
                centro = self.ge[identificador]
                radio = escenario.ge.posiciones[identificador].radio_vigilancia * self.escala
                if radio > 0:
                    pygame.draw.circle(transparencia, (*COBERTURA, 14), centro, max(1, round(radio)))
                    pygame.draw.circle(transparencia, (*COBERTURA, 108), centro, max(1, round(radio)), 1)
            pantalla.blit(transparencia, (0, 0))

        for identificador, camino in escenario.ge.caminos.items():
            color = (141, 100, 81) if isinstance(camino, Puente) else (67, 88, 108)
            pygame.draw.lines(pantalla, color, False, self.trazos["GE", identificador], 2)
        for identificador in escenario.gm.corredores:
            pygame.draw.lines(pantalla, (50, 85, 99), False, self.trazos["GM", identificador], 2)

        if capas["Árbol mínimo"]:
            for identificador in plan.aristas_te:
                _marcas(pantalla, self.trazos["GE", identificador], ARBOL, lateral=5)
        if capas["Cobertura"]:
            for identificador in plan.corredores_vigilados:
                _marcas(pantalla, self.trazos["GM", identificador], COBERTURA, lateral=8, salto=20)
        if capas["Ruta inicial"]:
            ruta = escenario.ruta_inicial
            for origen, identificador in zip(ruta.vertices, ruta.aristas):
                trazo = self.trazos["GM", identificador]
                if trazo[0] != self.gm[origen]:
                    trazo = trazo[::-1]
                pygame.draw.lines(pantalla, FONDO_MAPA, False, trazo, 7)
                pygame.draw.lines(pantalla, RUTA, False, trazo, 3)
                _flecha(pantalla, trazo)

        ruta_activa = capas["Ruta inicial"]
        vertices_ruta = set(escenario.ruta_inicial.vertices) if ruta_activa else set()
        nodos = []
        for identificador, centro in self.gm.items():
            titulo = str(identificador)
            tipo, color = "corredor", CORREDOR
            if identificador == escenario.gm.entrada:
                tipo, color = "entrada", ENTRADA
                titulo = f"Entrada {identificador}"
            elif identificador == escenario.gm.salida:
                tipo, color = "salida", SALIDA
                titulo = f"Salida {identificador}"
            elif identificador in vertices_ruta:
                tipo, color = "ruta", RUTA
            nodos.append((titulo, centro, tipo, color, False, identificador in vertices_ruta))

        for identificador, centro in self.ge.items():
            tipo = escenario.ge.posiciones[identificador].tipo
            color = BASE if tipo == "base" else CANDIDATA if tipo == "candidato" else CAMINO
            if identificador in plan.torres:
                tipo, color = "torre", TORRE
            desplazado = ruta_activa and identificador in self.ge_sobre_ruta
            nombre = {"base": "Base", "torre": "Torre", "candidato": "Candidata",
                      "helipuerto": "Helipuerto", "transito": "Tránsito"}[tipo]
            titulo = f"{nombre} {identificador}" if desplazado else str(identificador)
            nodos.append((titulo, centro, tipo, color, desplazado, False))
        ocupados = [pygame.Rect(x - 9, y - 9, 19, 19) for _, (x, y), _, _, _, _ in nodos]
        for _, centro, tipo, color, desplazado, prioritario in sorted(nodos, key=lambda nodo: nodo[-1]):
            if desplazado:
                pygame.draw.circle(pantalla, color, centro, 2)
            else:
                dibujar_nodo(pantalla, centro, tipo, color)
        for titulo, (x, y), tipo, color, desplazado, prioritario in sorted(nodos, key=lambda nodo: not nodo[-1]):
            etiqueta = fuente.render(titulo, True, (239, 247, 250))
            caja = etiqueta.get_rect().inflate(12, 4)
            arriba = tipo not in ("corredor", "entrada", "salida", "ruta")
            # Try nearby placements without moving the projected node.
            alternativas = []
            for margen in (12, 25, 40):
                for lado_y in (-1, 1) if arriba else (1, -1):
                    for lado_x in ((0, 1, -1) if desplazado or prioritario else (1, -1, 0)):
                        izquierda = x + margen if lado_x == 1 else x - margen - caja.width
                        if lado_x == 0:
                            izquierda = x - caja.width // 2
                        top = y + margen if lado_y == 1 else y - margen - caja.height
                        alternativas.append(pygame.Rect(izquierda, top, *caja.size).clamp(self.area.inflate(-6, -6)))
            caja = next((r for r in alternativas if r.collidelist(ocupados) == -1
                         and (not ruta_activa or not _cruza(r, self.segmentos_ruta))), alternativas[0])
            ocupados.append(caja.inflate(4, 4))
            if desplazado:
                ancla = (max(caja.left, min(x, caja.right)), max(caja.top, min(y, caja.bottom)))
                pygame.draw.line(pantalla, color, (x, y), ancla)
            pygame.draw.rect(pantalla, (19, 32, 44), caja, border_radius=4)
            pygame.draw.rect(pantalla, color, caja, 1, border_radius=4)
            pantalla.blit(etiqueta, etiqueta.get_rect(center=caja.center))
        pantalla.set_clip(recorte)

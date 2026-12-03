"""Pygame entry point and views backed by the repository scenario."""

from dataclasses import dataclass
from math import dist
from pathlib import Path
from textwrap import wrap

import pygame
from PIL import Image, ImageDraw

from algoritmos.dijkstra import ruta_terrestre
from algoritmos.planificacion import planificar_defensa
from dominio.ge import Puente
from escenarios.carga import Escenario, cargar_escenario
from ui import acciones
from ui.estilo import BLUE, FOREST, GOLD, INK, LINE, MOSS, MUTED, RUST, SIZE, WHITE, Lienzo, fit, font, terrain
from ui.mapa import Mapa


ROOT = Path(__file__).resolve().parents[1]
MODES = ("A pie", "Moto", "Helicóptero")
CAPACITY = (1, 2, 4)
SPECIALTIES = {"infanteria": "Infantería", "francotirador": "Francotirador", "artillero": "Artillero"}
RESULTS = (
    ("Victoria por eliminación", "El convoy quedó sin unidades activas.", 13, 6, 800),
    ("Derrota", "Una máquina viva alcanzó la salida.", 50, 0, 1000),
    ("Victoria por resistencia", "La resistencia sostuvo el corredor durante 300 segundos.", 300, 0, 1000),
)


@dataclass(frozen=True)
class Terreno:
    ruta: Path
    nombre: str
    escenario: Escenario


def seleccionar_json():
    """Open the system file dialog and return the selected path."""
    import tkinter as tk
    from tkinter import filedialog

    ventana = tk.Tk()
    try:
        ventana.withdraw()
        ventana.attributes("-topmost", True)
        return filedialog.askopenfilename(
            parent=ventana, title="Cargar escenario", filetypes=[("Escenarios JSON", "*.json")]
        )
    finally:
        ventana.destroy()


def ruta_texto(vertices):
    return " → ".join(map(str, vertices))


class VistaPlanificacion(Lienzo):
    """Render the shared session and manage navigation and form state."""

    def __init__(self, *, preview=False, directory=ROOT / "escenarios"):
        self.preview = preview
        self.page = "Escenarios"
        self.error = ""
        self.modal = None
        self.escenario = None
        self.terreno = None
        self.catalogo = []
        self.index = 0
        self.grupo = 0
        self.resultado = 0
        self.puente_ejemplo = 0
        self.reloj_ejemplo_activo = False
        self.velocidad_ejemplo = 1
        self.hits = []
        for path in sorted(directory.glob("*.json")):
            try:
                self.catalogo.append(self.leer_terreno(path))
            except ValueError as error:
                self.error = str(error)
        if self.catalogo:
            self.seleccionar(0)

    @staticmethod
    def leer_terreno(path):
        escenario = cargar_escenario(path)
        nombre = escenario.configuracion.get("nombre")
        if not isinstance(nombre, str) or not nombre.strip():
            nombre = path.stem.replace("_", " ").capitalize()
        return Terreno(path, nombre.strip(), escenario)

    @property
    def archivo(self):
        return self.catalogo[self.index].ruta.name if self.escenario is not None else ""

    @property
    def nombre(self):
        return self.catalogo[self.index].nombre if self.escenario is not None else "Sin escenario"

    @property
    def config(self):
        return self.escenario.configuracion

    @property
    def vivo(self):
        """Transport session of the loaded scenario; None in preview mode."""
        if self.preview or self.escenario is None:
            return None
        return acciones.sesion(self.escenario)

    def seleccionar(self, index):
        self.index = index
        self.grupo = index // 2 * 2
        if self.catalogo[index] is not self.terreno:
            self.terreno = self.catalogo[index]
            self.escenario = self.terreno.escenario
        self.base = next(i for i, p in self.escenario.ge.posiciones.items() if p.tipo == "base")
        self.layers = {"GE": True, "GM": True, "Árbol": False, "Ruta": True, "Cobertura": False,
                       "Traslados": True}
        self.focus = None
        self.reset_form()
        self.modal = None
        self.offset = 0
        self.logpage = 0

    def cargar(self, ruta):
        if not ruta:
            return
        try:
            item = self.leer_terreno(Path(ruta).resolve())
        except ValueError as error:
            self.error = str(error)
            return
        for index, existing in enumerate(self.catalogo):
            if existing.ruta == item.ruta:
                self.catalogo[index] = item
                break
        else:
            index = len(self.catalogo)
            self.catalogo.append(item)
        self.error = ""
        self.seleccionar(index)

    def picker(self):
        from tkinter import TclError

        try:
            self.cargar(seleccionar_json())
        except TclError:
            self.error = "No se pudo abrir el selector de archivos JSON."

    def click(self, x, y):
        for (left, top, right, bottom), action, _ in reversed(self.hits):
            if left <= x <= right and top <= y <= bottom:
                self.error = ""
                action()
                return

    def handle(self, event, size):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.click(event.pos[0] * SIZE[0] / size[0], event.pos[1] * SIZE[1] / size[1])
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if self.modal:
                self.close_dialog()
            else:
                self.nav("Escenarios")

    def open_tab(self, page):
        self.nav(page)

    def nav(self, page):
        self.page = page
        self.error = ""
        self.modal = None
        self.logpage = 0

    def status_line(self):
        if self.escenario is None:
            return "Sin escenario cargado"
        if self.page == "Resultado":
            _, _, clock, _, balance = RESULTS[self.resultado]
        elif self.vivo is not None:
            clock, balance = int(self.vivo.reloj.ahora), self.vivo.presupuesto.disponible
        else:
            clock, balance = 0, self.config["presupuesto_inicial"]
        return f"{clock:03} / 300 s     •     {balance:,} cr".replace(",", ".")

    def show(self, name, rows=()):
        self.modal = name
        self.rows = rows
        self.offset = 0

    def close_dialog(self):
        self.modal = None

    def home(self):
        self.title("Archivo de escenarios", "Elige el terreno sobre el que vas a organizar la defensa.")
        self.button(1060, 91, 188, 40, "↑   Importar JSON", self.picker)
        self.box(244, 179, 1004, 356, FOREST, r=7)
        self.mapdraw(700, 180, 548, 354, mini=True)
        self.text(271, 207, "CARTA DEL CORREDOR", 12, GOLD, "mono")
        self.text(269, 258, "La derrota del", 34, WHITE, "serif")
        self.text(269, 304, "General P. Tardo", 43, WHITE, "serif")
        self.text(272, 387, "Dos redes atraviesan el mismo valle.", 17, "#D7E0D4")
        self.text(272, 417, "La resistencia ocupa la red elevada.", 16, "#D7E0D4")
        self.button(272, 463, 245, 46, "Abrir planificación   →",
                    lambda: self.nav("Planificación"), "gold", self.escenario is not None)
        self.text(245, 565, "Terrenos disponibles", 24, INK, "serif")
        if not self.catalogo:
            self.text(245, 628, "Importa un JSON válido para añadir un terreno.", 16, MUTED)
        for i, item in enumerate(self.catalogo[self.grupo:self.grupo + 2], self.grupo):
            x = 244 + (i - self.grupo) * 511
            selected = self.index == i
            self.box(x, 614, 493, 105, "#E5ECDB" if selected else WHITE, "#819A7E" if selected else LINE, 5)
            self.text(x + 17, 627, "SELECCIONADO" if selected else "ESCENARIO", 11, MOSS, "mono")
            self.text(x + 17, 650, item.nombre[:36], 21, INK, "serif")
            scene = item.escenario
            machines = sum(scene.configuracion["convoy"].values())
            self.text(x + 18, 686, f"{len(scene.ge.posiciones)} posiciones GE   ·   "
                      f"{len(scene.gm.vertices)} nodos GM   ·   {machines} máquinas", 13, MUTED)
            self.hits.append(((x, 614, x + 493, 719), lambda i=i: self.seleccionar(i), item.nombre))
        if len(self.catalogo) > 2:
            self.button(1040, 554, 207, 38, "Más escenarios   →", self.next_catalog_page)
        if self.preview:
            for i, (label, action) in enumerate((
                ("Puentes de ejemplo", lambda: self.nav("Puentes")),
                ("Órdenes de ejemplo", lambda: self.nav("Transportes")),
                ("Resultados de ejemplo", lambda: self.nav("Resultado")),
            )):
                self.button(244 + 213 * i, 727, 203, 32, label, action, size=12)

    def next_catalog_page(self):
        self.grupo = self.grupo + 2 if self.grupo + 2 < len(self.catalogo) else 0

    def mapdraw(self, x, y, w, h, *, mini=False):
        self.im.paste(terrain(w, h), (x, y))
        if self.escenario is None:
            return
        scene = self.escenario
        plan = scene.plan_defensivo
        geometry = Mapa(scene, pygame.Rect(x, y, w, h))
        layers = self.layers if not mini else {"GE": True, "GM": True, "Ruta": True}
        if layers.get("Cobertura"):
            overlay = Image.new("RGBA", (w, h))
            draw = ImageDraw.Draw(overlay)
            for tower in plan.torres:
                cx, cy = geometry.ge[tower]
                radius = geometry.escala * scene.ge.posiciones[tower].radio_vigilancia
                draw.ellipse((cx - x - radius, cy - y - radius, cx - x + radius, cy - y + radius),
                             fill=(61, 136, 113, 35), outline=BLUE, width=2)
            self.im.paste(overlay, (x, y), overlay)
        if layers["GM"]:
            for key in scene.gm.corredores:
                covered = layers.get("Cobertura") and key in plan.corredores_vigilados
                self.d.line(geometry.trazos["GM", key], fill=BLUE if covered else "#9D9179", width=5)
        ge = scene.ge if self.vivo is None else self.vivo.ge  # live bridge state
        if layers["GE"]:
            for key, edge in ge.caminos.items():
                color = MOSS if edge.habilitado and getattr(edge, "resistencia_actual", 1) else RUST
                points = geometry.trazos["GE", key]
                for a, b in zip(points, points[1:]):
                    self.dashed(a, b, color)
        if layers.get("Árbol"):
            for key in plan.aristas_te:
                self.d.line(geometry.trazos["GE", key], fill=FOREST, width=4)
        if layers["Ruta"]:
            for key in scene.ruta_inicial.aristas:
                points = geometry.trazos["GM", key]
                self.d.line(points, fill="#936532", width=6)
                self.d.line(points, fill=GOLD, width=3)
        if layers.get("Traslados") and self.vivo is not None:
            self.draw_transfers(geometry)
        if layers["GE"] and not mini:
            for key, edge in ge.caminos.items():
                if isinstance(edge, Puente):
                    points = geometry.trazos["GE", key]
                    nodes = (*geometry.ge.values(), *geometry.gm.values())
                    candidates = (points[1], *((a[0] * .45 + b[0] * .55, a[1] * .45 + b[1] * .55)
                                               for a, b in zip(points, points[1:])))
                    a, b = max(candidates, key=lambda p: min(dist(p, node) for node in nodes))
                    open_bridge = edge.habilitado and edge.resistencia_actual > 0
                    self.box(a - 9, b - 9, 18, 18, WHITE, r=3)
                    self.text(a, b, "Ⅱ" if open_bridge else "×", 13, MOSS if open_bridge else RUST, "bold", "mm")
                    filled = int(18 * edge.resistencia_actual / edge.resistencia_maxima)
                    self.box(a - 9, b + 11, 18, 4, LINE)
                    if filled:
                        self.box(a - 9, b + 11, filled, 4, MOSS if open_bridge else RUST)
        occupied = []
        for net, nodes in (("GM", geometry.gm), ("GE", geometry.ge)):
            if layers[net]:
                for key, (a, b) in nodes.items():
                    self.map_node(net, key, a, b, pygame.Rect(x, y, w, h), mini, occupied)
        self.text(x + 12, y + 10, "N ↑", 12, FOREST, "mono")

    def draw_transfers(self, geometry):
        """Highlight the remaining route of every active trip and the helicopter leg."""
        sesion = self.vivo
        for traslado in sesion.transporte.traslados_activos:
            color = BLUE if traslado.medio == "moto" else GOLD
            for key in traslado.ruta.aristas[traslado.indice:]:
                points = geometry.trazos["GE", key]
                self.d.line(points, fill=WHITE, width=9)
                self.d.line(points, fill=color, width=5)
        flight = sesion.vuelos.vuelo
        if flight is not None and sesion.vuelos.helicoptero.posicion in geometry.ge:
            a = geometry.ge[sesion.vuelos.helicoptero.posicion]
            b = geometry.ge[flight.destino]
            self.dashed(a, b, RUST)
            self.d.ellipse((b[0] - 7, b[1] - 7, b[0] + 7, b[1] + 7), outline=RUST, width=3)

    def dashed(self, a, b, color):
        length = dist(a, b)
        for step in range(0, int(length), 12):
            pair = [tuple(u + (v - u) * p / length for u, v in zip(a, b))
                    for p in (step, min(step + 7, length))]
            self.d.line(pair, fill=color, width=3)

    def map_node(self, net, key, a, b, area, mini, occupied):
        scene = self.escenario
        tower = net == "GE" and key in scene.plan_defensivo.torres
        base = net == "GE" and key == self.base
        entry = net == "GM" and key == scene.gm.entrada
        exit_node = net == "GM" and key == scene.gm.salida
        color = FOREST if net == "GE" else RUST
        if tower or base:
            self.d.polygon([(a - 10, b + 7), (a - 10, b - 6), (a, b - 13),
                            (a + 10, b - 6), (a + 10, b + 7)], fill=color, outline=WHITE, width=2)
            self.d.line((a - 4, b, a + 4, b), fill=GOLD, width=2)
        elif net == "GM":
            self.d.ellipse((a - 6, b - 6, a + 6, b + 6), fill=color, outline=WHITE, width=2)
        else:
            self.box(a - 5, b - 5, 10, 10, color, WHITE)
        if not mini or tower or base or entry or exit_node:
            prefix = "Torre " if tower else "Entrada " if entry else "Salida " if exit_node else ""
            label = prefix + str(key)[:35]
            width = int(font(12, "bold").getlength(label)) + 12
            left = max(area.left + 2, min(area.right - width - 2, a - width // 2))
            rect = pygame.Rect(left, b + 9, min(width, area.width - 4), 19)
            for top in (b + 9, b + 30, b - 35, b + 51):
                rect.top = top
                if area.contains(rect) and rect.collidelist(occupied) == -1:
                    self.box(*rect, WHITE, r=3)
                    self.text(rect.x + 5, rect.y + 2, label, 12, color, "bold")
                    occupied.append(rect.copy())
                    if not mini:
                        self.hits.append(((rect.left, rect.top, rect.right, rect.bottom),
                                          lambda: setattr(self, "focus", (net, key)), label))
                    break
        if not mini:
            self.hits.append(((a - 12, b - 14, a + 12, b + 8),
                              lambda: setattr(self, "focus", (net, key)), str(key)))

    def board(self):
        plan_view = self.page == "Planificación"
        self.title(self.nombre, "Planificación del corredor" if plan_view else "Simulación del corredor")
        if self.escenario is None:
            self.no_scenario()
            return
        if plan_view:
            self.button(1025, 90, 223, 43, "Iniciar simulación   →", self.start, "gold")
        else:
            speed = self.velocidad_ejemplo if self.preview else 1
            self.button(963, 91, 81, 40, f"{speed}×", lambda: self.clock("velocidad", speed * 2 if speed < 4 else 1))
            paused = not self.preview or not self.reloj_ejemplo_activo
            self.button(1053, 91, 195, 40, "▷   Continuar" if paused else "Ⅱ   Pausar",
                        lambda: self.clock("continuar" if paused else "pausar"), "gold")
        self.box(244, 177, 686, 477, WHITE, LINE, 5)
        self.text(261, 185, "Carta topográfica", 21, INK, "serif")
        self.text(262, 216, "□  Red elevada      ●  Laberinto      ║  Puente", 12, MUTED)
        self.text(910, 206, "GE / GM", 12, MUTED, "mono", "rm")
        self.mapdraw(245, 240, 684, 335)
        for i, (key, enabled) in enumerate(self.layers.items()):
            self.button(256 + i * 112, 594, 106, 38, ("✓ " if enabled else "+ ") + key,
                        lambda k=key: self.layers.update({k: not self.layers[k]}),
                        "on" if enabled else "light", size=13)
        self.box(948, 177, 300, 477, WHITE, LINE, 5)
        self.text(966, 195, "Plan de torres" if plan_view else "Estado del convoy", 23, INK, "serif")
        self.plan_panel() if plan_view else self.simulation_panel()
        self.box(244, 670, 1004, 70, "#E5E9DC", r=5)
        self.text(261, 682, "INSPECTOR DEL MAPA", 11, MUTED, "mono")
        self.text(261, 704, self.inspector(), 16)

    def no_scenario(self):
        self.text(246, 199, "Importa un JSON para habilitar esta vista.", 17, MUTED)
        self.button(244, 244, 225, 42, "Volver a escenarios", lambda: self.nav("Escenarios"))

    def inspector(self):
        scene = self.escenario
        if self.focus is None or not self.layers[self.focus[0]]:
            route = scene.ruta_inicial
            return f"Ruta inicial   {ruta_texto(route.vertices)}   ·   {route.costo_total:g} s"[:106]
        net, key = self.focus
        vertex = (scene.ge.posiciones if net == "GE" else scene.gm.vertices)[key]
        if net == "GE":
            role = "torre elegida" if key in scene.plan_defensivo.torres else vertex.tipo
            role = role.replace("transito", "tránsito")
            if vertex.radio_vigilancia is not None:
                role += f" · radio {vertex.radio_vigilancia:g} u · altura {self.config['alturas'][key]:g} u"
        else:
            role = {scene.gm.entrada: "Entrada", scene.gm.salida: "Salida"}.get(key, "Nodo del laberinto")
        return f"{net} · {key}   ({vertex.x:g}, {vertex.y:g})   ·   {role}"[:106]

    def plan_panel(self):
        scene = self.escenario
        plan = scene.plan_defensivo
        k = self.config["k"]
        self.text(966, 246, "LÍMITE DE TORRES", 12, MUTED, "mono")
        self.text(967, 269, k, 37, INK, "serif")
        self.button(1130, 271, 43, 36, "−", lambda: self.update_k(-1), active=k > 1)
        self.button(1181, 271, 43, 36, "+", lambda: self.update_k(1))
        total = sum(edge.longitud for edge in scene.gm.corredores.values())
        covered = plan.longitud_total
        self.text(966, 335, "Longitud vigilada", 15, MUTED)
        self.text(966, 362, f"{covered:g} / {total:g} u", 24, FOREST, "bold")
        self.box(966, 405, 257, 7, "#DCDFD1", r=3)
        if covered:
            self.box(966, 405, 257 * covered / total, 7, MOSS, r=3)
        self.text(966, 442, "TORRES ELEGIDAS", 12, MUTED, "mono")
        for i, tower in enumerate(plan.torres[:3]):
            self.text(966, 470 + i * 26, f"Torre {tower}", 15)
        if len(plan.torres) > 3:
            self.text(966, 550, f"+ {len(plan.torres) - 3} en el detalle", 13, MUTED)
        if not plan.torres:
            self.text(966, 470, "Ninguna candidata aporta cobertura.", 13, MUTED)
        self.button(966, 596, 262, 37, "Ver cálculo del árbol", self.tree_details)

    def update_k(self, delta):
        scene = self.escenario
        k = max(1, self.config["k"] + delta)
        plan = planificar_defensa(scene.ge, scene.gm, k, self.config["d0"])
        self.escenario = scene._replace(plan_defensivo=plan, configuracion={**self.config, "k": k})

    def tree_details(self):
        scene = self.escenario
        scores = []
        plan = planificar_defensa(scene.ge, scene.gm, self.config["k"], self.config["d0"],
                                  registrar_torre=lambda *values: scores.append(values))
        rows = [f"Kruskal · componente accesible desde {self.base}",
                "Peso del árbol: tiempo a pie · empate por ID del camino."]
        for key in plan.aristas_te:
            edge = scene.ge.caminos[key]
            rows.append(f"{key} · {edge.origen} — {edge.destino} · {edge.tiempo_pie:g} s a pie")
        d0 = self.config["d0"]
        rows.extend(f"Torre {key} · +{length:g} u / (1 + {time:g} / {d0:g}) = {score:.2f}"
                    for key, length, time, score in scores)
        rows.extend((f"Corredores vigilados: {', '.join(map(str, plan.corredores_vigilados)) or 'ninguno'}",
                     f"Cobertura total: {plan.longitud_total:g} u"))
        self.show("Cálculo del árbol", rows)

    def start(self):
        self.nav("Simulación")
        self.notice(acciones.iniciar_simulacion(self.escenario))

    def clock(self, command, speed=1):
        if self.preview and command != "avanzar":
            if command == "velocidad":
                self.velocidad_ejemplo = speed
            else:
                self.reloj_ejemplo_activo = command == "continuar"
            return
        self.notice(acciones.controlar_reloj(self.escenario, command, speed), "Reloj lógico")

    def simulation_panel(self):
        scene = self.escenario
        total = sum(self.config["convoy"].values())
        self.text(966, 247, "MÁQUINAS DEL CONVOY", 12, MUTED, "mono")
        self.text(966, 272, f"{total} / {total}", 35, INK, "serif")
        self.text(966, 339, "RUTA INICIAL", 12, MUTED, "mono")
        for i, line in enumerate(wrap(ruta_texto(scene.ruta_inicial.vertices), 27)[:3]):
            self.text(966, 367 + i * 21, line, 15)
        self.text(966, 444, "Personal en traslado", 15, MUTED)
        moving = 0 if self.vivo is None else sum(
            s.estado == "transito" for s in self.vivo.transporte.soldados.values())
        self.text(966, 471, f"{moving} soldados", 21, INK, "bold")
        self.button(966, 543, 262, 38, "Ver unidades del convoy", self.convoy_details)
        self.button(966, 596, 262, 37, "Avanzar 1 segundo", lambda: self.clock("avanzar"),
                    active=not self.preview or not self.reloj_ejemplo_activo)
        if self.preview:
            self.button(1048, 142, 200, 28, "Ver resultados de ejemplo",
                        lambda: self.nav("Resultado"), size=12)

    def convoy_details(self):
        names = {"tanques": "Tanques", "camiones": "Camiones", "robots": "Robots"}
        rows = [f"{names[key]}   ·   {count} en la formación inicial"
                for key, count in self.config["convoy"].items() if count]
        self.show("Unidades del convoy", rows or ["El escenario no incluye máquinas."])

    def notice(self, message, title="Acción pendiente"):
        if message:
            self.show(title, [message])

    def personnel(self):
        self.title("Personal de la base", "Cada incorporación aparece en la base. Desde Transportes puedes asignarle un destino.")
        if self.escenario is None:
            self.no_scenario()
            return
        for i, (key, name) in enumerate(SPECIALTIES.items()):
            x = 244 + i * 339
            color = (MOSS, BLUE, RUST)[i]
            unit = self.config["unidades_defensivas"][key]
            self.box(x, 192, 325, 290, WHITE, LINE, 5)
            self.box(x, 192, 325, 7, color)
            self.text(x + 20, 223, ("I", "II", "III")[i], 29, color, "serif")
            self.text(x + 20, 276, name, 25, INK, "serif")
            self.text(x + 20, 334, f"Daño {unit['dano']}   ·   Alcance {unit['alcance_base']} u", 15)
            self.text(x + 20, 364, f"Un ataque cada {1 / unit['frecuencia']:g} s", 15, MUTED)
            self.button(x + 18, 413, 289, 44, f"Comprar   ·   {unit['costo']} cr",
                        lambda k=key: self.purchase_form(k), "green")
        self.text(245, 515, "Lista de personal", 24, INK, "serif")
        if self.preview:
            for i, (_, label) in enumerate(self.example_soldiers()):
                self.box(244, 562 + i * 42, 1004, 39, WHITE, LINE, 4)
                self.text(255, 572 + i * 42, f"{label} · {self.base} · Disponible", 14)
        elif self.vivo is None or not self.vivo.transporte.soldados:
            self.text(247, 574, "Todavía no hay soldados en la base.", 16, MUTED)
        else:
            soldiers = sorted(self.vivo.transporte.soldados.items(), key=lambda item: (not isinstance(item[0], int), item[0] if isinstance(item[0], int) else 0, str(item[0])))
            for i, (key, soldier) in enumerate(soldiers[:4]):
                self.box(244, 562 + i * 42, 1004, 39, WHITE, LINE, 4)
                self.text(255, 572 + i * 42, f"{key} · {SPECIALTIES[soldier.especialidad]} · "
                          f"{soldier.posicion or 'en tránsito'} · {soldier.estado.capitalize()}", 14)
            if len(soldiers) > 4:
                self.text(247, 733, f"… y {len(soldiers) - 4} más", 14, MUTED)

    def purchase_form(self, key):
        unit = self.config["unidades_defensivas"][key]
        self.show("Confirmar compra", [f"{SPECIALTIES[key]} · {unit['costo']} créditos",
                                       f"Posición de incorporación: {self.base}"])
        self.confirm = lambda: self.notice(acciones.comprar(self.escenario, key), "Resultado de la compra")

    def reset_form(self):
        self.origin = self.base
        self.dest = next(iter(self.escenario.plan_defensivo.torres), self.base)
        self.mode = 0
        self.selected = []

    def example_soldiers(self):
        """Provide selectable rows for the isolated visual preview."""
        return ((1, "01 · Infantería"), (2, "02 · Francotirador"), (3, "03 · Artillero"))

    def available_soldiers(self):
        if self.preview and self.origin == self.base:
            return self.example_soldiers()
        if self.vivo is None:
            return ()
        ready = [(key, f"{str(key).zfill(2)} · {SPECIALTIES[s.especialidad]}")
                 for key, s in self.vivo.transporte.soldados.items()
                 if s.posicion == self.origin and s.estado in ("base", "torre", "detenido")]
        return tuple(sorted(ready, key=lambda item: (not isinstance(item[0], int), item[0] if isinstance(item[0], int) else 0, str(item[0]))))[:7]

    def set_mode(self, mode):
        self.mode = mode
        self.selected = []

    def positions(self, field):
        self.show("Elegir recogida" if field == "origin" else "Elegir destino")
        self.position_field = field

    def choose_position(self, key):
        setattr(self, self.position_field, key)
        if self.position_field == "origin":
            self.selected = []
        self.close_dialog()

    def transport(self):
        self.title("Orden de traslado", "Elige el medio, las posiciones y los soldados que viajarán juntos.")
        if self.escenario is None:
            self.no_scenario()
            return
        for i, mode in enumerate(MODES):
            self.button(244 + i * 198, 177, 190, 43, mode, lambda i=i: self.set_mode(i),
                        "green" if self.mode == i else "light")
        self.box(244, 245, 640, 453, WHITE, LINE, 5)
        for i, (label, field) in enumerate((("RECOGIDA", "origin"), ("DESTINO", "dest"))):
            x = 265 + i * 300
            self.text(x, 266, label, 12, MUTED, "mono")
            self.button(x, 294, 277, 44, f"{getattr(self, field)}   ›",
                        lambda field=field: self.positions(field))
        self.text(265, 369, "Personal en recogida", 20, INK, "serif")
        available = self.available_soldiers()
        if not available:
            self.text(265, 419, "Todavía no hay soldados en la base." if self.origin == self.base
                      else "Todavía no hay soldados en esta posición.", 15, MUTED)
        for i, (key, label) in enumerate(available):
            enabled = key in self.selected
            self.button(265, 409 + i * 39, 597, 34, ("✓   " if enabled else "+   ") + label,
                        lambda key=key: self.toggle_soldier(key), "on" if enabled else "light")
        self.box(905, 245, 343, 453, "#E3E9D9", LINE, 5)
        self.text(926, 268, "Resumen de la orden", 23, INK, "serif")
        helicopter = self.config["helicoptero"]
        helicopter_mode = self.mode == 2
        lines = [f"{len(self.selected)} / {CAPACITY[self.mode]} soldados",
                 f"{helicopter['costo'] if helicopter_mode else 0} créditos",
                 f"{helicopter['usos']} vuelos disponibles" if helicopter_mode else "Traslado terrestre",
                 "3 cupos en destino" if self.dest in self.escenario.plan_defensivo.torres
                 else "Posición sin límite de torre"]
        for i, line in enumerate(lines):
            self.text(926, 334 + i * 37, line, 16)
        path = self.transfer_route()
        self.text(926, 508, "RUTA PREVISTA", 12, MUTED, "mono")
        for i, line in enumerate(wrap(path, 32)[:3]):
            self.text(926, 535 + i * 22, line, 15)
        self.button(925, 622, 302, 48, "Confirmar traslado   →", self.dispatch, "gold")
        self.button(244, 708, 263, 33, "Ver traslados en curso", self.pending_transfers)
        self.button(519, 708, 174, 33, "Cancelar orden", self.reset_form)
        if self.preview:
            self.button(705, 708, 160, 33, "Orden inválida", self.invalid_example)

    def toggle_soldier(self, key):
        if key in self.selected:
            self.selected.remove(key)
        elif len(self.selected) < CAPACITY[self.mode]:
            self.selected.append(key)

    def transfer_route(self):
        if self.origin == self.dest:
            return "Elige posiciones diferentes."
        ge = self.escenario.ge
        if self.mode == 2:
            a, b = ge.posiciones[self.origin], ge.posiciones[self.dest]
            time = dist((a.x, a.y), (b.x, b.y)) / self.config["helicoptero"]["velocidad"]
            return f"{self.origin} → {self.dest} · {time:.1f} s"
        route = ruta_terrestre(ge, self.origin, self.dest, ("pie", "moto")[self.mode])
        if route is None:
            return "Sin conexión terrestre habilitada."
        return f"{ruta_texto(route.vertices)} · {route.costo_total:g} s"

    def dispatch(self):
        if self.origin == self.dest:
            self.show("Orden inválida", ["Elige posiciones diferentes para la recogida y el destino."])
            return
        if self.preview:
            if not self.selected:
                self.invalid_example()
            else:
                self.pending_transfers()
            return
        message = acciones.confirmar_traslado(
            self.escenario, self.origin, self.dest, MODES[self.mode], tuple(self.selected),
        )
        if not message.startswith("Orden rechazada"):
            self.selected = []
        self.notice(message, "Resultado de la orden")

    def invalid_example(self):
        self.show("Orden inválida", ["Selecciona al menos un soldado disponible para este medio."])

    def pending_transfers(self):
        if self.preview:
            rows = ["Moto · 2 soldados · Base → C1 · próxima llegada en 3 s"]
        else:
            rows = self.live_transfers()
        self.show("Traslados en curso", rows)

    def live_transfers(self):
        """Describe active trips, the flight, stopped groups and bridge works."""
        sesion = self.vivo
        now = sesion.reloj.ahora
        rows = [f"Traslado {t.id_traslado} · {'moto' if t.medio == 'moto' else 'a pie'} · soldados "
                f"{list(t.ids)} · {t.origen} → {t.destino} · llega al próximo punto en "
                f"{t.llegada_tramo - now:.1f} s" for t in sesion.transporte.traslados_activos]
        flight = sesion.vuelos.vuelo
        if flight is not None:
            rows.append(f"Vuelo {flight.id_vuelo} · soldados {flight.pendientes} · hacia {flight.destino} · "
                        f"aterriza en {flight.llegada - now:.1f} s")
        rows.extend(f"Detenido · traslado {t.id_traslado} · soldados {list(t.ids)} · esperan ruta hacia {t.destino}"
                    for t in sesion.transporte.detenidos)
        rows.extend(f"Obra · puente {key} · termina en {end - now:.1f} s con {list(workers)}"
                    for key, (end, workers) in sesion.puentes.obras.items())
        return rows or ["Sin traslados pendientes."]

    def bridges(self):
        self.title("Estado de los puentes", "Cada cruce completo en moto consume un punto de resistencia. A pie se conserva.")
        if self.escenario is None:
            self.no_scenario()
            return
        ge = self.escenario.ge if self.vivo is None else self.vivo.ge
        works = {} if self.vivo is None else self.vivo.puentes.obras
        bridges = [(key, edge) for key, edge in ge.caminos.items() if isinstance(edge, Puente)]
        start = self.logpage * 4
        if not bridges:
            self.text(245, 218, "Este escenario no tiene puentes.", 18)
        for j, (key, edge) in enumerate(bridges[start:start + 4]):
            y = 190 + j * 108
            hp = edge.resistencia_actual
            state = "Habilitado" if hp and edge.habilitado else "Colapsado"
            if key in works:
                state = f"En obra · faltan {works[key][0] - self.vivo.reloj.ahora:.0f} s"
            if self.preview and start + j == 0:
                hp = 0
                state = "Colapsado" if self.puente_ejemplo == 0 else "En obra · faltan 12 s"
            self.box(244, y, 1004, 95, WHITE, LINE, 5)
            self.text(263, y + 14, f"{key} · {edge.origen}  ↔  {edge.destino}", 21, INK, "serif")
            self.text(264, y + 54, state, 15, MOSS if state == "Habilitado" else RUST, "bold")
            self.text(590, y + 30, f"Resistencia   {hp} / {edge.resistencia_maxima}", 16)
            self.button(999, y + 24, 221, 44, "Asignar reconstrucción",
                        lambda key=key, state=state: self.repair_form(key, state))
        if len(bridges) > 4:
            self.button(1002, 645, 243, 38, "Otros puentes   →",
                        lambda: setattr(self, "logpage", self.logpage + 1 if start + 4 < len(bridges) else 0))
        settings = self.config["reconstruccion"]
        self.text(246, 701, f"Obra por puente  ·  {settings['personal']} persona(s) de la base "
                  f"durante {settings['tiempo']:g} s.", 15, MUTED)
        if self.preview:
            self.button(1000, 700, 245, 37, "Alternar colapsado / en obra",
                        lambda: setattr(self, "puente_ejemplo", 1 - self.puente_ejemplo), size=12)

    def repair_form(self, key, state):
        settings = self.config["reconstruccion"]
        rows = [f"Puente {key} · {state}",
                f"Requiere {settings['personal']} persona(s) de la base durante {settings['tiempo']:g} s."]
        self.show("Solicitar reconstrucción", rows)
        self.confirm = lambda: self.notice(acciones.solicitar_reconstruccion(self.escenario, key),
                                           "Resultado de la reconstrucción")

    def journal(self):
        self.title("Bitácora de campo", "Las decisiones más recientes aparecen primero. El tiempo corresponde al reloj lógico.")
        messages = self.journal_rows()
        for i, msg in enumerate(messages[:13]):
            self.box(244, 186 + i * 42, 1004, 39, WHITE, LINE, 4)
            self.text(255, 196 + i * 42, fit(msg, 975, 14), 14)
        if len(messages) > 13:
            self.text(247, 733, f"Se muestran los 13 eventos más recientes de {len(messages)}.", 13, MUTED)
        if not messages:
            self.text(247, 198, "Sin eventos. Carga un escenario para comenzar.", 16, MUTED)

    def journal_rows(self):
        """Newest first: what happened and why routes or structures changed."""
        if self.preview:
            messages = ["003 s     Ejemplo · Puente colapsado.",
                        "001 s     Ejemplo · Traslado en espera."]
        else:
            messages = []
        if self.vivo is not None:
            messages = [f"{event.instante:05.1f} s   {event.detalle}"
                        for event in reversed(self.vivo.transporte.eventos)]
        if self.escenario:
            messages.append(f"000 s     Escenario validado. Ruta inicial disponible · {self.archivo}")
        return messages

    def result(self):
        name, reason, time, eliminated, balance = RESULTS[self.resultado]
        self.title("Parte de cierre", "Prueba visual · datos de ejemplo")
        self.box(244, 185, 1003, 282, FOREST, r=6)
        self.text(272, 216, "RESULTADO DEL CORREDOR", 12, GOLD, "mono")
        self.text(270, 268, name, 43, WHITE, "serif")
        self.text(274, 358, reason, 19, WHITE)
        for i, (label, value) in enumerate((
            ("TIEMPO", f"{time} s"), ("MÁQUINAS ELIMINADAS", f"{eliminated} / 6"),
            ("SALDO FINAL", f"{balance} cr"),
        )):
            x = 244 + i * 339
            self.box(x, 495, 325, 105, WHITE, LINE, 5)
            self.text(x + 18, 513, label, 12, MUTED, "mono")
            self.text(x + 18, 542, value, 28, INK, "serif")
        self.button(244, 643, 250, 48, "Consultar bitácora", lambda: self.nav("Bitácora"))
        self.button(516, 643, 250, 48, "Volver a escenarios", lambda: self.nav("Escenarios"), "gold")
        self.button(789, 643, 250, 48, "Siguiente resultado   →",
                    lambda: setattr(self, "resultado", (self.resultado + 1) % len(RESULTS)))

    def dialog(self):
        shade = Image.new("RGBA", self.im.size, (14, 33, 24, 130))
        self.im.paste(shade, (0, 0), shade)
        self.hits = []
        x, y = 320, 135
        self.box(x, y, 715, 518, WHITE, LINE, 8)
        self.text(x + 25, y + 26, self.modal, 29, INK, "serif")
        self.button(x + 640, y + 24, 48, 36, "×", self.close_dialog)
        if self.preview:
            self.text(x + 27, y + 72, "PRUEBA VISUAL · DATOS DE EJEMPLO", 11, RUST, "mono")
        if self.modal in ("Elegir recogida", "Elegir destino"):
            items = tuple(self.escenario.ge.posiciones.items())
            for i, (key, position) in enumerate(items[self.offset:self.offset + 8]):
                role = "tránsito" if position.tipo == "transito" else position.tipo
                self.button(x + 27, y + 98 + i * 40, 660, 34, f"{key}   ·   {role}",
                            lambda key=key: self.choose_position(key))
            self.dialog_pages(len(items))
            return
        rows = [line for text in self.rows for line in wrap(text, 75)]
        for i, row in enumerate(rows[self.offset:self.offset + 8]):
            self.text(x + 27, y + 98 + i * 39, row, 15)
        if self.modal in ("Confirmar compra", "Solicitar reconstrucción"):
            self.button(x + 27, y + 443, 150, 38, "Cancelar", self.close_dialog)
            self.button(x + 191, y + 443, 150, 38, "Confirmar", self.confirm, "gold")
        elif len(rows) > 8:
            self.dialog_pages(len(rows))
        else:
            self.button(x + 27, y + 443, 150, 38, "Volver", self.close_dialog)

    def dialog_pages(self, count):
        self.button(347, 578, 150, 38, "←  Anterior", lambda: self.turn_page(-8), active=self.offset > 0)
        self.button(511, 578, 150, 38, "Siguiente  →", lambda: self.turn_page(8), active=self.offset + 8 < count)
        self.button(837, 578, 150, 38, "Volver", self.close_dialog)

    def turn_page(self, delta):
        self.offset += delta


def paint(screen, view):
    """Present the same logical canvas used by hit testing."""
    frame = view.render()
    surface = pygame.image.frombytes(frame.tobytes(), frame.size, "RGB")
    screen.blit(pygame.transform.smoothscale(surface, screen.get_size()), (0, 0))


def run_game(*, preview=False):
    pygame.display.init()
    try:
        screen = pygame.display.set_mode((960, 640))
        pygame.display.set_caption("General P Tardo")
        clock = pygame.time.Clock()
        view = VistaPlanificacion(preview=preview)
        paint(screen, view)
        pygame.display.flip()
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                else:
                    view.handle(event, screen.get_size())
                    if event.type in (pygame.MOUSEBUTTONDOWN, pygame.KEYDOWN, pygame.WINDOWEXPOSED):
                        paint(screen, view)
                        pygame.display.flip()
            clock.tick(60)
    finally:
        pygame.quit()

"""Drawing primitives and topographic styling adapted from the prototype."""

import math
import random
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).parent
SIZE = (1280, 800)
PAPER = "#F5F1E6"
INK = "#223B32"
FOREST = "#173D33"
MOSS = "#476553"
LINE = "#C8C9B7"
MUTED = "#56685B"
WHITE = "#FFFDF4"
GOLD = "#F5BE59"
RUST = "#AE5137"
BLUE = "#326B73"
FONTS = {"sans": "DejaVuSans", "bold": "DejaVuSans-Bold",
         "serif": "DejaVuSerif", "mono": "DejaVuSansMono"}
THEMES = {
    "gold": (GOLD, INK, GOLD),
    "green": (FOREST, WHITE, FOREST),
    "light": (WHITE, INK, LINE),
    "on": ("#DBE7D4", FOREST, "#879E86"),
}
TABS = (
    ("Escenarios", "▤", "home"), ("Planificación", "◇", "board"),
    ("Simulación", "▷", "board"), ("Personal", "♙", "personnel"),
    ("Transportes", "⇄", "transport"), ("Puentes", "≈", "bridges"),
    ("Bitácora", "≡", "journal"),
)
PAGES = {name: handler for name, _, handler in TABS} | {"Resultado": "result"}


@lru_cache(None)
def font(size, style="sans"):
    return ImageFont.truetype(str(ROOT / "tipos" / f"{FONTS[style]}.ttf"), size)


@lru_cache(10)
def terrain(width, height):
    image = Image.new("RGB", (width, height), "#E5E7CF")
    draw = ImageDraw.Draw(image)
    rng = random.Random(28)
    # Nest contour lines around irregular hill profiles.
    hills = ((-.09, .34, .42), (.92, .95, .49), (.48, -.24, .52), (.48, .67, .13), (1.09, .15, .29))
    colors = ("#DDE2C7", "#D5DDBE", "#CBD6B4")
    for cx, cy, radius in hills:
        for level in range(15, 0, -1):
            points = []
            for step in range(121):
                angle = math.tau * step / 120
                distance = radius * width * level / 15 * (
                    1 + .09 * math.sin(3 * angle + cx * 8) + .06 * math.cos(5 * angle + cy)
                )
                points.append((cx * width + math.cos(angle) * distance,
                               cy * height + math.sin(angle) * distance * .68))
            draw.polygon(points, fill=colors[(15 - level) // 5], outline="#B7C4A4")
    for x in range(0, width, 45):
        draw.line((x, 0, x, height), fill="#C9CEB8")
    for y in range(0, height, 45):
        draw.line((0, y, width, y), fill="#C9CEB8")
    for _ in range(width * height // 125):
        draw.point((rng.randrange(width), rng.randrange(height)), fill="#B4BFA7")
    for fx, fy in ((.14, .16), (.77, .78), (.61, .12), (.08, .78)):
        for _ in range(12):
            x = fx * width + rng.randrange(-25, 26)
            y = fy * height + rng.randrange(-17, 18)
            draw.line((x - 3, y, x, y - 5, x + 3, y), fill="#97A78B")
    return image


def fit(label, width, size, style="sans"):
    label = str(label)
    selected = font(size, style)
    if selected.getlength(label) <= width:
        return label
    label = label[:width]
    while label and selected.getlength(label + "…") > width:
        label = label[:-1]
    return label + "…"


class Lienzo:
    def text(self, x, y, label, size=16, color=INK, style="sans", anchor=None):
        self.d.text((x, y), str(label), font=font(size, style), fill=color, anchor=anchor)

    def box(self, x, y, w, h, color, outline=None, r=0):
        self.d.rounded_rectangle((x, y, x + w, y + h), r, fill=color, outline=outline, width=1)

    def button(self, x, y, w, h, label, action, theme="light", active=True, size=14):
        bg, fg, edge = THEMES[theme] if active else ("#E4E3D8", "#777D71", "#D1D2C5")
        self.box(x, y, w, h, bg, edge, 5)
        self.text(x + w / 2, y + h / 2, fit(label, w - 12, size, "bold"), size, fg, "bold", "mm")
        if active:
            self.hits.append(((x, y, x + w, y + h), action, label))

    def render(self):
        self.im = Image.new("RGB", SIZE, PAPER)
        self.d = ImageDraw.Draw(self.im)
        self.hits = []
        self.sidebar()
        self.text(244, 25, "RESISTENCIA   /   " + self.page.upper(), 12, MUTED, "mono")
        self.text(1245, 29, self.status_line(), 14, FOREST, "mono", "ra")
        self.d.line((242, 58, 1248, 58), fill=LINE)
        getattr(self, PAGES[self.page])()
        if self.preview:
            self.text(246, 771, "PRUEBA VISUAL · DATOS DE EJEMPLO", 12, RUST, "mono")
        if self.error and not self.modal:
            self.box(240, 745, 1010, 42, "#F8D9C8", "#D5967B", 5)
            self.text(252, 757, fit(self.error, 980, 14), 14, "#733720")
        if self.modal:
            self.dialog()
        return self.im

    def sidebar(self):
        self.box(0, 0, 212, SIZE[1], FOREST)
        self.d.polygon([(29, 32), (49, 22), (70, 32), (70, 55), (49, 68), (29, 55)], outline=GOLD, width=2)
        self.d.line([(35, 51), (44, 39), (49, 45), (54, 35), (65, 52)], fill=GOLD, width=3)
        self.text(80, 29, "P. TARDO", 21, WHITE, "bold")
        self.text(81, 55, "RESISTENCIA", 11, "#CCDAC8", "mono")
        self.text(22, 116, "MESA DE MANDO", 11, "#AABDAA", "mono")
        for i, (name, icon, _) in enumerate(TABS):
            y = 147 + i * 58
            selected = self.page == name
            if selected:
                self.box(12, y, 188, 45, "#35594A", r=5)
                self.box(12, y + 9, 3, 27, GOLD)
            self.text(24, y + 13, icon, 19, GOLD if selected else "#AABDAA")
            self.text(54, y + 13, name, 15, WHITE, "bold" if selected else "sans")
            self.hits.append(((12, y, 200, y + 45), lambda name=name: self.open_tab(name), name))
        self.text(24, 726, "General P. Tardo", 17, WHITE, "serif")
        self.text(24, 755, "ARCHIVO DE CAMPO", 11, "#AABDAA", "mono")

    def title(self, title, subtitle):
        self.text(243, 76, fit(title, 765, 36, "serif"), 36, INK, "serif")
        self.text(246, 130, subtitle, 15, MUTED)

"""Vues de dessus propres à chaque modèle de la collection, dessinées d'après ses photos.

Une fiche est reconnue à son nom exact (sans accents ni casse). L'avant est en haut.
Les dimensions sont approximatives, en centimètres.
"""
from search import normalize

TYRE, BLACK, STEEL, GLASS = "#222622", "#1c1e1f", "#55595c", "#cfe6f0"


class _Pen:
    """Trace en proportions (0 à 1) de la largeur et de la longueur."""

    def __init__(self, w, h):
        self.w, self.h, self.shapes = w, h, []

    def rect(self, x, y, width, height, color):
        self.shapes.append(("rect", x * self.w, y * self.h, width * self.w, height * self.h, color))

    def disc(self, x, y, width, height, color):
        self.shapes.append(("ellipse", x * self.w, y * self.h, width * self.w, height * self.h, color))

    def poly(self, color, *points):
        self.shapes.append(("polygon", [(x * self.w, y * self.h) for x, y in points], color))

    def line(self, x1, y1, x2, y2, color, thickness=0.5):
        self.shapes.append(("line", x1 * self.w, y1 * self.h, x2 * self.w, y2 * self.h, color, thickness))

    def wheels(self, y, height, width, rim=None, inset=0.0):
        """Une paire de roues ; la jante dépasse à peine sur le flanc."""
        for x, edge in ((inset, inset), (1 - inset - width, 1 - inset - width * 0.2)):
            self.rect(x, y, width, height, TYRE)
            for i in range(1, 5):  # crampons
                self.line(x, y + i * height / 5, x + width, y + i * height / 5, "#4a4f4a", 0.2)
            if rim:
                self.rect(edge, y + height * 0.3, width * 0.2, height * 0.4, rim)


def _john_deere(p, body="#367c2b", linkage=False, beacon=False):
    yellow = "#f4d21f"
    p.wheels(0.56, 0.4, 0.26, yellow)
    p.wheels(0.15, 0.26, 0.21, yellow, 0.03)
    if linkage:  # relevage avant et triangle rouge
        p.line(0.38, 0.09, 0.38, 0.01, body, 0.7)
        p.line(0.62, 0.09, 0.62, 0.01, body, 0.7)
        p.poly("#d8432a", (0.42, 0.04), (0.5, 0), (0.58, 0.04))
    else:  # masses avant
        p.rect(0.28, 0, 0.44, 0.09, body)
    p.poly(body, (0.35, 0.08), (0.65, 0.08), (0.69, 0.5), (0.31, 0.5))
    p.line(0.37, 0.14, 0.34, 0.47, yellow, 0.3)
    p.line(0.63, 0.14, 0.66, 0.47, yellow, 0.3)
    p.rect(0.38, 0.09, 0.24, 0.03, "#dfe3e6")  # phares
    p.rect(0.22, 0.56, 0.16, 0.34, body)  # ailes
    p.rect(0.62, 0.56, 0.16, 0.34, body)
    p.disc(0.66, 0.4, 0.09, 0.05, BLACK)  # échappement
    p.rect(0.26, 0.49, 0.48, 0.38, BLACK)
    p.rect(0.3, 0.515, 0.4, 0.33, body)  # toit
    p.rect(0.36, 0.56, 0.28, 0.22, "#4a9638")
    if beacon:
        p.disc(0.3, 0.52, 0.09, 0.05, "#ffb000")
    p.rect(0.43, 0.9, 0.14, 0.08, STEEL)


def _jd8370(p):
    _john_deere(p)


def _jd6210(p):
    _john_deere(p, linkage=True, beacon=True)


def _jd6125(p):
    _john_deere(p, body="#2f7027", linkage=True, beacon=True)


def _manitou(p):
    red, grey = "#d8201f", "#6b7075"
    p.wheels(0.3, 0.2, 0.24, "#aeb4b8")
    p.wheels(0.74, 0.2, 0.24, "#aeb4b8")
    p.poly(red, (0.2, 0.3), (0.8, 0.3), (0.82, 0.98), (0.18, 0.98))
    p.rect(0.21, 0.48, 0.34, 0.3, grey)  # cabine à gauche
    p.rect(0.25, 0.51, 0.26, 0.24, GLASS)
    p.rect(0.58, 0.22, 0.17, 0.72, red)  # flèche
    p.line(0.665, 0.34, 0.665, 0.66, "#ffffff", 0.7)
    p.rect(0.54, 0.16, 0.2, 0.08, BLACK)
    p.poly(BLACK, (0.1, 0), (0.9, 0), (0.83, 0.17), (0.17, 0.17))  # godet
    p.rect(0.18, 0.03, 0.64, 0.09, "#3d4043")


def _jd_trailer(p):
    green, yellow = "#2fa32a", "#f4d21f"
    p.line(0.5, 0.2, 0.5, 0.02, yellow, 0.9)
    p.disc(0.43, 0, 0.14, 0.05, yellow)
    p.wheels(0.52, 0.19, 0.13, yellow)
    p.wheels(0.73, 0.19, 0.13, yellow)
    p.rect(0.36, 0.13, 0.28, 0.1, yellow)
    p.rect(0.08, 0.2, 0.84, 0.8, green)
    p.rect(0.15, 0.24, 0.7, 0.72, "#1f7a1c")  # intérieur de la benne
    for y in (0.4, 0.56, 0.72, 0.86):
        p.line(0.15, y, 0.85, y, "#27901f", 0.25)


def _case956(p):
    red = "#a3474c"
    p.wheels(0.55, 0.42, 0.27, "#8d9296")
    p.wheels(0.1, 0.26, 0.2, "#8d9296", 0.04)
    p.rect(0.36, 0.02, 0.28, 0.54, red)
    p.line(0.37, 0.14, 0.37, 0.48, "#d9d9d9", 0.3)
    p.line(0.63, 0.14, 0.63, 0.48, "#d9d9d9", 0.3)
    p.rect(0.4, 0.03, 0.2, 0.04, BLACK)
    p.rect(0.23, 0.56, 0.16, 0.34, red)
    p.rect(0.61, 0.56, 0.16, 0.34, red)
    p.disc(0.66, 0.4, 0.09, 0.06, BLACK)
    p.rect(0.26, 0.5, 0.48, 0.38, BLACK)
    p.rect(0.29, 0.52, 0.42, 0.33, "#b9565c")
    p.rect(0.38, 0.6, 0.24, 0.16, red)
    p.rect(0.42, 0.9, 0.16, 0.08, BLACK)


def _deutz661(p):
    green = "#54c442"
    p.wheels(0.56, 0.4, 0.26, "#aeb4b8")
    p.wheels(0.15, 0.26, 0.2, "#aeb4b8", 0.04)
    p.rect(0.27, 0, 0.46, 0.09, BLACK)  # masses
    for x in (0.38, 0.5, 0.62):
        p.line(x, 0, x, 0.09, STEEL, 0.2)
    p.rect(0.35, 0.08, 0.3, 0.42, green)
    p.line(0.36, 0.2, 0.36, 0.48, BLACK, 0.5)
    p.line(0.64, 0.2, 0.64, 0.48, BLACK, 0.5)
    p.disc(0.31, 0.38, 0.1, 0.07, BLACK)
    p.rect(0.21, 0.6, 0.12, 0.3, BLACK)
    p.rect(0.67, 0.6, 0.12, 0.3, BLACK)
    p.rect(0.22, 0.47, 0.56, 0.42, green)  # grand toit plat
    p.rect(0.22, 0.47, 0.56, 0.05, BLACK)
    p.line(0.33, 0.495, 0.67, 0.495, "#ffffff", 0.25)
    p.rect(0.3, 0.57, 0.4, 0.26, "#66d152")
    p.rect(0.42, 0.91, 0.16, 0.07, BLACK)


def _baler(p):
    green = "#86b53a"
    p.line(0.5, 0.26, 0.5, 0, BLACK, 0.8)
    p.line(0.3, 0.28, 0.5, 0.06, BLACK, 0.6)
    p.wheels(0.48, 0.2, 0.17, "#aeb4b8")
    p.rect(0.0, 0.3, 0.2, 0.12, STEEL)  # ramasseur sur le côté
    p.rect(0.18, 0.22, 0.64, 0.6, green)
    p.rect(0.26, 0.24, 0.48, 0.14, BLACK)
    p.line(0.18, 0.55, 0.82, 0.55, "#5c7f24", 0.3)
    p.line(0.22, 0.42, 0.22, 0.78, BLACK, 0.4)
    p.line(0.78, 0.42, 0.78, 0.78, BLACK, 0.4)
    p.disc(0.7, 0.76, 0.12, 0.05, "#ffb000")
    p.line(0.36, 0.82, 0.24, 1, BLACK, 0.5)  # rampe à balles
    p.line(0.64, 0.82, 0.76, 1, BLACK, 0.5)
    p.line(0.24, 0.99, 0.76, 0.99, BLACK, 0.5)


def _combine2166(p):
    red, dark = "#c4161c", "#8e1014"
    p.rect(0.0, 0.0, 1.0, 0.2, dark)  # barre de coupe
    p.rect(0.02, 0.0, 0.96, 0.04, BLACK)
    for i in range(14):  # vis rouge
        p.disc(0.06 + i * 0.064, 0.07, 0.06, 0.09, "#e8333a")
    p.rect(0.0, 0.0, 0.035, 0.2, red)
    p.rect(0.965, 0.0, 0.035, 0.2, red)
    p.rect(0.4, 0.2, 0.2, 0.1, dark)  # convoyeur
    p.wheels(0.33, 0.24, 0.13, "#c9ced2", 0.13)
    p.wheels(0.76, 0.16, 0.09, "#c9ced2", 0.2)
    p.rect(0.26, 0.4, 0.48, 0.58, red)
    p.rect(0.34, 0.27, 0.32, 0.17, BLACK)  # cabine vitrée
    p.rect(0.37, 0.33, 0.26, 0.11, red)
    p.rect(0.32, 0.5, 0.36, 0.2, dark)  # trémie
    p.line(0.27, 0.74, 0.73, 0.74, "#e9e9e4", 0.3)
    p.rect(0.36, 0.8, 0.28, 0.14, dark)
    p.line(0.28, 0.48, 0.22, 0.99, "#e8333a", 1.2)  # vis de vidange


def _car(p, body, roof, wheels="#c9ced2"):
    for y in (0.14, 0.68):
        p.rect(0, y, 0.14, 0.18, TYRE)
        p.rect(0.86, y, 0.14, 0.18, TYRE)
        p.rect(0, y + 0.05, 0.04, 0.08, wheels)
        p.rect(0.96, y + 0.05, 0.04, 0.08, wheels)
    p.poly(body, (0.24, 0.01), (0.76, 0.01), (0.93, 0.12), (0.93, 0.95),
           (0.82, 0.995), (0.18, 0.995), (0.07, 0.95), (0.07, 0.12))
    p.rect(0.16, 0.02, 0.18, 0.04, "#eef4ff")
    p.rect(0.66, 0.02, 0.18, 0.04, "#eef4ff")
    p.rect(0.0, 0.33, 0.09, 0.04, body)  # rétroviseurs
    p.rect(0.91, 0.33, 0.09, 0.04, body)


def _range_rover(p):
    teal = "#178066"
    _car(p, teal, BLACK)
    p.poly("#4a5a63", (0.17, 0.31), (0.83, 0.31), (0.76, 0.42), (0.24, 0.42))
    p.rect(0.18, 0.42, 0.64, 0.5, BLACK)  # toit noir
    p.rect(0.26, 0.46, 0.48, 0.2, "#4a5a63")
    p.line(0.3, 0.08, 0.3, 0.28, "#12664f", 0.3)
    p.line(0.7, 0.08, 0.7, 0.28, "#12664f", 0.3)


def _urus(p):
    silver = "#c7cbce"
    _car(p, silver, silver)
    p.line(0.25, 0.04, 0.36, 0.28, "#9ea3a7", 0.3)
    p.line(0.75, 0.04, 0.64, 0.28, "#9ea3a7", 0.3)
    p.poly("#2b3238", (0.15, 0.32), (0.85, 0.32), (0.75, 0.45), (0.25, 0.45))
    p.rect(0.2, 0.45, 0.6, 0.27, "#dde0e2")
    p.poly("#2b3238", (0.25, 0.72), (0.75, 0.72), (0.8, 0.87), (0.2, 0.87))


def _case5230(p):
    red = "#d81e1e"
    p.wheels(0.62, 0.34, 0.26, "#8d9296")
    p.wheels(0.31, 0.2, 0.19, "#8d9296", 0.05)
    p.rect(0.36, 0.24, 0.28, 0.4, red)
    p.rect(0.23, 0.63, 0.15, 0.27, red)
    p.rect(0.62, 0.63, 0.15, 0.27, red)
    p.rect(0.27, 0.58, 0.46, 0.34, BLACK)
    p.rect(0.29, 0.6, 0.42, 0.28, red)
    p.rect(0.4, 0.68, 0.2, 0.13, "#b81616")
    p.disc(0.57, 0.5, 0.08, 0.05, BLACK)
    for x in (0.26, 0.74):  # bras du chargeur
        p.line(x, 0.5, x, 0.16, red, 1.0)
        p.disc(x - 0.04, 0.47, 0.08, 0.04, "#c9ced2")
    p.line(0.26, 0.2, 0.74, 0.2, red, 0.8)
    p.poly(BLACK, (0.06, 0), (0.94, 0), (0.86, 0.17), (0.14, 0.17))
    p.rect(0.16, 0.03, 0.68, 0.09, "#3d4043")
    p.rect(0.42, 0.92, 0.16, 0.07, BLACK)


def _bucket(p):
    p.poly(BLACK, (0, 0), (1, 0), (0.95, 0.75), (0.05, 0.75))
    p.rect(0.08, 0.1, 0.84, 0.48, "#3a3d40")
    for x in (0.22, 0.66):  # attaches
        p.rect(x, 0.75, 0.12, 0.25, BLACK)
    p.line(0.22, 0.93, 0.78, 0.93, STEEL, 0.3)


def _silage_bucket(p):
    for i in range(7):
        x = 0.08 + i * 0.14
        p.poly(BLACK, (x - 0.035, 0.42), (x, 0), (x + 0.035, 0.42))
    p.rect(0, 0.4, 1, 0.4, BLACK)
    p.rect(0.07, 0.45, 0.86, 0.24, "#3a3d40")
    for x in (0.22, 0.66):
        p.rect(x, 0.8, 0.12, 0.2, BLACK)


def _mower(p):
    red = "#d0211f"
    p.poly(BLACK, (0.14, 0), (0.86, 0), (1, 0.2), (1, 0.66), (0.86, 0.82), (0.14, 0.82), (0, 0.66), (0, 0.2))
    p.poly(red, (0.16, 0.05), (0.84, 0.05), (0.95, 0.22), (0.95, 0.6), (0.84, 0.72),
           (0.16, 0.72), (0.05, 0.6), (0.05, 0.22))
    p.line(0.2, 0.08, 0.2, 0.69, "#f06a5f", 0.2)
    p.line(0.8, 0.08, 0.8, 0.69, "#f06a5f", 0.2)
    p.rect(0.24, 0.42, 0.52, 0.13, "#a51715")
    p.line(0.3, 0.485, 0.7, 0.485, BLACK, 0.3)
    p.line(0.36, 0.5, 0.46, 1, red, 0.6)  # attelage en A, vers le tracteur
    p.line(0.64, 0.5, 0.54, 1, red, 0.6)
    p.line(0.44, 0.98, 0.56, 0.98, red, 0.6)


def _milk_tank(p):
    green, silver = "#7ec641", "#b9bfc4"
    p.line(0.5, 0.2, 0.5, 0.02, green, 0.8)
    p.disc(0.42, 0, 0.16, 0.05, green)
    p.wheels(0.52, 0.18, 0.18)
    p.wheels(0.72, 0.18, 0.18)
    p.rect(0.26, 0.14, 0.48, 0.82, green)
    p.rect(0.17, 0.24, 0.66, 0.66, silver)
    p.disc(0.17, 0.18, 0.66, 0.13, silver)
    p.disc(0.17, 0.83, 0.66, 0.13, "#9ea5aa")
    p.line(0.33, 0.24, 0.33, 0.9, "#e3e7ea", 0.6)
    p.disc(0.3, 0.46, 0.4, 0.22, "#1f4f9e")  # étiquette
    p.line(0.38, 0.57, 0.62, 0.57, "#ffffff", 0.6)
    p.disc(0.4, 0.29, 0.2, 0.08, "#5c646a")  # trappe
    p.rect(0.4, 0.94, 0.2, 0.06, "#8d9499")


def _bale_fork(p):
    maroon, yellow = "#7d1f2c", "#f0bc1c"
    for i in range(8):
        x = 0.07 + i * 0.123
        p.line(x, 0.66, x, 0, yellow, 0.3)
    p.rect(0, 0.62, 1, 0.13, maroon)
    for x in (0.28, 0.72):
        p.line(x, 0.7, x, 1, maroon, 0.8)
    p.line(0.28, 0.9, 0.72, 0.9, maroon, 0.5)
    p.rect(0.43, 0.62, 0.14, 0.26, yellow)


def _link_box(p):
    grey, dark = "#8a9196", "#666d72"
    p.poly(grey, (0, 0.2), (1, 0.2), (0.86, 1), (0.14, 1))
    p.poly(dark, (0.09, 0.3), (0.91, 0.3), (0.8, 0.9), (0.2, 0.9))
    for x in (0.3, 0.62):
        p.rect(x, 0, 0.08, 0.2, dark)


# nom de la fiche -> (identifiant du dessin, largeur, longueur, dessin)
_MODELS = {
    "8370R": ("jd8370", 9, 19, _jd8370),
    "6210R": ("jd6210", 8.5, 16, _jd6210),
    "MLT840": ("manitou", 8, 19, _manitou),
    "Remorque à grains": ("benne-jd", 8, 17, _jd_trailer),
    "956 XL": ("case956", 7.5, 13.5, _case956),
    "6.61": ("deutz661", 8, 15, _deutz661),
    "GP 3.612": ("presse-gp", 9, 18, _baler),
    "2166 axial-flow + barre de coupe cérealière": ("case2166", 18, 24, _combine2166),
    "6125R": ("jd6125", 7.5, 14, _jd6125),
    "Range Rover Sport": ("range", 6.5, 14.5, _range_rover),
    "Urus": ("urus", 6.5, 15, _urus),
    "5230 maxxum": ("case5230", 8, 19, _case5230),
    "Godet à grains": ("godet-grains", 8, 4.5, _bucket),
    "Pelle à fourrage": ("pelle-fourrage", 8, 6, _silage_bucket),
    "KM 25F": ("km25f", 9, 7, _mower),
    "Citerne": ("citerne-lait", 7, 17, _milk_tank),
    "Fourche à balles": ("fourche-balles", 8, 7, _bale_fork),
    "Benette": ("benette", 7, 4.5, _link_box),
}


def _key(name):
    return " ".join(normalize(name).replace("-", " ").split())


NAMES = {_key(name): f"modele-{entry[0]}" for name, entry in _MODELS.items()}
SIZES = {f"modele-{ident}": (w, l) for ident, w, l, _ in _MODELS.values()}
_DRAWINGS = {f"modele-{ident}": draw for ident, _, _, draw in _MODELS.values()}


def find(name):
    """Dessin propre à ce nom de modèle, ou None."""
    return NAMES.get(_key(name))


def drawing(style, w, h):
    pen = _Pen(w, h)
    _DRAWINGS[style](pen)
    return pen.shapes

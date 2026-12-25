"""Dessins vus de dessus, partagés entre le logiciel et le téléphone (dimensions en cm).

Formes renvoyées :
  ("rect" | "ellipse", x, y, largeur, hauteur, couleur)
  ("polygon", [(x, y), ...], couleur)
  ("line", x1, y1, x2, y2, couleur, épaisseur)
"""
from search import normalize

# Mots reconnus dans la culture, le type de bâtiment ou la catégorie de matériel.
# L'ordre compte : le premier mot trouvé l'emporte.
KEYWORDS = {
    "Parcelle": (("mais", "maïs"), ("ble", "ble"), ("froment", "ble"), ("orge", "cereale"),
                 ("avoine", "cereale"), ("seigle", "cereale"), ("triticale", "cereale"),
                 ("cereale", "cereale"), ("colza", "colza"), ("tournesol", "tournesol"),
                 ("prairie", "prairie"), ("herbe", "prairie"), ("luzerne", "prairie"),
                 ("foin", "prairie"), ("paturage", "prairie"), ("patate", "tubercule"),
                 ("pomme de terre", "tubercule"), ("betterave", "tubercule"), ("vigne", "vigne")),
    "Bâtiment": (("stabulation", "stabulation"), ("etable", "etable"), ("hangar", "hangar"),
                 ("silo", "silo"), ("atelier", "atelier"), ("maison", "maison")),
    "Matériel": (("tracteur", "tracteur"), ("moissonneuse", "moissonneuse"),
                 ("remorque", "remorque"), ("outil", "outil")),
}
FALLBACK = {"Parcelle": "labour", "Bâtiment": "batiment", "Matériel": "materiel"}


def style_of(kind, detail):
    words = " " + " ".join(normalize(detail).replace("-", " ").split()) + " "
    for keyword, style in KEYWORDS.get(kind, ()):
        keyword = normalize(keyword)
        # Mot entier (avec pluriel) : « ble » ne doit pas être trouvé dans « table ».
        if f" {keyword} " in words or f" {keyword}s " in words:
            return "mais" if style == "maïs" else style
    return FALLBACK.get(kind, "batiment")


def _rows(width, height, color, spacing, thickness):
    count = max(1, min(int(height / spacing), 60))
    return [("line", 0.5, (i + 0.5) * height / count, width - 0.5, (i + 0.5) * height / count, color, thickness)
            for i in range(count)]


def _dots(width, height, spacing, size, color, centre=None):
    columns, lines = max(1, min(int(width / spacing), 25)), max(1, min(int(height / spacing), 25))
    result = []
    for i in range(columns):
        for j in range(lines):
            x, y = (i + 0.5) * width / columns, (j + 0.5) * height / lines
            result.append(("ellipse", x - size / 2, y - size / 2, size, size, color))
            if centre:
                result.append(("ellipse", x - size / 5, y - size / 5, size / 2.5, size / 2.5, centre))
    return result


def _roof(width, height, light, dark):
    """Toit à deux pans, faîtage dans le sens de la longueur."""
    if width >= height:
        return [("rect", 0, 0, width, height / 2, light), ("rect", 0, height / 2, width, height / 2, dark),
                ("line", 0, height / 2, width, height / 2, "#3d3d3d", 0.4)]
    return [("rect", 0, 0, width / 2, height, light), ("rect", width / 2, 0, width / 2, height, dark),
            ("line", width / 2, 0, width / 2, height, "#3d3d3d", 0.4)]


def drawing(style, w, h):
    def rect(x, y, width, height, color):
        return ("rect", x * w, y * h, width * w, height * h, color)

    def disc(x, y, width, height, color):
        return ("ellipse", x * w, y * h, width * w, height * h, color)

    # Parcelles
    if style == "ble":
        return [rect(0, 0, 1, 1, "#e8c95a")] + _rows(w, h, "#b98f23", 2.5, 0.7)
    if style == "cereale":
        return [rect(0, 0, 1, 1, "#e9ddae")] + _rows(w, h, "#b7a566", 2.5, 0.7)
    if style == "mais":
        return [rect(0, 0, 1, 1, "#8a6a45")] + _dots(w, h, 4, 2.6, "#3f8f3a", "#f2d33c")
    if style == "colza":
        return [rect(0, 0, 1, 1, "#f4e11f")] + _dots(w, h, 3, 1, "#c2b000")
    if style == "tournesol":
        return [rect(0, 0, 1, 1, "#6f8f3f")] + _dots(w, h, 4.5, 3, "#ffc400", "#5a3a16")
    if style == "prairie":
        return [rect(0, 0, 1, 1, "#8cc46a")] + _dots(w, h, 4, 1.2, "#4f8f3c")
    if style == "tubercule":
        return [rect(0, 0, 1, 1, "#a98159")] + _rows(w, h, "#6f4e31", 4, 1.6)
    if style == "vigne":
        rows = _rows(w, h, "#4f7d33", 5, 1.8)
        return [rect(0, 0, 1, 1, "#c9a97c")] + [(*r[:6], 1.8) for r in rows]
    if style == "labour":
        return [rect(0, 0, 1, 1, "#b39270")] + _rows(w, h, "#8a6c4c", 3, 0.6)
    # Bâtiments
    if style == "hangar":
        ribs = [("line", i * w / 10, 0, i * w / 10, h, "#7d868c", 0.3) for i in range(1, 10)]
        return [rect(0, 0, 1, 1, "#b4bcc2")] + ribs + [("line", 0, h / 2, w, h / 2, "#4f575c", 0.6)]
    if style == "stabulation":
        stalls = [("line", i * w / 8, part * h, i * w / 8, (part + 0.25) * h, "#f0e6d2", 0.5)
                  for i in range(1, 8) for part in (0, 0.75)]
        return [rect(0, 0, 1, 1, "#9b7a55"), rect(0, 0.36, 1, 0.28, "#d9b35f")] + stalls
    if style == "etable":
        return _roof(w, h, "#c4563f", "#9d3f2e")
    if style == "maison":
        return _roof(w, h, "#d8764a", "#b25a33") + [rect(0.7, 0.12, 0.12, 0.18, "#5c5c5c")]
    if style == "silo":
        return [disc(0, 0, 1, 1, "#9aa5ab"), disc(0.12, 0.12, 0.76, 0.76, "#c6ced3"),
                disc(0.4, 0.4, 0.2, 0.2, "#77838a")]
    if style == "atelier":
        return _roof(w, h, "#6e8fae", "#567592") + [rect(0.35, 0.82, 0.3, 0.18, "#2f3b44")]
    if style == "batiment":
        return _roof(w, h, "#c6b49b", "#ab9880")
    # Matériel (avant vers le haut)
    tyre = "#222622"
    if style == "tracteur":
        return [rect(0, 0.56, 0.24, 0.42, tyre), rect(0.76, 0.56, 0.24, 0.42, tyre),
                rect(0.08, 0.08, 0.18, 0.22, tyre), rect(0.74, 0.08, 0.18, 0.22, tyre),
                rect(0.3, 0.02, 0.4, 0.55, "#3d8b3d"), rect(0.22, 0.5, 0.56, 0.38, "#e8c84a"),
                rect(0.3, 0.56, 0.4, 0.24, "#cfe6f0")]
    if style == "moissonneuse":
        return [rect(0, 0, 1, 0.16, "#8a2f25"), rect(0.04, 0.2, 0.18, 0.24, tyre),
                rect(0.78, 0.2, 0.18, 0.24, tyre), rect(0.2, 0.16, 0.6, 0.76, "#d8a91f"),
                rect(0.32, 0.2, 0.36, 0.2, "#cfe6f0"), rect(0.3, 0.5, 0.4, 0.34, "#a87f12"),
                rect(0.12, 0.72, 0.1, 0.18, tyre), rect(0.78, 0.72, 0.1, 0.18, tyre)]
    if style == "remorque":
        return [("line", w / 2, 0, w / 2, h * 0.22, tyre, 0.8), rect(0, 0.55, 0.14, 0.32, tyre),
                rect(0.86, 0.55, 0.14, 0.32, tyre), rect(0.1, 0.2, 0.8, 0.8, "#a8352b"),
                rect(0.2, 0.26, 0.6, 0.68, "#c9a55a")]
    if style == "outil":
        tines = [("line", (i + 0.5) * w / 7, h * 0.45, (i + 0.5) * w / 7, h, "#55595c", 0.6) for i in range(7)]
        return [("line", w / 2, 0, w / 2, h * 0.45, "#b5462f", 0.8), rect(0, 0.35, 1, 0.3, "#b5462f")] + tines
    return [rect(0, 0, 1, 1, "#8fa3b0"), rect(0.2, 0.2, 0.6, 0.6, "#b9c8d1")]

"""Dessins vus de dessus, partagés entre le logiciel et le téléphone (dimensions en cm).

Formes renvoyées :
  ("rect" | "ellipse", x, y, largeur, hauteur, couleur)
  ("polygon", [(x, y), ...], couleur)
  ("line", x1, y1, x2, y2, couleur, épaisseur)
"""
import models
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
    "Décor": (("chemin", "chemin"), ("beton", "beton"), ("cloture", "cloture"), ("haie", "haie"),
              ("arbre", "arbre"), ("mare", "mare"), ("balle ronde", "balle-ronde"),
              ("balle carree", "balle-carree"), ("vache", "vache"), ("mouton", "mouton")),
    "Bâtiment": (("stabulation", "stabulation"), ("etable", "etable"), ("hangar", "hangar"),
                 ("silo", "silo"), ("atelier", "atelier"), ("maison", "maison")),
    # Les noms précis passent avant la catégorie générale.
    "Matériel": (("moissonneuse", "moissonneuse"), ("manitou", "telescopique"), ("telescopique", "telescopique"),
                 ("chargeur frontal", "chargeur"), ("chargeur", "telescopique"), ("range rover", "voiture"), ("urus", "voiture"),
                 ("voiture", "voiture"), ("gp 3.612", "presse"), ("gp3.612", "presse"),
                 ("charrue", "charrue"), ("semoir", "semoir"), ("planteuse", "semoir"),
                 ("barre de coupe", "coupe"), ("cueilleur", "coupe"), ("arracheuse", "arracheuse"),
                 ("epandeur a engrais", "engrais"), ("rouleau", "rouleau"), ("faneuse", "faneuse"),
                 ("andaineur", "andaineur"), ("enrubanneuse", "enrubanneuse"), ("godet", "godet"),
                 ("fourche", "fourche"), ("plateau", "plateau"), ("betaillere", "betaillere"),
                 ("herse rotative", "herse"),
                 ("pulverisateur", "pulverisateur"), ("faucheuse", "faucheuse"), ("presse", "presse"),
                 ("epandeur", "epandeur"), ("lisier", "citerne"), ("citerne", "citerne"),
                 ("dechaumeur", "dechaumeur"), ("cultivateur", "dechaumeur"), ("herse", "dechaumeur"),
                 ("benne", "remorque"), ("remorque", "remorque"), ("outil", "outil"),
                 ("tracteur", "tracteur")),
}
BRAND_COLORS = (("john deere", "#367c2b"), ("fendt", "#4a7a2c"), ("claas", "#9bbf1e"),
                ("new holland", "#1f5fa8"), ("massey", "#b3262a"), ("case ih", "#a51e22"),
                ("deutz", "#66a83c"), ("kubota", "#e8651a"), ("valtra", "#c0392b"),
                ("renault", "#e8901a"), ("kuhn", "#c8102e"), ("krone", "#1b6b35"),
                ("amazone", "#1f7a3d"), ("lemken", "#1e5aa8"), ("pottinger", "#2f7d32"),
                ("joskin", "#2f8f4e"), ("manitou", "#d62828"), ("range rover", "#3a4750"),
                ("urus", "#f2c200"))
FALLBACK = {"Parcelle": "labour", "Bâtiment": "batiment", "Matériel": "materiel"}


def style_of(kind, detail):
    # Matériel : « catégorie marque | nom » ; un modèle connu a son propre dessin.
    detail, _, name = (detail or "").partition("|")
    if kind == "Matériel":
        model = models.find(name)
        if model:
            return model
        if detail.split(" ")[0] in ("Tracteur", "Moissonneuse", "Remorque", "Outil", "Autre"):
            detail = f"{detail} {name}"  # sans gamme d'outil, le nom compte aussi
    words = " " + " ".join(normalize(detail).replace("-", " ").split()) + " "
    for keyword, style in KEYWORDS.get(kind, ()):
        keyword = normalize(keyword)
        # Mot entier (avec pluriel) : « ble » ne doit pas être trouvé dans « table ».
        if f" {keyword} " in words or f" {keyword}s " in words:
            style = "mais" if style == "maïs" else style
            break
    else:
        style = FALLBACK.get(kind, "batiment")
    if kind == "Matériel":
        color = next((c for brand, c in BRAND_COLORS if f" {brand} " in words), None)
        if color:
            return f"{style}:{color}"
    return style


GROUND_STYLES = {"chemin", "beton", "mare"}


def is_ground(kind, detail):
    """Surface au sol (parcelle, chemin, cour, mare) : sous le reste et verrouillée."""
    return kind == "Parcelle" or (kind == "Décor" and style_of(kind, detail) in GROUND_STYLES)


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
    style, _, brand = style.partition(":")
    if style in models.SIZES:
        return models.drawing(style, w, h)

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
    # Décor
    if style == "chemin":
        return [rect(0, 0, 1, 1, "#c4ae8a")] + [("line", 0.3, h * p, w - 0.3, h * p, "#a8916c", h * 0.12)
                                               for p in (0.28, 0.72)]
    if style == "beton":
        joints = [("line", i * w / 4, 0, i * w / 4, h, "#a9aaa6", 0.3) for i in range(1, 4)]
        return [rect(0, 0, 1, 1, "#c3c4bf")] + joints + [("line", 0, h / 2, w, h / 2, "#a9aaa6", 0.3)]
    if style == "mare":
        return [disc(0, 0, 1, 1, "#8d7b58"), disc(0.06, 0.08, 0.88, 0.84, "#5d9fc4"),
                disc(0.22, 0.24, 0.4, 0.28, "#7db8d8")]
    if style == "cloture":
        posts = max(2, int(w / 5) + 1)
        return [("line", 0, h / 2, w, h / 2, "#9a7648", min(h * 0.4, 0.6))] + [
            ("rect", i * (w - min(h, 1)) / (posts - 1), 0, min(h, 1), h, "#6e5030") for i in range(posts)]
    if style == "haie":
        return [rect(0, 0.1, 1, 0.8, "#3f7a35")] + _dots(w, h, 3, min(h, 3), "#4f9141")
    if style == "arbre":
        return [disc(0, 0, 1, 1, "#356e2f"), disc(0.14, 0.1, 0.62, 0.62, "#468a3a"),
                disc(0.3, 0.24, 0.3, 0.3, "#5ba34a")]
    if style == "balle-ronde":
        return [rect(0, 0, 1, 1, "#d9b95c")] + [("line", i * w / 4, 0, i * w / 4, h, "#b8963c", 0.25)
                                               for i in range(1, 4)]
    if style == "balle-carree":
        return [rect(0, 0, 1, 1, "#dcc066"), ("line", w * 0.3, 0, w * 0.3, h, "#8a7430", 0.25),
                ("line", w * 0.7, 0, w * 0.7, h, "#8a7430", 0.25)]
    if style == "vache":
        return [disc(0.08, 0.2, 0.84, 0.76, "#f2f0ea"), disc(0.15, 0.35, 0.4, 0.2, "#2b2b2b"),
                disc(0.45, 0.62, 0.42, 0.24, "#2b2b2b"), disc(0.26, 0, 0.48, 0.26, "#2b2b2b"),
                disc(0.4, 0.02, 0.2, 0.1, "#e8b4a8")]
    if style == "mouton":
        return [disc(0, 0.18, 1, 0.82, "#eae6da"), disc(0.25, 0, 0.5, 0.32, "#3b342e")]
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
                rect(0.3, 0.02, 0.4, 0.55, brand or "#3d8b3d"), rect(0.22, 0.5, 0.56, 0.38, brand or "#e8c84a"),
                rect(0.3, 0.56, 0.4, 0.24, "#cfe6f0")]
    if style == "telescopique":  # flèche sur le côté de la cabine
        body = brand or "#d62828"
        return [rect(0, 0.16, 0.22, 0.24, tyre), rect(0.78, 0.16, 0.22, 0.24, tyre),
                rect(0, 0.68, 0.22, 0.24, tyre), rect(0.78, 0.68, 0.22, 0.24, tyre),
                rect(0.16, 0.2, 0.68, 0.76, body), rect(0.2, 0.46, 0.3, 0.3, "#cfe6f0"),
                rect(0.56, 0.08, 0.2, 0.82, "#3d3f42"), rect(0.3, 0, 0.66, 0.09, "#55595c")]
    if style == "voiture":
        body = brand or "#7d8a96"
        glass = "#a9c8d8"
        return [rect(0, 0.14, 0.14, 0.18, tyre), rect(0.86, 0.14, 0.14, 0.18, tyre),
                rect(0, 0.68, 0.14, 0.18, tyre), rect(0.86, 0.68, 0.14, 0.18, tyre),
                ("polygon", [(x * w, y * h) for x, y in ((0.22, 0.02), (0.78, 0.02), (0.93, 0.14), (0.93, 0.94),
                             (0.82, 0.99), (0.18, 0.99), (0.07, 0.94), (0.07, 0.14))], body),
                ("polygon", [(x * w, y * h) for x, y in ((0.2, 0.32), (0.8, 0.32), (0.72, 0.45), (0.28, 0.45))], glass),
                rect(0.24, 0.76, 0.52, 0.1, glass)]
    if style == "moissonneuse":
        return [rect(0, 0, 1, 0.16, "#8a2f25"), rect(0.04, 0.2, 0.18, 0.24, tyre),
                rect(0.78, 0.2, 0.18, 0.24, tyre), rect(0.2, 0.16, 0.6, 0.76, brand or "#d8a91f"),
                rect(0.32, 0.2, 0.36, 0.2, "#cfe6f0"), rect(0.3, 0.5, 0.4, 0.34, "#6b6b5a"),
                rect(0.12, 0.72, 0.1, 0.18, tyre), rect(0.78, 0.72, 0.1, 0.18, tyre)]
    if style == "remorque":
        return [("line", w / 2, 0, w / 2, h * 0.22, tyre, 0.8), rect(0, 0.55, 0.14, 0.32, tyre),
                rect(0.86, 0.55, 0.14, 0.32, tyre), rect(0.1, 0.2, 0.8, 0.8, brand or "#a8352b"),
                rect(0.2, 0.26, 0.6, 0.68, "#c9a55a")]
    # Outils : attelage vers le haut.
    frame = brand or "#b5462f"
    steel = "#55595c"

    def bar(x1, y1, x2, y2, color, thickness=0.6):
        return ("line", x1 * w, y1 * h, x2 * w, y2 * h, color, thickness)

    hitch = bar(0.5, 0, 0.5, 0.3, frame, 0.8)
    if style == "charrue":
        blades = [("polygon", [(x * w, y * h), ((x + 0.28) * w, (y + 0.1) * h), ((x + 0.06) * w, (y + 0.24) * h)], steel)
                  for x, y in ((0.02, 0.2), (0.22, 0.38), (0.42, 0.56), (0.62, 0.74))]
        return [bar(0.5, 0, 0.1, 0.25, frame, 0.8), bar(0.1, 0.22, 0.85, 0.9, frame, 0.9)] + blades
    if style == "semoir":
        return [hitch, rect(0, 0.28, 1, 0.36, frame), rect(0.06, 0.34, 0.88, 0.18, "#d9d4c4")] + [
            bar((i + 0.5) / 9, 0.64, (i + 0.5) / 9, 0.98, steel, 0.4) for i in range(9)]
    if style == "pulverisateur":
        return [hitch, bar(0, 0.72, 1, 0.72, steel, 0.6), disc(0.3, 0.2, 0.4, 0.6, "#e9e9e4"),
                disc(0.43, 0.38, 0.14, 0.18, frame)] + [
            disc(i / 8, 0.76, 0.03, 0.08, "#3a7bd5") for i in range(9)]
    if style == "faucheuse":
        return [hitch, bar(0.5, 0.25, 0.15, 0.6, frame, 0.9), rect(0, 0.55, 1, 0.2, frame)] + [
            disc(0.02 + i * 0.2, 0.68, 0.18, 0.3, steel) for i in range(5)]
    if style == "presse":
        return [hitch, rect(0, 0.45, 0.16, 0.3, "#222622"), rect(0.84, 0.45, 0.16, 0.3, "#222622"),
                rect(0.16, 0.25, 0.68, 0.65, frame), rect(0.24, 0.36, 0.52, 0.36, "#d9b35f"),
                rect(0.2, 0.9, 0.6, 0.1, steel)]
    if style == "epandeur":
        return [hitch, rect(0, 0.45, 0.14, 0.34, "#222622"), rect(0.86, 0.45, 0.14, 0.34, "#222622"),
                rect(0.14, 0.2, 0.72, 0.68, frame), rect(0.22, 0.26, 0.56, 0.56, "#6f4e31"),
                disc(0.16, 0.86, 0.32, 0.14, steel), disc(0.52, 0.86, 0.32, 0.14, steel)]
    if style == "citerne":
        return [hitch, rect(0, 0.55, 0.16, 0.3, "#222622"), rect(0.84, 0.55, 0.16, 0.3, "#222622"),
                disc(0.14, 0.18, 0.72, 0.82, brand or "#8f9aa0"), disc(0.38, 0.45, 0.24, 0.14, steel)]
    if style == "dechaumeur":
        return [hitch, rect(0, 0.3, 1, 0.14, frame), rect(0, 0.66, 1, 0.1, frame),
                bar(0.3, 0.3, 0.3, 0.76, frame), bar(0.7, 0.3, 0.7, 0.76, frame)] + [
            disc(i / 8 + 0.01, y, 0.1, 0.2, steel) for i in range(8) for y in (0.42, 0.76)]
    wheels = [rect(0, 0.55, 0.14, 0.3, "#222622"), rect(0.86, 0.55, 0.14, 0.3, "#222622")]
    if style == "herse":
        return [hitch, rect(0, 0.3, 1, 0.42, frame)] + [
            disc(i / 6 + 0.01, 0.6, 0.14, 0.38, steel) for i in range(6)]
    if style == "rouleau":
        return [bar(0.5, 0, 0.05, 0.45, frame, 0.8), bar(0.5, 0, 0.95, 0.45, frame, 0.8),
                rect(0, 0.45, 1, 0.45, steel)] + [bar(i / 14, 0.45, i / 14, 0.9, "#8b9094", 0.3) for i in range(1, 14)]
    if style == "engrais":
        return [hitch, ("polygon", [(x * w, y * h) for x, y in ((0.05, 0.25), (0.95, 0.25), (0.72, 0.75), (0.28, 0.75))],
                        frame), disc(0.14, 0.7, 0.28, 0.26, steel), disc(0.58, 0.7, 0.28, 0.26, steel)]
    if style == "faneuse":
        rotors = [bar(x, 0.7, x + dx, 0.7 + dy, steel, 0.4) for x in (0.125, 0.375, 0.625, 0.875)
                  for dx, dy in ((0.11, 0), (-0.11, 0), (0, 0.28), (0, -0.28))]
        return [hitch, bar(0.05, 0.4, 0.95, 0.4, frame, 0.9)] + [
            bar(x, 0.4, x, 0.7, frame) for x in (0.125, 0.375, 0.625, 0.875)] + rotors
    if style == "andaineur":
        spokes = [bar(0.5, 0.62, 0.5 + dx, 0.62 + dy, steel, 0.5) for dx, dy in
                  ((0.45, 0), (-0.45, 0), (0, 0.36), (0, -0.36), (0.32, 0.26), (-0.32, 0.26),
                   (0.32, -0.26), (-0.32, -0.26))]
        return [hitch] + spokes + [disc(0.35, 0.5, 0.3, 0.24, frame)]
    if style == "enrubanneuse":
        return [hitch, rect(0.14, 0.35, 0.72, 0.6, frame), disc(0.18, 0.4, 0.64, 0.5, "#e9ece6"),
                bar(0.18, 0.65, 0.82, 0.65, "#b9beb4", 0.4)] + wheels
    if style == "coupe":  # barre de récolte, portée à l'avant
        return [("polygon", [(x * w, y * h) for x, y in ((i / 12, 0.32), ((i + 0.5) / 12, 0), ((i + 1) / 12, 0.32))],
                 steel) for i in range(12)] + [rect(0, 0.3, 1, 0.45, frame), rect(0.05, 0.4, 0.9, 0.18, "#d9b35f"),
                                               rect(0.35, 0.75, 0.3, 0.25, steel)]
    if style == "arracheuse":
        return [bar(0.5, 0, 0.5, 0.15, frame, 0.8), rect(0.12, 0.12, 0.76, 0.72, frame),
                rect(0.24, 0.2, 0.52, 0.34, "#8a6c4c"), rect(0.24, 0.6, 0.52, 0.18, "#d9d4c4"),
                rect(0, 0.55, 0.14, 0.2, "#222622"), rect(0.86, 0.55, 0.14, 0.2, "#222622")] + [
            disc(0.14 + i * 0.19, 0.84, 0.15, 0.14, steel) for i in range(4)]
    if style == "chargeur":
        return [bar(0.2, 1, 0.2, 0.3, frame, 1), bar(0.8, 1, 0.8, 0.3, frame, 1),
                bar(0.2, 0.65, 0.8, 0.65, frame), rect(0, 0, 1, 0.32, steel)]
    if style == "godet":
        return [("polygon", [(x * w, y * h) for x, y in ((0, 0), (1, 0), (0.9, 1), (0.1, 1))], frame),
                rect(0.1, 0.15, 0.8, 0.6, steel)]
    if style == "fourche":
        return [rect(0, 0.65, 1, 0.35, frame)] + [bar(x, 0.65, x, 0, steel, 0.5) for x in (0.08, 0.36, 0.64, 0.92)]
    if style == "plateau":
        return [bar(0.5, 0, 0.5, 0.18, "#222622", 0.8), rect(0.08, 0.18, 0.84, 0.82, "#8a6a45")] + [
            bar(0.08, y, 0.92, y, "#6f4e31", 0.4) for y in (0.35, 0.5, 0.65, 0.82)] + wheels
    if style == "betaillere":
        return [bar(0.5, 0, 0.5, 0.2, "#222622", 0.8), rect(0.1, 0.18, 0.8, 0.82, brand or "#c9ced2")] + [
            bar(0.1, i / 10, 0.9, i / 10, "#7d868c", 0.3) for i in range(3, 10)] + wheels
    if style == "outil":
        tines = [("line", (i + 0.5) * w / 7, h * 0.45, (i + 0.5) * w / 7, h, "#55595c", 0.6) for i in range(7)]
        return [("line", w / 2, 0, w / 2, h * 0.45, "#b5462f", 0.8), rect(0, 0.35, 1, 0.3, "#b5462f")] + tines
    return [rect(0, 0, 1, 1, "#8fa3b0"), rect(0.2, 0.2, 0.6, 0.6, "#b9c8d1")]

"""Attelage sur le diorama : qui porte quoi, à l'avant ou à l'arrière, et où le placer."""
import math

import shapes

FRONT, REAR = "avant", "arriere"
PULLERS = {"tracteur", "telescopique", "modele-jd8370", "modele-jd6210", "modele-jd6125",
           "modele-case956", "modele-deutz661", "modele-case5230", "modele-manitou"}
FRONT_TOOLS = {"godet", "fourche", "chargeur", "modele-godet-grains", "modele-pelle-fourrage",
               "modele-fourche-balles", "modele-km25f"}
REAR_TOOLS = {"remorque", "plateau", "betaillere", "citerne", "epandeur", "presse", "charrue", "semoir",
              "dechaumeur", "herse", "rouleau", "pulverisateur", "faucheuse", "faneuse", "andaineur",
              "engrais", "enrubanneuse", "arracheuse", "outil", "modele-benne-jd", "modele-citerne-lait",
              "modele-presse-gp", "modele-benette"}
# Ces véhicules sont dessinés avec un godet : l'outil avant vient le remplacer.
LOADERS = {"modele-manitou", "modele-case5230"}


def style(kind, detail):
    return shapes.style_of(kind, detail).partition(":")[0]


def can_pull(kind, detail):
    return kind == "Matériel" and style(kind, detail) in PULLERS


def slot(kind, detail):
    """Côté où l'élément s'attelle (FRONT ou REAR), ou None."""
    if kind != "Matériel" or can_pull(kind, detail):
        return None
    name = style(kind, detail)
    if name in FRONT_TOOLS:
        return FRONT
    if name in REAR_TOOLS or (detail or "").startswith("Remorque "):
        return REAR
    return None


def place(puller, width, length, side=REAR, loader=False):
    """(x, y, angle) d'un outil attelé à `puller` = (x, y, largeur, longueur, angle)."""
    x, y, w, h, angle = puller
    # L'avant est en haut : l'outil est dans l'axe, l'attache très légèrement recouverte.
    overlap = h * 0.17 if side == FRONT and loader else 0.3
    distance = h / 2 + length / 2 - overlap
    if side == FRONT:
        distance = -distance
    radians = math.radians(angle)
    cx = x + w / 2 - distance * math.sin(radians)
    cy = y + h / 2 + distance * math.cos(radians)
    return cx - width / 2, cy - length / 2, angle

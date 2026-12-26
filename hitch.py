"""Attelage sur le diorama : qui peut tirer quoi, et où se place la remorque."""
import math

import shapes

PULLERS = {"tracteur", "telescopique", "modele-jd8370", "modele-jd6210", "modele-jd6125",
           "modele-case956", "modele-deutz661", "modele-case5230", "modele-manitou"}
TRAILED = {"remorque", "plateau", "betaillere", "citerne", "epandeur", "presse", "modele-benne-jd",
           "modele-citerne-lait", "modele-presse-gp", "modele-benette"}


def _style(kind, detail):
    return shapes.style_of(kind, detail).partition(":")[0]


def can_pull(kind, detail):
    return kind == "Matériel" and _style(kind, detail) in PULLERS


def can_be_towed(kind, detail):
    if kind != "Matériel" or can_pull(kind, detail):
        return False
    return (detail or "").startswith("Remorque ") or _style(kind, detail) in TRAILED


def towed_place(puller, width, length):
    """(x, y, angle) d'une remorque derrière `puller` = (x, y, largeur, longueur, angle)."""
    x, y, w, h, angle = puller
    # L'avant est en haut : la remorque est dans l'axe, derrière (timon très légèrement recouvert).
    distance = h / 2 + length / 2 - 0.3
    radians = math.radians(angle)
    cx = x + w / 2 - distance * math.sin(radians)
    cy = y + h / 2 + distance * math.cos(radians)
    return cx - width / 2, cy - length / 2, angle

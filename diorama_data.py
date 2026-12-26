"""Données du diorama. Toutes les dimensions sont en centimètres."""
from contextlib import closing

import database
import models
import shapes
from records import query
from schema import TOOL_RANGES

DEFAULT_TABLE = (190.0, 120.0)
# Tailles approximatives au 1/32 pour le matériel (largeur, longueur).
MACHINE_SIZES = {"Tracteur": (9, 15), "Moissonneuse": (18, 25), "Remorque": (9, 20), "Outil": (10, 9)}
# Certaines machines ont leur propre taille, quelle que soit la catégorie.
STYLE_SIZES = {"tracteur": (9, 15), "moissonneuse": (18, 25), "remorque": (9, 20), "presse": (9, 14),
               "telescopique": (8, 16), "voiture": (6.5, 16)}
# Outils des gammes : nom -> (largeur, longueur)
TOOL_SIZES = {name: (w, l) for tools in TOOL_RANGES.values() for name, w, l in tools}
# Éléments sans fiche : (nom, origine, détail, largeur, longueur)
FREE = (
    ("Champ de blé", "Parcelle", "Blé", 40, 30), ("Champ de céréales", "Parcelle", "Céréales", 40, 30),
    ("Champ de maïs", "Parcelle", "Maïs", 40, 30), ("Champ de colza", "Parcelle", "Colza", 40, 30),
    ("Champ de tournesol", "Parcelle", "Tournesol", 40, 30), ("Prairie", "Parcelle", "Prairie", 40, 30),
    ("Pommes de terre", "Parcelle", "Pomme de terre", 40, 30), ("Vigne", "Parcelle", "Vigne", 40, 30),
    ("Terre labourée", "Parcelle", "", 40, 30), ("Hangar", "Bâtiment", "Hangar", 30, 20),
    ("Stabulation", "Bâtiment", "Stabulation", 40, 22), ("Étable", "Bâtiment", "Étable", 25, 18),
    ("Silo", "Bâtiment", "Silo", 12, 12), ("Atelier", "Bâtiment", "Atelier", 18, 14),
    ("Maison", "Bâtiment", "Maison", 18, 14),
) + tuple((f"{name} ({group})", "Matériel", name, w, l)
          for group, tools in TOOL_RANGES.items() for name, w, l in tools)
# Dessin d'un matériel : la gamme d'outil l'emporte sur la catégorie et le nom.
EQUIPMENT_DETAIL = ("CASE WHEN COALESCE(tool_type, '') NOT IN ('', 'Aucun') "
                    "THEN substr(tool_type, instr(tool_type, ' : ') + 3) || ' ' || COALESCE(brand, '') "
                    "ELSE category || ' ' || COALESCE(brand, '') END || '|' || name")
# Fiches enregistrées : origine -> (table, colonne qui détermine le dessin)
SOURCES = {"Bâtiment": ("buildings", "category"), "Parcelle": ("fields", "crop"),
           "Matériel": ("equipment", EQUIPMENT_DETAIL)}


def table_size():
    values = {r["key"]: r["value"] for r in query("SELECT * FROM settings")}
    return (float(values.get("table_width", DEFAULT_TABLE[0])),
            float(values.get("table_depth", DEFAULT_TABLE[1])))


def set_table_size(width, depth):
    for key, value in (("table_width", width), ("table_depth", depth)):
        query("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))


def _entry(label, kind, name, detail, width, height, ref_id=None):
    return {"label": label, "kind": kind, "name": name, "detail": detail or "", "ref_id": ref_id,
            "width": float(width), "height": float(height)}


def catalog():
    """Fiches enregistrées d'abord, puis éléments libres."""
    entries = []
    for r in query("SELECT * FROM buildings ORDER BY name"):
        width, height = r["width"] or 20, r["length"] or 15
        entries.append(_entry(f"Bâtiment : {r['name']} ({r['category']}, {width:g} × {height:g} cm)",
                              "Bâtiment", r["name"], r["category"], width, height, r["id"]))
    for r in query("SELECT * FROM fields ORDER BY name"):
        entries.append(_entry(f"Parcelle : {r['name']} ({r['crop'] or 'sans culture'})",
                              "Parcelle", r["name"], r["crop"], 40, 30, r["id"]))
    for r in query(f"SELECT *, {EQUIPMENT_DETAIL} AS detail FROM equipment ORDER BY name"):
        detail = r["detail"]
        style = shapes.style_of("Matériel", detail).partition(":")[0]
        tool = (r["tool_type"] or "").partition(" : ")[2]
        width, height = (models.SIZES.get(style) or TOOL_SIZES.get(tool) or STYLE_SIZES.get(style)
                         or MACHINE_SIZES.get(r["category"], (8, 8)))
        entries.append(_entry(f"Matériel : {r['name']} ({r['category']})",
                              "Matériel", r["name"],
                              detail, width, height, r["id"]))
    entries += [_entry(f"Libre : {name}", kind, name, detail, width, height)
                for name, kind, detail, width, height in FREE]
    return entries


def load_items():
    """Plan enregistré, avec le nom et le type actuels des fiches liées."""
    items = query("SELECT kind, name, detail, ref_id, x, y, width, height, rotation "
                  "FROM diorama_items ORDER BY id")
    for item in items:
        if item["ref_id"] and item["kind"] in SOURCES:
            table, column = SOURCES[item["kind"]]
            found = query(f"SELECT name, {column} AS detail FROM {table} WHERE id = ?", (item["ref_id"],))
            if found:
                item["name"], item["detail"] = found[0]["name"], found[0]["detail"] or ""
    return items


def save_items(items):
    with closing(database.connect()) as db, db:
        db.execute("DELETE FROM diorama_items")
        db.executemany(
            "INSERT INTO diorama_items (kind, name, detail, ref_id, x, y, width, height, rotation) "
            "VALUES (:kind, :name, :detail, :ref_id, :x, :y, :width, :height, :rotation)", items)

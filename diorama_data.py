"""Données du diorama. Toutes les dimensions sont en centimètres."""
import json
from contextlib import closing

import database
import models
import shapes
from records import get_setting, query, set_setting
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
FREE += tuple((name, "Décor", name, w, l) for name, w, l in (
    ("Chemin", 60, 8), ("Cour en béton", 50, 35), ("Clôture", 30, 1.5), ("Haie", 40, 4), ("Arbre", 10, 10),
    ("Mare", 30, 20), ("Balle ronde", 4, 4), ("Balle carrée", 7, 3), ("Vache", 3, 8), ("Mouton", 2, 3.5)))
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


def machine_size(row):
    """Taille au 1/32 d'un matériel (fiche avec sa colonne `detail`)."""
    style = shapes.style_of("Matériel", row["detail"]).partition(":")[0]
    tool = (row["tool_type"] or "").partition(" : ")[2]
    return (models.SIZES.get(style) or TOOL_SIZES.get(tool) or STYLE_SIZES.get(style)
            or MACHINE_SIZES.get(row["category"], (8, 8)))


def set_record_size(kind, ref_id, width, length):
    """Une taille changée sur le plan est reportée sur la fiche (parcelle ou bâtiment)."""
    query(f"UPDATE {SOURCES[kind][0]} SET width = ?, length = ? WHERE id = ?", (width, length, ref_id))


def _resize_machines(items):
    """Une seule fois : les machines déjà posées prennent la taille de leur modèle."""
    if query("SELECT 1 FROM settings WHERE key = 'diorama_scale'"):
        return
    for item in items:
        if item["kind"] == "Matériel" and item["ref_id"]:
            found = query(f"SELECT *, {EQUIPMENT_DETAIL} AS detail FROM equipment WHERE id = ?", (item["ref_id"],))
            if found:
                item["width"], item["height"] = machine_size(found[0])
    save_items(items)
    query("INSERT INTO settings (key, value) VALUES ('diorama_scale', '1')")


def catalog():
    """Fiches enregistrées d'abord, puis éléments libres."""
    entries = []
    for r in query("SELECT * FROM buildings ORDER BY name"):
        width, height = r["width"] or 20, r["length"] or 15
        entries.append(_entry(f"Bâtiment : {r['name']} ({r['category']}, {width:g} × {height:g} cm)",
                              "Bâtiment", r["name"], r["category"], width, height, r["id"]))
    for r in query("SELECT * FROM fields ORDER BY name"):
        entries.append(_entry(f"Parcelle : {r['name']} ({r['crop'] or 'sans culture'})",
                              "Parcelle", r["name"], r["crop"], r["width"] or 40, r["length"] or 30, r["id"]))
    for r in query(f"SELECT *, {EQUIPMENT_DETAIL} AS detail FROM equipment ORDER BY name"):
        detail = r["detail"]
        width, height = machine_size(r)
        entries.append(_entry(f"Matériel : {r['name']} ({r['category']})",
                              "Matériel", r["name"],
                              detail, width, height, r["id"]))
    entries += [_entry(f"{'Décor' if kind == 'Décor' else 'Libre'} : {name}", kind, name, detail, width, height)
                for name, kind, detail, width, height in FREE]
    return entries


MAIN_PLAN = "Plan principal"


def plans():
    try:
        names = json.loads(get_setting("diorama_plans", "[]"))
    except ValueError:
        names = []
    return names or [MAIN_PLAN]


def current_plan():
    name = get_setting("diorama_plan", MAIN_PLAN)
    return name if name in plans() else plans()[0]


def set_current_plan(name):
    set_setting("diorama_plan", name)


def _check_name(name):
    name = name.strip()
    if not name or name in plans():
        raise ValueError("Choisis un nom qui n'est pas déjà utilisé.")
    return name


def new_plan(name, duplicate=False):
    name = _check_name(name)
    items = load_items() if duplicate else []
    set_setting("diorama_plans", json.dumps(plans() + [name], ensure_ascii=False))
    set_current_plan(name)
    save_items(items)


def rename_plan(name):
    name, old = _check_name(name), current_plan()
    set_setting("diorama_plans", json.dumps([name if p == old else p for p in plans()], ensure_ascii=False))
    query("UPDATE diorama_items SET plan = ? WHERE plan = ?", (name, old))
    set_current_plan(name)


def delete_plan():
    """Supprime le plan affiché ; il en reste toujours au moins un."""
    old = current_plan()
    others = [p for p in plans() if p != old]
    if not others:
        raise ValueError("C'est le seul plan : utilise « Effacer le plan ».")
    query("DELETE FROM diorama_items WHERE plan = ?", (old,))
    set_setting("diorama_plans", json.dumps(others, ensure_ascii=False))
    set_current_plan(others[0])


def load_items():
    """Plan enregistré, avec le nom, le type et les dimensions actuels des fiches liées."""
    items = query("SELECT kind, name, detail, ref_id, x, y, width, height, rotation, uid, hitch "
                  "FROM diorama_items WHERE plan = ? ORDER BY id", (current_plan(),))
    _resize_machines(items)
    for item in items:
        if item["ref_id"] and item["kind"] in SOURCES:
            table, column = SOURCES[item["kind"]]
            found = query(f"SELECT *, {column} AS fiche_detail FROM {table} WHERE id = ?", (item["ref_id"],))
            if found:
                item["name"], item["detail"] = found[0]["name"], found[0]["fiche_detail"] or ""
                if table != "equipment":  # parcelles et bâtiments : la fiche donne les dimensions
                    item["width"] = found[0]["width"] or item["width"]
                    item["height"] = found[0]["length"] or item["height"]
    return items


def save_items(items):
    plan = current_plan()
    with closing(database.connect()) as db, db:
        db.execute("DELETE FROM diorama_items WHERE plan = ?", (plan,))
        db.executemany(
            "INSERT INTO diorama_items "
            "(kind, name, detail, ref_id, x, y, width, height, rotation, uid, hitch, plan) VALUES "
            "(:kind, :name, :detail, :ref_id, :x, :y, :width, :height, :rotation, :uid, :hitch, :plan)",
            [{"uid": "", "hitch": "", **item, "plan": plan} for item in items])

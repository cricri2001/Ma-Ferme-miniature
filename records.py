"""Opérations sur les fiches et leurs photos, communes au logiciel et au téléphone."""
import datetime
from contextlib import closing
from pathlib import Path

import database
from schema import IMAGE_TABLES, TABLES


def query(sql, params=()):
    """Exécute une requête, valide et ferme la connexion."""
    with closing(database.connect()) as db, db:
        return [dict(row) for row in db.execute(sql, params).fetchall()]


def get_setting(key, default=""):
    found = query("SELECT value FROM settings WHERE key = ?", (key,))
    return found[0]["value"] if found else default


def set_setting(key, value):
    query("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, str(value)))


def fields_by_size():
    """Parcelles saisies en largeur et longueur (réglage), sinon en surface."""
    return get_setting("fields_by_size", "1") == "1"


def hidden_keys(table):
    """Champs masqués d'après les paramètres."""
    if table != "fields":
        return set()
    return {"area"} if fields_by_size() else {"width", "length"}


def missing_size(table, values):
    """Message si les dimensions d'une parcelle sont obligatoires et absentes."""
    if table == "fields" and fields_by_size() and not (values.get("width", 0) > 0 and values.get("length", 0) > 0):
        return "Merci de renseigner la largeur et la longueur de la parcelle."
    return ""


DATE_FIELDS = (("sow_date", "semis"), ("harvest_date", "récolte"))


def parse_day(text):
    try:
        return datetime.datetime.strptime((text or "").strip(), "%d/%m/%Y").date()
    except ValueError:
        return None


def invalid_dates(table, values):
    """Message si une date de culture est mal écrite (vide accepté)."""
    if table == "fields":
        for key, label in DATE_FIELDS:
            if (values.get(key) or "").strip() and parse_day(values[key]) is None:
                return f"Date de {label} à écrire JJ/MM/AAAA, par exemple 15/10/2026."
    return ""


def reminders(today=None, horizon=30):
    """Semis et récoltes prévus dans les jours qui viennent, ou dépassés."""
    today = today or datetime.date.today()
    found = []
    for field in query("SELECT * FROM fields"):
        for key, label, waiting in (("sow_date", "Semis", ("À planifier",)),
                                    ("harvest_date", "Récolte", ("Semée", "En croissance"))):
            day = parse_day(field[key])
            if day is None or field["status"] not in waiting or (day - today).days > horizon:
                continue
            left = (day - today).days
            when = "aujourd'hui" if left == 0 else (f"dans {left} j" if left > 0 else f"en retard de {-left} j")
            crop = f" ({field['crop']})" if field["crop"] not in (None, "", "Aucune") else ""
            found.append((day, f"{label} — {field['name']}{crop} : {field[key]}, {when}"))
    return [text for _, text in sorted(found)]


def get(table, record_id):
    rows = query(f"SELECT * FROM {table} WHERE id = ?", (record_id,))
    return rows[0] if rows else None


def rows(table):
    return query(f"SELECT * FROM {table} ORDER BY id DESC")


def _unlink(path):
    if path:
        Path(path).unlink(missing_ok=True)
        query("DELETE FROM photo_rotations WHERE path = ?", (path,))


def rotation(path):
    """Angle d'affichage enregistré (0, 90, 180 ou 270 degrés, sens horaire)."""
    found = query("SELECT angle FROM photo_rotations WHERE path = ?", (str(path),))
    return found[0]["angle"] if found else 0


def set_rotation(path, angle):
    if path:
        query("INSERT OR REPLACE INTO photo_rotations (path, angle) VALUES (?, ?)", (str(path), angle % 360))


def rotate_photo(table, record_id, photo_id, angle):
    photo = next((p for p in all_photos(table, record_id) if p["id"] == photo_id), None)
    if photo:
        set_rotation(photo["path"], rotation(photo["path"]) + angle)


def extra_photos(table, record_id):
    return query("SELECT * FROM photos WHERE owner_table = ? AND owner_id = ? ORDER BY id",
                 (table, record_id))


def all_photos(table, record_id):
    """Photo principale (identifiant 0) puis photos supplémentaires."""
    record = get(table, record_id)
    main = []
    if record and record.get("image_path"):
        main = [{"id": 0, "path": record["image_path"], "credit": record["image_credit"]}]
    return main + extra_photos(table, record_id)


def _set_cover(table, record_id, path, credit):
    query(f"UPDATE {table} SET image_path = ?, image_credit = ? WHERE id = ?", (path, credit, record_id))


def add_photo(table, record_id, path, credit=""):
    record = get(table, record_id)
    if table not in IMAGE_TABLES or record is None:
        _unlink(path)
    elif not record["image_path"]:
        _set_cover(table, record_id, path, credit)
    else:
        query("INSERT INTO photos (owner_table, owner_id, path, credit) VALUES (?, ?, ?, ?)",
              (table, record_id, path, credit))


def set_main_photo(table, record_id, photo_id):
    """Échange une photo supplémentaire avec la photo principale."""
    record = get(table, record_id)
    photo = next((p for p in extra_photos(table, record_id) if p["id"] == photo_id), None)
    if record is None or photo is None:
        return
    if record["image_path"]:
        query("UPDATE photos SET path = ?, credit = ? WHERE id = ?",
              (record["image_path"], record["image_credit"], photo_id))
    else:
        query("DELETE FROM photos WHERE id = ?", (photo_id,))
    _set_cover(table, record_id, photo["path"], photo["credit"])


def remove_photo(table, record_id, photo_id):
    photo = next((p for p in all_photos(table, record_id) if p["id"] == photo_id), None)
    if photo is None:
        return
    if photo_id:
        query("DELETE FROM photos WHERE id = ?", (photo_id,))
    else:
        remaining = extra_photos(table, record_id)
        first = remaining[0] if remaining else {"id": None, "path": "", "credit": ""}
        _set_cover(table, record_id, first["path"], first["credit"])
        if first["id"]:
            query("DELETE FROM photos WHERE id = ?", (first["id"],))
    _unlink(photo["path"])


def delete(table, record_id):
    if table in IMAGE_TABLES:
        for photo in all_photos(table, record_id):
            _unlink(photo["path"])
        query("DELETE FROM photos WHERE owner_table = ? AND owner_id = ?", (table, record_id))
    query(f"DELETE FROM {table} WHERE id = ?", (record_id,))


def buy_wish(record_id):
    """Déplace un souhait vers le matériel, avec ses photos, en une seule transaction."""
    with closing(database.connect()) as db, db:
        wish = db.execute("SELECT * FROM wishlist WHERE id = ?", (record_id,)).fetchone()
        if wish is None:
            return None
        notes = "\n".join(part for part in (wish["notes"], wish["shop"] and "Acheté chez : " + wish["shop"]) if part)
        new_id = db.execute(
            "INSERT INTO equipment (name, brand, category, scale, reference, condition, notes, price, "
            "purchase_date, image_path, image_credit, tool_type) VALUES (?, ?, ?, ?, ?, 'Neuf', ?, ?, ?, ?, ?, ?)",
            (wish["name"], wish["brand"], wish["category"], wish["scale"], wish["reference"], notes,
             wish["price"], datetime.date.today().strftime("%d/%m/%Y"), wish["image_path"], wish["image_credit"],
             wish["tool_type"])
        ).lastrowid
        db.execute("UPDATE photos SET owner_table = 'equipment', owner_id = ? "
                   "WHERE owner_table = 'wishlist' AND owner_id = ?", (new_id, record_id))
        db.execute("DELETE FROM wishlist WHERE id = ?", (record_id,))
    return new_id


def summary():
    """Chiffres du tableau de bord."""
    result = {name: query(f"SELECT COUNT(*) AS n FROM {name}")[0]["n"] for name in TABLES}
    for name in ("equipment", "wishlist"):
        result[name + "_value"] = query(f"SELECT TOTAL(price) AS v FROM {name}")[0]["v"]
    return result

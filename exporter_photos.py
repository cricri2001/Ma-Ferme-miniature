"""Rassemble les photos des fiches dans un zip, pour dessiner les visuels d'après elles.

Utilisation : python3 exporter_photos.py
La base et les photos ne sont que lues. Les copies du zip sont réduites (si PySide6
est installé) pour rester faciles à envoyer ; les originaux ne changent pas.
"""
import json
import re
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path

import database

TARGET = Path.home() / "photos_ferme.zip"
TABLES = ("equipment", "wishlist", "buildings")
MAX_SIDE = 1200
PER_RECORD = 3  # la photo principale puis deux autres


def reduced(path, angle):
    """Copie JPEG redressée et réduite, ou None si Qt ne peut pas la produire."""
    try:
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
        from PySide6.QtGui import QImageReader, QTransform
    except ImportError:
        return None
    QImageReader.setAllocationLimit(0)
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    image = reader.read()
    if image.isNull():
        return None
    if angle:
        image = image.transformed(QTransform().rotate(angle))
    if max(image.width(), image.height()) > MAX_SIDE:
        image = image.scaled(MAX_SIDE, MAX_SIDE, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    return bytes(data) if image.save(buffer, "JPEG", 85) else None


def export(target=TARGET):
    """Écrit le zip et renvoie un compte rendu."""
    records, missing, count = [], [], 0
    uri = Path(database.DB_PATH).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db, zipfile.ZipFile(target, "w") as archive:
        db.row_factory = sqlite3.Row
        angles = dict(db.execute("SELECT path, angle FROM photo_rotations").fetchall())
        for table in TABLES:
            for row in db.execute(f"SELECT * FROM {table} ORDER BY id").fetchall():
                record = {key: row[key] for key in ("id", "name", "brand", "category", "tool_type")
                          if key in row.keys()}
                record.update(table=table, photos=[])
                paths = [row["image_path"]] + [r["path"] for r in db.execute(
                    "SELECT path FROM photos WHERE owner_table = ? AND owner_id = ? ORDER BY id",
                    (table, row["id"]))]
                for stored in [p for p in paths if p][:PER_RECORD]:
                    source = Path(stored)
                    if not source.is_file():
                        missing.append(f"{row['name']} : {stored}")
                        continue
                    angle = angles.get(stored, 0)
                    data = reduced(source, angle)
                    slug = re.sub(r"[^A-Za-z0-9]+", "-", row["name"]).strip("-") or "fiche"
                    name = f"{table}-{row['id']}-{slug}-{len(record['photos']) + 1}"
                    name += ".jpg" if data else source.suffix.lower()
                    archive.writestr(name, data or source.read_bytes())
                    record["photos"].append({"file": name, "rotation": 0 if data else angle})
                    count += 1
                records.append(record)
        archive.writestr("fiches.json", json.dumps(records, ensure_ascii=False, indent=2))
    size = Path(target).stat().st_size / 1_000_000
    report = f"{count} photo(s) pour {len(records)} fiche(s) dans {target} ({size:.1f} Mo)."
    if missing:
        report += "\nPhotos introuvables :\n" + "\n".join(missing)
    return report


if __name__ == "__main__":
    try:
        print(export())
    except (OSError, sqlite3.Error) as error:
        raise SystemExit(f"Export impossible : {error}")

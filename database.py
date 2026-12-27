"""Couche SQLite de MiniFarm Manager."""
from pathlib import Path
import os
import shutil
import sqlite3
import sys

from schema import CROPS
from search import normalize


def _database_path():
    """À côté des sources ; dans le dossier utilisateur pour la version compilée."""
    local = Path(__file__).resolve().parent / "minifarm.db"
    if not getattr(sys, "frozen", False):
        return local
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    folder = base / "MiniFarmManager"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "minifarm.db"
    if not target.exists() and local.exists():
        shutil.copy2(local, target)
    return target


DB_PATH = _database_path()


def connect():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS equipment (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            brand TEXT DEFAULT '',
            category TEXT DEFAULT 'Tracteur',
            scale TEXT DEFAULT '1/32',
            reference TEXT DEFAULT '',
            condition TEXT DEFAULT 'Bon état',
            notes TEXT DEFAULT '',
            image_path TEXT DEFAULT '',
            image_credit TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS fields (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            crop TEXT DEFAULT '',
            area REAL DEFAULT 0,
            status TEXT DEFAULT 'À planifier',
            notes TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS buildings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT DEFAULT 'Hangar',
            width REAL DEFAULT 0,
            length REAL DEFAULT 0,
            notes TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS diorama_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            kind TEXT DEFAULT 'Objet',
            x REAL DEFAULT 0,
            y REAL DEFAULT 0,
            width REAL DEFAULT 80,
            height REAL DEFAULT 50
        );
        CREATE TABLE IF NOT EXISTS wishlist (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            brand TEXT DEFAULT '',
            category TEXT DEFAULT 'Tracteur',
            tool_type TEXT DEFAULT '',
            scale TEXT DEFAULT '1/32',
            reference TEXT DEFAULT '',
            price REAL DEFAULT 0,
            shop TEXT DEFAULT '',
            notes TEXT DEFAULT '',
            image_path TEXT DEFAULT '',
            image_credit TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_table TEXT NOT NULL,
            owner_id INTEGER NOT NULL,
            path TEXT NOT NULL,
            credit TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS manual_quotes (
            id INTEGER PRIMARY KEY AUTOINCREMENT, culture TEXT NOT NULL, price REAL NOT NULL, day TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS photo_rotations (path TEXT PRIMARY KEY, angle INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
        """)
        for table, column, definition in (
            ("equipment", "image_path", "TEXT DEFAULT ''"),
            ("equipment", "image_credit", "TEXT DEFAULT ''"),
            ("equipment", "price", "REAL DEFAULT 0"),
            ("equipment", "purchase_date", "TEXT DEFAULT ''"),
            ("equipment", "tool_type", "TEXT DEFAULT ''"),
            ("wishlist", "tool_type", "TEXT DEFAULT ''"),
            ("buildings", "image_path", "TEXT DEFAULT ''"),
            ("buildings", "image_credit", "TEXT DEFAULT ''"),
            ("fields", "width", "REAL DEFAULT 0"),
            ("fields", "length", "REAL DEFAULT 0"),
            ("diorama_items", "uid", "TEXT DEFAULT ''"),
            ("diorama_items", "hitch", "TEXT DEFAULT ''"),
            ("diorama_items", "plan", "TEXT DEFAULT 'Plan principal'"),
            ("fields", "sow_date", "TEXT DEFAULT ''"),
            ("fields", "harvest_date", "TEXT DEFAULT ''"),
            ("diorama_items", "rotation", "REAL DEFAULT 0"),
            ("diorama_items", "ref_id", "INTEGER"),
            ("diorama_items", "detail", "TEXT DEFAULT ''"),
        ):
            if column not in {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}:
                db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        # Ancien plan en points d'écran (zone 950 × 600) → centimètres (190 × 120).
        if not db.execute("SELECT 1 FROM settings WHERE key = 'diorama_unit'").fetchone():
            db.execute("UPDATE diorama_items SET x = (x - 20) / 5.0, y = (y - 20) / 5.0, "
                       "width = width / 5.0, height = height / 5.0")
            db.execute("INSERT INTO settings (key, value) VALUES ('diorama_unit', 'cm')")
        # Cultures saisies à la main (« blé », « MAIS ») → orthographe de la liste.
        known = {normalize(crop): crop for crop in CROPS}
        for row in db.execute("SELECT id, crop FROM fields").fetchall():
            crop = known.get(normalize(row["crop"]).strip())
            if crop and crop != row["crop"]:
                db.execute("UPDATE fields SET crop = ? WHERE id = ?", (crop, row["id"]))

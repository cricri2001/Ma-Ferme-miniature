"""Couche SQLite de MiniFarm Manager."""
from pathlib import Path
import sqlite3

DB_PATH = Path(__file__).resolve().parent / "minifarm.db"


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
            image_path TEXT DEFAULT ''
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
        """)
        columns = {row["name"] for row in db.execute("PRAGMA table_info(equipment)")}
        if "image_path" not in columns:
            db.execute("ALTER TABLE equipment ADD COLUMN image_path TEXT DEFAULT ''")

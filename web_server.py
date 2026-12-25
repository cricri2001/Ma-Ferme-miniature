"""Interface téléphone : petit serveur web sur le réseau Wi-Fi local.

N'utilise que la bibliothèque standard et la même base SQLite que le logiciel.
"""
import hashlib
import hmac
import html
import math
import os
import secrets
import socket
import threading
import time
import urllib.parse
import uuid
from contextlib import closing
from email import policy
from email.parser import BytesParser
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import database
import pwa
from schema import TABLES

PORT = 8765

STYLE = """
body{margin:0;font-family:sans-serif;background:#eef2ed;color:#243328}
nav{display:flex;flex-wrap:wrap;background:#263d30}
nav a{color:white;padding:14px 10px;text-decoration:none;flex:1;text-align:center}
main{padding:14px;max-width:640px;margin:auto}
.card{display:flex;gap:12px;align-items:center;background:white;border-radius:8px;
padding:12px;margin:10px 0;text-decoration:none;color:inherit}
.card img{width:88px;height:66px;object-fit:cover;border-radius:4px}
label{display:block;margin-top:12px;font-weight:600}
input,select,textarea{box-sizing:border-box;width:100%;font-size:16px;padding:10px;
border:1px solid #cbd7cb;border-radius:6px;background:white}
button,.button{display:block;box-sizing:border-box;width:100%;margin-top:16px;padding:13px;
border:0;border-radius:6px;background:#356b45;color:white;font-size:16px;text-align:center;text-decoration:none}
.danger{background:#9b3b32}.error{color:#9b3b32;font-weight:700}
.photo,svg{width:100%;height:auto;border-radius:8px}
"""


def esc(value):
    return html.escape("" if value is None else str(value), quote=True)


def image_type(data):
    """Type MIME d'après le contenu, ou None si ce n'est pas une image."""
    for start, mime in ((b"\xff\xd8\xff", "image/jpeg"), (b"\x89PNG", "image/png"),
                        (b"GIF8", "image/gif"), (b"BM", "image/bmp"),
                        (b"II*\x00", "image/tiff"), (b"MM\x00*", "image/tiff")):
        if data.startswith(start):
            return mime
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def query(sql, params=()):
    with closing(database.connect()) as db, db:
        return db.execute(sql, params).fetchall()


def access_code():
    """Code à 6 chiffres, conservé à côté de la base (jamais versionné)."""
    path = Path(database.DB_PATH).parent / "web_code.txt"
    if path.exists():
        code = path.read_text().strip()
        if len(code) == 6 and code.isdigit():
            return code
    code = f"{secrets.randbelow(1_000_000):06d}"
    path.write_text(code)
    return code


def local_address():
    """Adresse de l'ordinateur sur le réseau local."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect(("10.255.255.255", 1))  # aucun paquet n'est envoyé
            return sock.getsockname()[0]
        except OSError:
            return "127.0.0.1"


class WebServer(ThreadingHTTPServer):
    daemon_threads = True
    # Sous Windows, cette option permettrait à deux programmes d'occuper le même port.
    allow_reuse_address = os.name != "nt"

    def __init__(self, image_folder, port=PORT, host="0.0.0.0"):
        super().__init__((host, port), Handler)
        self.image_folder = Path(image_folder)
        self.code = access_code()
        self.token = hmac.new(self.code.encode(), b"session", hashlib.sha256).hexdigest()
        self.revision = 0  # augmente à chaque modification faite depuis le téléphone
        self.failures = []
        self.lock = threading.Lock()

    @property
    def url(self):
        return f"http://{local_address()}:{self.server_port}"

    def start(self):
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def stop(self):
        self.shutdown()
        self.server_close()


class Handler(BaseHTTPRequestHandler):
    timeout = 60

    def log_message(self, *args):
        pass

    # ----- réponses -----
    def reply(self, body, content_type="text/html; charset=utf-8", status=200, headers=()):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def page(self, content, status=200, menu=True):
        links = [("/", "Accueil")] + [("/" + k, v["title"]) for k, v in TABLES.items()] + [("/diorama", "Diorama")]
        nav = "<nav>" + "".join(f'<a href="{u}">{t}</a>' for u, t in links) + "</nav>" if menu else ""
        self.reply(("<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'>"
                    "<meta name='viewport' content='width=device-width,initial-scale=1'>"
                    f"<title>MiniFarm</title>{pwa.HEAD}<style>{STYLE}</style></head><body>{nav}<main>{content}</main></body></html>"
                    ).encode("utf-8"), status=status)

    def redirect(self, location, headers=()):
        self.reply(b"", status=303, headers=[("Location", location), *headers])

    def not_found(self):
        self.page("<h1>Page introuvable</h1>", status=404)

    # ----- accès -----
    def logged_in(self):
        cookie = SimpleCookie(self.headers.get("Cookie", "")).get("minifarm")
        return bool(cookie) and hmac.compare_digest(cookie.value.encode(), self.server.token.encode())

    def login_page(self, message="", status=200):
        self.page(f"<h1>🚜 MiniFarm</h1><p class='error'>{esc(message)}</p>"
                  "<form method='post' action='/connexion'><label>Code affiché dans le logiciel</label>"
                  "<input name='code' inputmode='numeric' autocomplete='off' required>"
                  "<button>Entrer</button></form>", status=status, menu=False)

    def login(self, form):
        with self.server.lock:
            now = time.monotonic()
            self.server.failures = [t for t in self.server.failures if now - t < 60]
            if len(self.server.failures) >= 5:
                return self.login_page("Trop d'essais. Patiente une minute.", 429)
            if form.get("code", "").strip() != self.server.code:
                self.server.failures.append(now)
                return self.login_page("Code incorrect.", 403)
        self.redirect("/", [("Set-Cookie", f"minifarm={self.server.token}; Path=/; "
                             "Max-Age=31536000; HttpOnly; SameSite=Strict")])

    # ----- lecture -----
    def parts(self):
        return [p for p in urllib.parse.urlsplit(self.path).path.split("/") if p]

    def record(self, table, record_id):
        if not record_id.isdecimal() or len(record_id) > 12:
            return None
        rows = query(f"SELECT * FROM {table} WHERE id = ?", (int(record_id),))
        return dict(rows[0]) if rows else None

    def public_file(self):
        """Fichiers d'installation : lisibles sans code, ils ne contiennent aucune donnée."""
        path = urllib.parse.urlsplit(self.path).path
        if path == "/manifest.webmanifest":
            self.reply(pwa.MANIFEST.encode("utf-8"), "application/manifest+json")
        elif path == "/sw.js":
            self.reply(pwa.SERVICE_WORKER.encode("utf-8"), "text/javascript; charset=utf-8")
        elif path in ("/icon-192.png", "/icon-512.png"):
            self.reply(pwa.icon(int(path[6:9])), "image/png")
        else:
            return False
        return True

    def do_GET(self):
        if self.public_file():
            return
        if not self.logged_in():
            return self.login_page()
        parts = self.parts()
        if not parts:
            return self.home()
        if parts == ["diorama"]:
            return self.diorama()
        if len(parts) == 2 and parts[0] == "photo":
            return self.photo(parts[1])
        table = parts[0]
        if table not in TABLES:
            return self.not_found()
        if len(parts) == 1:
            return self.listing(table)
        if len(parts) == 2 and parts[1] == "nouveau":
            return self.form(table, {})
        record = self.record(table, parts[1]) if len(parts) == 2 else None
        if record is None:
            return self.not_found()
        self.form(table, record)

    def home(self):
        cards = "".join(
            f"<a class='card' href='/{table}'><b>{spec['title']}</b> : "
            f"{query(f'SELECT COUNT(*) FROM {table}')[0][0]}</a>"
            for table, spec in TABLES.items())
        self.page("<h1>Ma ferme miniature</h1>" + cards)

    def listing(self, table):
        cards = []
        for row in query(f"SELECT * FROM {table} ORDER BY id DESC"):
            row = dict(row)
            picture = f"<img src='/photo/{row['id']}' alt=''>" if row.get("image_path") else ""
            details = " · ".join(
                f"{esc(label)} : {esc(row[key])}"
                for key, label in TABLES[table]["columns"][1:] if row[key] not in (None, ""))
            cards.append(f"<a class='card' href='/{table}/{row['id']}'>{picture}"
                         f"<div><b>{esc(row['name'])}</b><br><small>{details}</small></div></a>")
        self.page(f"<h1>{TABLES[table]['title']}</h1><a class='button' href='/{table}/nouveau'>＋ Ajouter</a>"
                  + ("".join(cards) or "<p>Aucune fiche.</p>"))

    def form(self, table, record, message="", status=200):
        record_id = record.get("id")
        rows = []
        for key, label, kind, options in TABLES[table]["fields"]:
            value = record.get(key, "")
            if kind == "image":
                if record_id and record.get("image_path"):
                    rows.append(f"<img class='photo' src='/photo/{record_id}' alt='Photo actuelle'>")
                widget = "<input type='file' name='image' accept='image/*'>"
            elif kind == "choice":
                choices = options + ([value] if value and value not in options else [])
                widget = f"<select name='{key}'>" + "".join(
                    f"<option{' selected' if c == value else ''}>{esc(c)}</option>" for c in choices) + "</select>"
            elif kind == "notes":
                widget = f"<textarea name='{key}' rows='3'>{esc(value)}</textarea>"
            elif kind == "number":
                widget = f"<input type='number' step='any' min='0' name='{key}' value='{esc(value or 0)}'>"
            else:
                widget = f"<input name='{key}' value='{esc(value)}'>"
            rows.append(f"<label>{esc(label)}</label>{widget}")
        target = f"/{table}/{record_id}" if record_id else f"/{table}/nouveau"
        delete = ""
        if record_id:
            delete = (f"<form method='post' action='/{table}/{record_id}/supprimer' "
                      "onsubmit=\"return confirm('Supprimer cet élément ?')\">"
                      "<button class='danger'>Supprimer</button></form>")
        self.page(f"<h1>{TABLES[table]['title']}</h1><p class='error'>{esc(message)}</p>"
                  f"<form method='post' action='{target}' enctype='multipart/form-data'>"
                  + "".join(rows) + "<button>Enregistrer</button></form>" + delete, status=status)

    def photo(self, record_id):
        record = self.record("equipment", record_id)
        path = Path(record["image_path"]) if record and record["image_path"] else None
        if path is None or not path.is_file():
            return self.not_found()
        data = path.read_bytes()
        self.reply(data, image_type(data) or "application/octet-stream")

    def diorama(self):
        colors = {"Parcelle": "#a8c98d", "Bâtiment": "#c6b49b"}
        shapes = "".join(
            f"<rect x='{r['x']:.0f}' y='{r['y']:.0f}' width='{r['width']:.0f}' height='{r['height']:.0f}' "
            f"fill='{colors.get(r['kind'], '#dddddd')}' stroke='#55715a' stroke-width='2'/>"
            for r in query("SELECT kind, x, y, width, height FROM diorama_items ORDER BY id"))
        self.page("<h1>Diorama</h1><p>Consultation seule : le plan se modifie sur l'ordinateur.</p>"
                  "<svg viewBox='0 0 1000 650'><rect x='20' y='20' width='950' height='600' "
                  f"fill='#dcebd3' stroke='#55715a' stroke-width='2'/>{shapes}</svg>")

    # ----- écriture -----
    def read_form(self, limit=None):
        """Renvoie (champs texte, contenu du fichier envoyé)."""
        length = int(self.headers.get("Content-Length") or 0)
        if length < 0 or (limit and length > limit):
            raise ValueError("Envoi trop volumineux")
        body = self.rfile.read(length)
        content_type = self.headers.get("Content-Type", "")
        if not content_type.startswith("multipart/form-data"):
            return dict(urllib.parse.parse_qsl(body.decode("utf-8"), keep_blank_values=True)), b""
        message = BytesParser(policy=policy.HTTP).parsebytes(
            b"Content-Type: " + content_type.encode("latin-1") + b"\r\n\r\n" + body)
        values, upload = {}, b""
        for part in message.iter_parts():
            name = part.get_param("name", header="content-disposition")
            data = part.get_payload(decode=True) or b""
            if name == "image":
                upload = data
            elif name:
                values[name] = data.decode("utf-8", "replace")
        return values, upload

    def do_POST(self):
        origin = self.headers.get("Origin")
        if origin and urllib.parse.urlsplit(origin).netloc != self.headers.get("Host"):
            return self.page("<h1>Requête refusée</h1>", status=403, menu=False)
        parts = self.parts()
        try:
            if parts == ["connexion"]:
                return self.login(self.read_form(limit=1000)[0])
            if not self.logged_in():
                return self.login_page("Saisis d'abord le code.", 403)
            if len(parts) < 2 or parts[0] not in TABLES:
                return self.not_found()
            table = parts[0]
            record = {} if parts[1] == "nouveau" else self.record(table, parts[1])
            if record is None:
                return self.not_found()
            values, upload = self.read_form()
            if parts[2:] == ["supprimer"] and record:
                return self.delete(table, record)
            if len(parts) == 2:
                return self.save(table, record, values, upload)
            self.not_found()
        except (ValueError, UnicodeError) as error:
            self.page(f"<p class='error'>{esc(error)}</p>", status=400)

    def save(self, table, record, values, upload):
        data = {}
        for key, _, kind, _ in TABLES[table]["fields"]:
            if kind == "image" or key not in values:
                continue
            if kind == "number":
                number = float(values[key].replace(",", ".") or 0)
                if not math.isfinite(number):
                    raise ValueError("Nombre invalide")
                data[key] = min(max(number, 0), 1_000_000)
            else:
                data[key] = values[key].strip()
        if not data.get("name"):
            return self.form(table, {**record, **data}, "Merci de renseigner le nom.", 400)
        old_image = ""
        if upload and table == "equipment":
            mime = image_type(upload)
            if not mime:
                return self.form(table, {**record, **data}, "Ce fichier n'est pas une image reconnue.", 400)
            self.server.image_folder.mkdir(parents=True, exist_ok=True)
            path = self.server.image_folder / f"{uuid.uuid4()}.{mime.split('/')[1]}"
            path.write_bytes(upload)
            data["image_path"], data["image_credit"] = str(path), "Photo envoyée depuis le téléphone"
            old_image = record.get("image_path")
        keys = list(data)
        if record:
            query(f"UPDATE {table} SET {', '.join(k + ' = ?' for k in keys)} WHERE id = ?",
                  [*data.values(), record["id"]])
        else:
            query(f"INSERT INTO {table} ({', '.join(keys)}) VALUES ({', '.join('?' for _ in keys)})",
                  list(data.values()))
        if old_image:
            Path(old_image).unlink(missing_ok=True)
        self.server.revision += 1
        self.redirect("/" + table)

    def delete(self, table, record):
        query(f"DELETE FROM {table} WHERE id = ?", (record["id"],))
        if record.get("image_path"):
            Path(record["image_path"]).unlink(missing_ok=True)
        self.server.revision += 1
        self.redirect("/" + table)

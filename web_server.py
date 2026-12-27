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
from string import Template
import uuid
from email import policy
from email.parser import BytesParser
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cotations
import view3d
import database
import diorama_data
import pwa
from design import COLORS
import records
import search
import shapes
import shops
from records import query
from schema import IMAGE_TABLES, TABLES, format_value, money

PORT = 8765

STYLE = Template("""
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,sans-serif;font-size:16px;line-height:1.4;background:$bg;color:$text}
nav{position:sticky;top:0;z-index:1;display:flex;flex-wrap:wrap;background:$sidebar}
nav a{color:$sidebar_text;min-height:44px;padding:12px 4px 8px;text-decoration:none;flex:1 0 25%;
text-align:center;white-space:nowrap;border-bottom:4px solid transparent}
nav a[aria-current]{background:$sidebar_active;border-bottom-color:$accent;font-weight:700}
main{padding:16px;max-width:640px;margin:auto}
h1{font-size:24px;margin:8px 0 12px}h2{font-size:19px;margin:28px 0 8px}
.card{display:flex;gap:12px;align-items:center;background:$surface;border:1px solid $border;border-radius:10px;
padding:14px;margin:10px 0;text-decoration:none;color:inherit;min-height:48px}
.card img{width:88px;height:66px;object-fit:cover;border-radius:6px}
small,.muted{color:$muted}
label{display:block;margin-top:14px;font-weight:600}
input,select,textarea{width:100%;font-size:16px;padding:11px;margin-top:4px;min-height:48px;
border:1px solid $border_strong;border-radius:8px;background:$surface;color:$text}
button,.button{display:block;width:100%;margin-top:14px;padding:13px;min-height:48px;cursor:pointer;
border:1px solid $primary;border-radius:8px;background:$primary;color:white;font-size:16px;font-weight:600;
text-align:center;text-decoration:none}
.secondary,.turns button{background:$surface;color:$text;border-color:$border_strong}
.danger{background:$surface;color:$danger;border-color:$danger}.error{color:$danger;font-weight:700}
:focus-visible{outline:3px solid $focus;outline-offset:2px}
.photo,svg{width:100%;height:auto;border-radius:8px}
.frame{display:block;aspect-ratio:1}.frame img{width:100%;height:100%;object-fit:contain}
.turns{display:flex;gap:8px}.turns form{flex:1}
svg{background:$surface}.filters button{margin-top:8px}
summary{min-height:48px;padding:13px 2px;cursor:pointer;font-weight:600}
""").substitute(COLORS)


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


def svg_shape(shape):
    if shape[0] == "rect":
        _, x, y, w, h, color = shape
        return f"<rect x='{x:g}' y='{y:g}' width='{w:g}' height='{h:g}' fill='{color}'/>"
    if shape[0] == "ellipse":
        _, x, y, w, h, color = shape
        return f"<ellipse cx='{x + w / 2:g}' cy='{y + h / 2:g}' rx='{w / 2:g}' ry='{h / 2:g}' fill='{color}'/>"
    if shape[0] == "polygon":
        points = " ".join(f"{x:g},{y:g}" for x, y in shape[1])
        return f"<polygon points='{points}' fill='{shape[2]}'/>"
    _, x1, y1, x2, y2, color, thickness = shape
    return (f"<line x1='{x1:g}' y1='{y1:g}' x2='{x2:g}' y2='{y2:g}' stroke='{color}' "
            f"stroke-width='{thickness:g}'/>")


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

    def renew_code(self):
        """Nouveau code : les téléphones déjà connectés devront le saisir."""
        (Path(database.DB_PATH).parent / "web_code.txt").unlink(missing_ok=True)
        self.code = access_code()
        self.token = hmac.new(self.code.encode(), b"session", hashlib.sha256).hexdigest()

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
        links = [("/", "Accueil")] + [("/" + k, v["title"]) for k, v in TABLES.items()] + [("/diorama", "Diorama"), ("/cotations", "Cours")]
        section = "/" + (self.parts() or [""])[0]
        section = "/diorama" if section == "/diorama3d" else section
        nav = "<nav aria-label='Rubriques'>" + "".join(
            f'<a href="{u}"' + (' aria-current="page"' if u == section else "") + f'>{t}</a>'
            for u, t in links) + "</nav>" if menu else ""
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
        if parts == ["diorama3d"]:
            return self.diorama_3d()
        if parts == ["cotations"]:
            return self.quotes()
        if len(parts) == 3 and parts[0] == "photo" and parts[1] in IMAGE_TABLES:
            record = self.record(parts[1], parts[2])
            return self.send_image(record["image_path"] if record else None)
        if len(parts) == 2 and parts[0] == "extra" and parts[1].isdecimal() and len(parts[1]) <= 12:
            found = query("SELECT path FROM photos WHERE id = ?", (int(parts[1]),))
            return self.send_image(found[0]["path"] if found else None)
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
        figures = records.summary()
        cards = []
        for table, spec in TABLES.items():
            value = figures.get(table + "_value")
            total = f" — {money(value)}" if value else ""
            cards.append(f"<a class='card' href='/{table}'><div><b>{spec['title']}</b> : {figures[table]}{total}</div></a>")
        due = "".join(f"<div class='card'><div>📅 {esc(text)}</div></div>" for text in records.reminders())
        self.page("<h1>Ma ferme miniature</h1>" + due + "".join(cards))

    def listing(self, table):
        spec = TABLES[table]
        asked = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query))
        text = asked.get("q", "")
        filters = {key: asked.get(key, "") for key, _, _ in search.filter_fields(spec)}
        controls = f"<input type='search' name='q' placeholder='Rechercher' value='{esc(text)}'>"
        for key, label, options in search.filter_fields(spec):
            controls += f"<select name='{key}'><option value=''>{esc(label)} : tous</option>" + "".join(
                f"<option{' selected' if o == filters[key] else ''}>{esc(o)}</option>" for o in options) + "</select>"
        # Filtres repliés pour laisser voir la liste ; ouverts quand l'un d'eux agit.
        active = " open" if any(filters.values()) else ""
        search_box, _, selects = controls.partition("<select")
        if selects:
            controls = f"{search_box}<details{active}><summary>Filtres</summary><select{selects}</details>"
        cards = []
        for row in records.rows(table):
            if not search.matches(row, spec, text, filters):
                continue
            picture = ""
            if row.get("image_path"):
                picture = (f"<img src='/photo/{table}/{row['id']}' alt='' "
                           f"style='transform:rotate({records.rotation(row['image_path'])}deg)'>")
            details = " · ".join(
                f"{esc(label)} : {esc(format_value(key, row[key]))}"
                for key, label in spec["columns"][1:]
                if key not in records.hidden_keys(table) and format_value(key, row[key]))
            cards.append(f"<a class='card' href='/{table}/{row['id']}'>{picture}"
                         f"<div><b>{esc(row['name'])}</b><br><small>{details}</small></div></a>")
        self.page(f"<h1>{spec['title']}</h1><a class='button' href='/{table}/nouveau'>＋ Ajouter</a>"
                  f"<form class='filters' method='get' action='/{table}'>{controls}<button class='secondary'>Rechercher</button></form>"
                  + ("".join(cards) or "<p class='muted'>Aucune fiche à afficher.</p>"))

    def gallery(self, table, record_id):
        """Photos d'une fiche enregistrée, avec ajout et suppression."""
        base = f"/{table}/{record_id}"
        content = "<h2>Photos</h2>"
        for photo in records.all_photos(table, record_id):
            source = f"/extra/{photo['id']}" if photo["id"] else f"/photo/{table}/{record_id}"
            content += (f"<a class='frame' href='{source}'><img src='{source}' alt='Photo' "
                        f"style='transform:rotate({records.rotation(photo['path'])}deg)'></a><div class='turns'>")
            for action, text in (("gauche", "⟲ Pivoter"), ("droite", "Pivoter ⟳")):
                content += (f"<form method='post' action='{base}/photos/{photo['id']}/{action}'>"
                            f"<button>{text}</button></form>")
            content += "</div>"
            if photo["id"]:
                content += (f"<form method='post' action='{base}/photos/{photo['id']}/principale'>"
                            "<button>Choisir comme principale</button></form>")
            content += (f"<form method='post' action='{base}/photos/{photo['id']}/supprimer' "
                        "onsubmit=\"return confirm('Supprimer cette photo ?')\">"
                        "<button class='danger'>Supprimer la photo</button></form>")
        return content + (f"<form method='post' action='{base}/photos' enctype='multipart/form-data'>"
                          "<label>Ajouter des photos</label>"
                          "<input type='file' name='image' accept='image/*' multiple required>"
                          "<button>Envoyer</button></form>")

    def form(self, table, record, message="", status=200):
        record_id = record.get("id")
        rows = []
        for key, label, kind, options in TABLES[table]["fields"]:
            if key in records.hidden_keys(table):
                continue
            value = record.get(key, "")
            if kind == "image":
                if record_id:
                    continue  # les photos sont gérées dans la galerie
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
        extra = ""
        if record_id:
            if table in IMAGE_TABLES:
                extra += self.gallery(table, record_id)
            if table == "wishlist":
                extra += "<h2>Où l'acheter</h2>" + "".join(
                    f"<a class='button secondary' href='{esc(url)}' target='_blank' rel='noopener'>{esc(label)}</a>"
                    for _, label, url in shops.links(shops.query_for(record)))
                extra += (f"<form method='post' action='/wishlist/{record_id}/acheter' "
                          "onsubmit=\"return confirm('Ajouter au matériel ?')\">"
                          "<button>Acheté : ajouter au matériel</button></form>")
            extra += (f"<form method='post' action='/{table}/{record_id}/supprimer' "
                      "onsubmit=\"return confirm('Supprimer cet élément ?')\">"
                      "<button class='danger'>Supprimer la fiche</button></form>")
        self.page(f"<h1>{TABLES[table]['title']}</h1><p class='error'>{esc(message)}</p>"
                  f"<form method='post' action='{target}' enctype='multipart/form-data'>"
                  + "".join(rows) + "<button>Enregistrer</button></form>" + extra, status=status)

    def quotes(self, error=""):
        data = cotations.cached()
        cards = "".join(
            f"<div class='card'><div><b>{esc(r['culture'])}</b> : {cotations.price_text(r['price'])} "
            f"{esc(r['unit'])} ({cotations.change_text(r['change'])})<br><small>"
            f"{esc(' · '.join(p for p in (r['market'], r['stage'], r['date']) if p))}</small>"
            + (f"<form method='post' action='/cotations/supprimer'><input type='hidden' name='id' "
               f"value='{r['manual_id']}'><button class='danger'>Supprimer la saisie</button></form>"
               if "manual_id" in r else "")
            + "</div></div>"
            for r in cotations.visible_rows(data))
        self.page(f"<h1>Cotations des cultures</h1><p class='error'>{esc(error)}</p>"
                  f"<p>{esc(cotations.notice())}</p><p>{esc(cotations.describe(data))}</p>"
                  + ("<form method='post' action='/cotations'><button>Actualiser</button></form>"
                     if cotations.needed_services() else "") +
                  "<h2>Saisir un cours</h2><form method='post' action='/cotations/saisir'><select name='culture'>"
                  + "".join(f"<option>{esc(c)}</option>" for c in cotations.choices())
                  + "</select><label>Prix en €/t</label><input type='number' step='0.01' min='1' name='price' required>"
                  "<button>Ajouter</button></form>"
                  f"{cards}<p><small>Prix de gros hebdomadaires en France, hors TVA.<br>"
                  f"{esc(cotations.SOURCE)}</small></p>")

    def send_image(self, stored):
        path = Path(stored) if stored else None
        if path is None or not path.is_file():
            return self.not_found()
        data = path.read_bytes()
        self.reply(data, image_type(data) or "application/octet-stream")

    def diorama(self):
        width, depth = diorama_data.table_size()
        content = ""
        for item in sorted(diorama_data.load_items(), key=lambda i: not shapes.is_ground(i["kind"], i["detail"])):
            x, y, w, h = item["x"], item["y"], item["width"], item["height"]
            name = item["name"]
            size = max(0.8, min(3.5, w / max(len(name), 1) * 1.6, h * 0.3))
            drawn = "".join(svg_shape(s) for s in shapes.drawing(shapes.style_of(item["kind"], item["detail"]), w, h))
            extra = ""
            if item["kind"] == "Matériel":  # nom en infobulle, ou sous le plan quand on touche
                drawn = f"<title>{esc(name)}</title>{drawn}"
                extra = (f" data-nom='{esc(name)}' "
                         "onclick=\"document.getElementById('nom').textContent=this.dataset.nom\"")
            elif item["kind"] != "Décor":
                drawn += (f"<text x='{w / 2:g}' y='{h / 2:g}' font-size='{size:g}' text-anchor='middle' "
                          "dominant-baseline='middle' stroke='white' stroke-width='0.7' paint-order='stroke'>"
                          f"{esc(name)}</text>")
            content += (f"<g transform='translate({x:g} {y:g}) rotate({item['rotation'] or 0:g} {w / 2:g} {h / 2:g})'"
                        f"{extra}>{drawn}</g>")
        self.page(f"<h1>Diorama</h1><p>{esc(diorama_data.current_plan())} — table de {width:g} × {depth:g} cm. Consultation seule.</p>"
                  "<a class='button' href='/diorama3d'>Vue 3D</a>"
                  f"<svg viewBox='-2 -2 {width + 4:g} {depth + 4:g}'><rect width='{width:g}' height='{depth:g}' "
                  f"fill='#dcebd3' stroke='#55715a' stroke-width='0.6'/>{content}</svg><p id='nom'></p>")

    def diorama_3d(self):
        asked = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query))
        try:
            azimuth, elevation = int(asked.get("a", 30)) % 360, min(max(int(asked.get("e", 40)), 20), 90)
        except ValueError:
            azimuth, elevation = 30, 40
        table = diorama_data.table_size()
        faces = view3d.scene(diorama_data.load_items(), table, azimuth, elevation)
        x1, y1, x2, y2 = view3d.bounds(faces)
        drawn = "".join(f"<polygon points='{' '.join(f'{x:.1f},{y:.1f}' for x, y in points)}' "
                        f"fill='{color}' stroke='{color}' stroke-width='0.15'/>" for points, color in faces)
        turns = "".join(f"<a class='button' href='/diorama3d?a={a % 360}&amp;e={e}'>{text}</a> " for text, a, e in (
            ("⟲ Tourner", azimuth + 30, elevation), ("Tourner ⟳", azimuth - 30, elevation),
            ("▲ Dessus", azimuth, min(elevation + 15, 90)), ("▼ Côté", azimuth, max(elevation - 15, 20))))
        self.page(f"<h1>Diorama 3D</h1><p>{turns}</p>"
                  f"<svg viewBox='{x1 - 2:.1f} {y1 - 2:.1f} {x2 - x1 + 4:.1f} {y2 - y1 + 4:.1f}'>{drawn}</svg>"
                  "<p>Pince l'écran pour zoomer.</p><a href='/diorama'>Retour au plan</a>")

    # ----- écriture -----
    def read_form(self, limit=None):
        """Renvoie (champs texte, liste des fichiers envoyés)."""
        length = int(self.headers.get("Content-Length") or 0)
        if length < 0 or (limit and length > limit):
            raise ValueError("Envoi trop volumineux")
        body = self.rfile.read(length)
        content_type = self.headers.get("Content-Type", "")
        if not content_type.startswith("multipart/form-data"):
            return dict(urllib.parse.parse_qsl(body.decode("utf-8"), keep_blank_values=True)), []
        message = BytesParser(policy=policy.HTTP).parsebytes(
            b"Content-Type: " + content_type.encode("latin-1") + b"\r\n\r\n" + body)
        values, uploads = {}, []
        for part in message.iter_parts():
            name = part.get_param("name", header="content-disposition")
            data = part.get_payload(decode=True) or b""
            if name == "image":
                if data:
                    uploads.append(data)
            elif name:
                values[name] = data.decode("utf-8", "replace")
        return values, uploads

    def store_images(self, uploads):
        """Enregistre les fichiers après avoir vérifié que tous sont des images."""
        types = [image_type(data) for data in uploads]
        if not all(types):
            raise ValueError("Ce fichier n'est pas une image reconnue.")
        self.server.image_folder.mkdir(parents=True, exist_ok=True)
        paths = []
        for data, mime in zip(uploads, types):
            path = self.server.image_folder / f"{uuid.uuid4()}.{mime.split('/')[1]}"
            path.write_bytes(data)
            paths.append(str(path))
        return paths

    def done(self, location):
        self.server.revision += 1
        self.redirect(location)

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
            if parts == ["cotations"]:
                self.read_form(limit=1000)
                try:
                    cotations.update()
                except OSError as error:
                    return self.quotes(f"Téléchargement impossible : {error}")
                return self.done("/cotations")
            if parts == ["cotations", "saisir"]:
                values = self.read_form(limit=1000)[0]
                price = float(values.get("price", "").replace(",", "."))
                if values.get("culture") not in cotations.choices() or not 0 < price <= 5000:
                    return self.quotes("Saisie invalide.")
                cotations.add_manual(values["culture"], price)
                return self.done("/cotations")
            if parts == ["cotations", "supprimer"]:
                quote = self.read_form(limit=1000)[0].get("id", "")
                if quote.isdecimal() and len(quote) <= 12:
                    cotations.delete_manual(int(quote))
                return self.done("/cotations")
            if len(parts) < 2 or parts[0] not in TABLES:
                return self.not_found()
            table = parts[0]
            record = {} if parts[1] == "nouveau" else self.record(table, parts[1])
            if record is None:
                return self.not_found()
            values, uploads = self.read_form()
            if len(parts) == 2:
                return self.save(table, record, values, uploads)
            if record:
                return self.action(table, record["id"], parts[2:], uploads)
            self.not_found()
        except (ValueError, UnicodeError) as error:
            self.page(f"<p class='error'>{esc(error)}</p>", status=400)

    def action(self, table, record_id, action, uploads):
        back = f"/{table}/{record_id}"
        if action == ["supprimer"]:
            records.delete(table, record_id)
            return self.done("/" + table)
        if action == ["acheter"] and table == "wishlist":
            records.buy_wish(record_id)
            return self.done("/equipment")
        if table in IMAGE_TABLES and action == ["photos"]:
            for path in self.store_images(uploads):
                records.add_photo(table, record_id, path, "Photo envoyée depuis le téléphone")
            return self.done(back)
        if table in IMAGE_TABLES and len(action) == 3 and action[0] == "photos" and action[1].isdecimal():
            if action[2] in ("gauche", "droite"):
                records.rotate_photo(table, record_id, int(action[1]), -90 if action[2] == "gauche" else 90)
                return self.done(back)
            change = {"supprimer": records.remove_photo, "principale": records.set_main_photo}.get(action[2])
            if change:
                change(table, record_id, int(action[1]))
                return self.done(back)
        self.not_found()

    def save(self, table, record, values, uploads):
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
        missing = records.missing_size(table, data) or records.invalid_dates(table, data)
        if missing:
            return self.form(table, {**record, **data}, missing, 400)
        if uploads and not record and table in IMAGE_TABLES:
            if not all(image_type(u) for u in uploads):
                return self.form(table, data, "Ce fichier n'est pas une image reconnue.", 400)
            data["image_path"] = self.store_images(uploads[:1])[0]
            data["image_credit"] = "Photo envoyée depuis le téléphone"
        keys = list(data)
        if record:
            query(f"UPDATE {table} SET {', '.join(k + ' = ?' for k in keys)} WHERE id = ?",
                  [*data.values(), record["id"]])
        else:
            query(f"INSERT INTO {table} ({', '.join(keys)}) VALUES ({', '.join('?' for _ in keys)})",
                  list(data.values()))
        self.done("/" + table)

"""Éléments nécessaires pour installer l'interface téléphone comme application."""
import json
import struct
import zlib
from functools import lru_cache
from pathlib import Path

ICONS = Path(__file__).resolve().parent / "icons"

MANIFEST = json.dumps({
    "name": "Ma ferme miniature",
    "short_name": "Ma ferme",
    "id": "/",
    "start_url": "/",
    "scope": "/",
    "display": "standalone",
    "background_color": "#eef2ed",
    "theme_color": "#263d30",
    "icons": [
        {"src": f"/icon-{size}.png", "sizes": f"{size}x{size}", "type": "image/png", "purpose": purpose}
        for size in (192, 512) for purpose in ("any", "maskable")
    ],
}, ensure_ascii=False)

# Aucune donnée en cache : seul un message s'affiche si l'ordinateur est injoignable.
SERVICE_WORKER = """
self.addEventListener('fetch', event => {
  if (event.request.mode !== 'navigate') return;
  event.respondWith(fetch(event.request).catch(() => new Response(
    '<meta charset="utf-8"><meta name="viewport" content="width=device-width">' +
    '<h2>Ordinateur injoignable</h2><p>Lance MiniFarm Manager et vérifie le Wi-Fi.</p>' +
    '<p><a href="/">Réessayer</a></p>',
    {headers: {'Content-Type': 'text/html; charset=utf-8'}})));
});
"""

HEAD = ("<link rel='manifest' href='/manifest.webmanifest'>"
        "<link rel='icon' href='/icon-192.png'>"
        "<meta name='theme-color' content='#263d30'>"
        "<script>if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js')</script>")


def _color(x, y):
    """Dessin d'un tracteur sur un carré de côté 100."""
    for cx, cy, radius in ((36, 63, 15), (70, 68, 10)):  # roues
        distance = (x - cx) ** 2 + (y - cy) ** 2
        if distance <= (radius * 0.4) ** 2:
            return (232, 200, 74)
        if distance <= radius ** 2:
            return (30, 36, 32)
    if 31 <= x <= 49 and 29 <= y <= 45:  # vitre
        return (207, 230, 240)
    if (27 <= x <= 53 and 25 <= y <= 60) or (50 <= x <= 77 and 45 <= y <= 63):  # cabine et capot
        return (232, 200, 74)
    if 64 <= x <= 68 and 31 <= y <= 45:  # échappement
        return (30, 36, 32)
    return (53, 107, 69)


@lru_cache(maxsize=None)
def icon(size):
    """Image PNG de l'icône : la photo de `icons/`, sinon un tracteur dessiné."""
    photo = ICONS / f"icon-{size}.png"
    if photo.is_file():
        return photo.read_bytes()
    rows = b"".join(
        b"\x00" + bytes(v for i in range(size)
                        for v in _color((i + 0.5) * 100 / size, (j + 0.5) * 100 / size))
        for j in range(size))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")

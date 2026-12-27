"""Cours des cultures en France, d'après le portail Agri-food de la Commission européenne.

Prix de gros hebdomadaires hors TVA, communiqués par les États membres (CC BY 4.0).
"""
import datetime
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import database
import records

API = "https://api.tech.ec.europa.eu/agrifood/api/"
SERVICES = ("cereal/prices", "oilseeds/prices")
SOURCE = "Source : Commission européenne, DG AGRI, Agri-food Data Portal (CC BY 4.0)"
LIVE_URL = "https://www.terre-net.fr/marche-agricole/ble-tendre/terme"

# (mot dans le nom anglais, nom affiché) : le premier trouvé l'emporte.
NAMES = (("durum", "Blé dur"), ("breadmaking", "Blé tendre meunier"), ("feed wheat", "Blé fourrager"),
         ("wheat", "Blé tendre"), ("malting barley", "Orge brassicole"), ("barley", "Orge fourragère"),
         ("maize", "Maïs"), ("oat", "Avoine"), ("rye", "Seigle"), ("triticale", "Triticale"),
         ("sorghum", "Sorgho"), ("rapeseed", "Colza"), ("sunflower", "Tournesol"), ("soya", "Soja"))


CURRENT_STATUS = ("Semée", "En croissance")
OILSEEDS = ("Colza", "Tournesol", "Soja")
CROP_QUOTES = {
    "Blé": ("Blé tendre meunier", "Blé fourrager", "Blé tendre"),
    "Blé dur": ("Blé dur",),
    "Orge": ("Orge brassicole", "Orge fourragère"),
    "Avoine": ("Avoine",), "Seigle": ("Seigle",), "Triticale": ("Triticale",), "Maïs": ("Maïs",),
    "Colza": ("Colza",), "Tournesol": ("Tournesol",),
    "Céréales": tuple(name for _, name in NAMES if name not in OILSEEDS),
}


def current_only():
    return records.get_setting("quotes_current_only", "1") == "1"


def current_crops():
    """Cultures des parcelles semées ou en croissance."""
    found = records.query("SELECT DISTINCT crop FROM fields WHERE status IN (?, ?) ORDER BY crop", CURRENT_STATUS)
    return [r["crop"] for r in found if r["crop"] not in (None, "", "Aucune")]


def wanted():
    """Noms des cours à montrer, ou None pour tous."""
    if not current_only():
        return None
    return {name for crop in current_crops() for name in CROP_QUOTES.get(crop, ())}


def needed_services():
    names = wanted()
    if names is None:
        return SERVICES
    cereal, oilseeds = SERVICES
    return tuple(s for s, used in ((cereal, names - set(OILSEEDS)), (oilseeds, names & set(OILSEEDS))) if used)


def add_manual(culture, price, day=None):
    records.query("INSERT INTO manual_quotes (culture, price, day) VALUES (?, ?, ?)",
                  (culture, round(price, 2), (day or datetime.date.today()).isoformat()))


def delete_manual(quote_id):
    records.query("DELETE FROM manual_quotes WHERE id = ?", (quote_id,))


def choices():
    """Cultures proposées à la saisie, celles en cours d'abord."""
    current = [name for crop in current_crops() for name in CROP_QUOTES.get(crop, ())]
    return list(dict.fromkeys(current + [name for _, name in NAMES]))


def manual_rows():
    """Dernière saisie de chaque culture, avec l'écart à la précédente."""
    series = {}
    for row in records.query("SELECT * FROM manual_quotes ORDER BY day, id"):
        series.setdefault(row["culture"], []).append(row)
    result = []
    for culture, rows in sorted(series.items()):
        last = rows[-1]
        change = round(last["price"] - rows[-2]["price"], 2) if len(rows) > 1 else None
        result.append({"culture": culture, "market": "Saisie manuelle", "stage": "", "price": last["price"],
                       "change": change, "unit": "€/t", "manual_id": last["id"],
                       "date": datetime.date.fromisoformat(last["day"]).strftime("%d/%m/%Y")})
    return result


def visible_rows(data):
    """Les saisies manuelles, toujours montrées, puis les cours téléchargés utiles."""
    names = wanted()
    return manual_rows() + [r for r in data["rows"] if names is None or r["culture"] in names]


def notice():
    """Explique ce qui est demandé quand seules les cultures en cours le sont."""
    if not current_only():
        return ""
    crops = current_crops()
    if not crops:
        return ("Aucune culture en cours : passe une parcelle en « Semée » ou « En croissance » "
                "pour voir ses cours.")
    text = "Cultures en cours : " + ", ".join(crops) + "."
    without = [c for c in crops if c not in CROP_QUOTES]
    if without:
        text += " Pas de cotation pour : " + ", ".join(without) + "."
    return text


def cache_path():
    return Path(database.DB_PATH).parent / "cotations.json"


def _first(row, *keys):
    for key in keys:
        if row.get(key):
            return str(row[key]).strip()
    return ""


def parse_price(value):
    """Accepte « €217,58 », « €133.19 » ou « €1,234.50 »."""
    text = re.sub(r"[^0-9.,]", "", str(value))
    found = re.fullmatch(r"(.*?)(?:[.,](\d{1,2}))?", text)
    whole = re.sub(r"[.,]", "", found.group(1))
    return float(f"{whole}.{found.group(2) or 0}") if whole else None


def parse_date(value):
    for pattern in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(str(value)[:10], pattern).date()
        except ValueError:
            pass
    return None


def french_name(product):
    lower = product.lower()
    return next((name for word, name in NAMES if word in lower), product)


def summarize(rows, since=None):
    """Dernier prix de chaque culture et marché, avec l'écart au relevé précédent."""
    series = {}
    for row in rows:
        product = _first(row, "productName", "product")
        lower = product.lower()
        # Les tourteaux et les huiles ne sont pas des cultures.
        if not product or re.search(r"\b(meal|cake|oil)\b", lower):
            continue
        day = parse_date(_first(row, "beginDate", "referencePeriod"))
        price = parse_price(row.get("price", ""))
        if day is None or price is None or (since and day < since):
            continue
        key = (french_name(product), _first(row, "marketName", "market"),
               _first(row, "stageName", "marketStage", "stage"))
        series.setdefault(key, {})[day] = (price, _first(row, "unit"))
    result = []
    for (name, market, stage), values in sorted(series.items()):
        days = sorted(values)
        price, unit = values[days[-1]]
        change = round(price - values[days[-2]][0], 2) if len(days) > 1 else None
        result.append({"culture": name, "market": market, "stage": stage, "price": price,
                       "change": change, "unit": "€/t" if unit.lower() in ("", "tonne", "tonnes", "t") else unit,
                       "date": days[-1].strftime("%d/%m/%Y")})
    return result


def fetch_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": "MiniFarmManager/0.1", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.loads(response.read().decode("utf-8"))


def _service(name, since, today):
    base = API + name + "?memberStateCodes=FR"
    period = "&" + urllib.parse.urlencode({"beginDate": since.strftime("%d/%m/%Y"),
                                           "endDate": today.strftime("%d/%m/%Y")})
    try:
        return fetch_json(base + period)
    except urllib.error.HTTPError as error:
        if error.code != 400:
            raise
        return fetch_json(base)  # service sans filtre de dates : on filtre ensuite


def diagnose(received):
    """Décrit une réponse dont aucun cours n'a pu être tiré."""
    if not isinstance(received, list):
        return f"réponse inattendue : {str(received)[:300]}"
    if not received:
        return "le service n'a renvoyé aucun relevé"
    return f"{len(received)} relevés illisibles, exemple : {json.dumps(received[0], ensure_ascii=False)[:400]}"


def update():
    """Télécharge les cours et les garde sur le disque. Lève une erreur si rien n'arrive."""
    today = datetime.date.today()
    since = today - datetime.timedelta(days=60)
    rows, errors = [], []
    services = needed_services()
    if not services:
        return cached()  # rien à demander
    for name in services:
        try:
            received = _service(name, since, today)
            found = summarize(received, since) if isinstance(received, list) else []
            if not found:
                errors.append(f"{name} : {diagnose(received)}")
            rows += found
        except (OSError, ValueError, AttributeError, TypeError) as error:
            errors.append(f"{name} : {error}")
    if not rows:
        raise OSError("Aucun cours reçu. " + " ; ".join(errors))
    data = {"updated": datetime.datetime.now().isoformat(timespec="minutes"), "rows": rows, "errors": errors,
            "services": list(services)}
    target = cache_path()
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    temporary.replace(target)
    return data


def cached():
    """Derniers cours enregistrés, consultables sans Internet."""
    try:
        return json.loads(cache_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"updated": "", "rows": [], "errors": []}


def is_stale(data):
    services = needed_services()
    if not services:
        return False
    if set(services) - set(data.get("services", SERVICES)):
        return True  # une culture ajoutée depuis le dernier téléchargement
    try:
        age = datetime.datetime.now() - datetime.datetime.fromisoformat(data["updated"])
    except (KeyError, ValueError):
        return True
    return age > datetime.timedelta(hours=12)


def describe(data):
    if not data["updated"]:
        return "Aucun cours enregistré pour le moment."
    when = datetime.datetime.fromisoformat(data["updated"]).strftime("%d/%m/%Y à %H:%M")
    partial = " Certaines cultures n'ont pas pu être chargées." if data.get("errors") else ""
    return f"Cours téléchargés le {when}.{partial}"


def change_text(value):
    return "—" if value is None else ("=" if value == 0 else f"{value:+.2f}".replace(".", ","))


def price_text(value):
    return f"{value:.2f}".replace(".", ",")

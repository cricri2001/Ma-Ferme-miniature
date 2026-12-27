"""Où acheter un modèle souhaité : liens de recherche (sans dépendance).

Les boutiques sont interrogées par Google (« site: »), qui reste valable même
si elles changent leur moteur de recherche.
"""
from urllib.parse import urlencode


def _google(query, **extra):
    return "https://www.google.com/search?" + urlencode({"q": query, **extra})


def _shop(domain):
    return lambda query: _google(f"{query} site:{domain}")


SHOPS = (  # (groupe, nom affiché, fabrique d'adresse)
    ("Tous les sites", "Google Shopping (comparer les prix)", lambda q: _google(q, tbm="shop")),
    ("Tous les sites", "Recherche Google", lambda q: _google(q + " miniature")),
    ("Boutiques de miniatures", "UniversMini (neuf et occasion)", _shop("universmini.com")),
    ("Boutiques de miniatures", "JJMstore", _shop("jjmstore.fr")),
    ("Boutiques de miniatures", "Marketoy", _shop("marketoy.com")),
    ("Boutiques de miniatures", "Promodis", _shop("promodis.fr")),
    ("Occasion et généralistes", "eBay", lambda q: "https://www.ebay.fr/sch/i.html?" + urlencode({"_nkw": q})),
    ("Occasion et généralistes", "Leboncoin",
     lambda q: "https://www.leboncoin.fr/recherche?" + urlencode({"text": q})),
    ("Occasion et généralistes", "Amazon", lambda q: "https://www.amazon.fr/s?" + urlencode({"k": q})),
)


def query_for(record):
    """« Case IH 1455 1/32 » : marque, modèle et échelle, sans doublon."""
    name = str(record.get("name") or "").strip()
    brand = str(record.get("brand") or "").strip()
    scale = str(record.get("scale") or "").strip()
    parts = [brand if brand.lower() not in name.lower() else "", name]
    if scale and scale != "Autre" and scale not in name:
        parts.append(scale)
    return " ".join(part for part in parts if part)


def links(query):
    return [(group, label, build(query)) for group, label, build in SHOPS]

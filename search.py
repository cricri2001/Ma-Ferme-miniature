"""Recherche et filtres des listes, sans tenir compte des accents ni de la casse."""
import unicodedata


def normalize(value):
    text = unicodedata.normalize("NFKD", "" if value is None else str(value))
    return "".join(c for c in text if not unicodedata.combining(c)).casefold()


def filter_fields(spec):
    """Listes déroulantes proposées comme filtres : les choix visibles dans le tableau."""
    visible = {key for key, _ in spec["columns"]}
    return [(key, label, options) for key, label, kind, options in spec["fields"]
            if kind == "choice" and key in visible]


def matches(row, spec, text="", filters=None):
    haystack = normalize(" ".join(str(row.get(k) or "") for k in
                                  [key for key, _ in spec["columns"]] + ["reference"]))
    if any(word not in haystack for word in normalize(text).split()):
        return False
    return all(not value or row.get(key) == value for key, value in (filters or {}).items())

"""Définition des fiches, partagée entre le logiciel et l'interface téléphone."""

# Chaque champ : (colonne, libellé, type, choix)
CROPS = ["Aucune", "Blé", "Blé dur", "Orge", "Avoine", "Seigle", "Triticale", "Céréales", "Maïs",
         "Colza", "Tournesol", "Prairie", "Luzerne", "Pomme de terre", "Betterave", "Vigne", "Autre"]

TABLES = {
    "equipment": {
        "title": "Matériel",
        "columns": [("name", "Modèle"), ("brand", "Marque"), ("category", "Catégorie"),
                    ("reference", "Référence"), ("condition", "État"), ("price", "Prix (€)")],
        "fields": [
            ("name", "Nom du modèle", "text", None),
            ("brand", "Marque", "text", None),
            ("category", "Catégorie", "choice", ["Tracteur", "Moissonneuse", "Remorque", "Outil", "Autre"]),
            ("scale", "Échelle", "choice", ["1/32", "1/16", "1/43", "Autre"]),
            ("reference", "Référence", "text", None),
            ("condition", "État", "choice", ["Neuf", "Très bon état", "Bon état", "À restaurer"]),
            ("price", "Prix d'achat (€)", "number", None),
            ("purchase_date", "Date d'achat (JJ/MM/AAAA)", "text", None),
            ("notes", "Notes", "notes", None),
            ("image", "Photo", "image", None),
        ],
    },
    "wishlist": {
        "title": "Souhaits",
        "columns": [("name", "Modèle"), ("brand", "Marque"), ("category", "Catégorie"),
                    ("price", "Prix estimé (€)"), ("shop", "Où le trouver")],
        "fields": [
            ("name", "Nom du modèle", "text", None),
            ("brand", "Marque", "text", None),
            ("category", "Catégorie", "choice", ["Tracteur", "Moissonneuse", "Remorque", "Outil", "Autre"]),
            ("scale", "Échelle", "choice", ["1/32", "1/16", "1/43", "Autre"]),
            ("reference", "Référence", "text", None),
            ("price", "Prix estimé (€)", "number", None),
            ("shop", "Où le trouver", "text", None),
            ("notes", "Notes", "notes", None),
            ("image", "Photo", "image", None),
        ],
    },
    "fields": {
        "title": "Parcelles",
        "columns": [("name", "Parcelle"), ("crop", "Culture"), ("area", "Surface (m²)"), ("status", "Statut")],
        "fields": [
            ("name", "Nom", "text", None),
            ("crop", "Culture", "choice", CROPS),
            ("area", "Surface en m²", "number", None),
            ("status", "Statut", "choice", ["À planifier", "Semée", "En croissance", "Récoltée"]),
            ("notes", "Notes", "notes", None),
        ],
    },
    "buildings": {
        "title": "Bâtiments",
        "columns": [("name", "Bâtiment"), ("category", "Type"), ("width", "Largeur (cm)"), ("length", "Longueur (cm)")],
        "fields": [
            ("name", "Nom", "text", None),
            ("category", "Type", "choice", ["Hangar", "Stabulation", "Étable", "Silo", "Atelier", "Maison", "Autre"]),
            ("width", "Largeur (cm)", "number", None),
            ("length", "Longueur (cm)", "number", None),
            ("notes", "Notes", "notes", None),
        ],
    },
}


# Fiches qui acceptent des photos.
IMAGE_TABLES = tuple(name for name, spec in TABLES.items()
                     if any(kind == "image" for _, _, kind, _ in spec["fields"]))


def money(value):
    return f"{value or 0:,.2f}".replace(",", " ").replace(".", ",") + " €"


def format_value(key, value):
    """Texte affiché dans les listes."""
    if key == "price":
        return money(value) if value else ""
    return "" if value is None else str(value)

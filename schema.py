"""Définition des fiches, partagée entre le logiciel et l'interface téléphone."""

# Chaque champ : (colonne, libellé, type, choix)
CROPS = ["Aucune", "Blé", "Blé dur", "Orge", "Avoine", "Seigle", "Triticale", "Céréales", "Maïs",
         "Colza", "Tournesol", "Prairie", "Luzerne", "Pomme de terre", "Betterave", "Vigne", "Autre"]

# Gammes d'outils : gamme -> (outil, largeur, longueur en cm au 1/32)
TOOL_RANGES = {
    "Travail du sol": (("Charrue", 9, 13), ("Déchaumeur", 10, 9), ("Herse rotative", 10, 6),
                       ("Cultivateur", 10, 9), ("Rouleau", 14, 6)),
    "Semis": (("Semoir à céréales", 10, 8), ("Semoir monograine", 12, 8), ("Planteuse", 10, 12)),
    "Fertilisation": (("Épandeur à engrais", 8, 7), ("Épandeur à fumier", 8, 17), ("Tonne à lisier", 9, 19)),
    "Protection": (("Pulvérisateur", 16, 12),),
    "Fenaison": (("Faucheuse", 10, 10), ("Faneuse", 16, 9), ("Andaineur", 12, 14), ("Presse", 9, 14),
                 ("Enrubanneuse", 8, 10)),
    "Récolte": (("Barre de coupe", 18, 6), ("Cueilleur à maïs", 16, 7), ("Arracheuse", 10, 20)),
    "Manutention": (("Chargeur frontal", 8, 9), ("Godet", 7, 4), ("Fourche", 7, 6)),
    "Transport": (("Benne", 9, 20), ("Plateau à paille", 9, 22), ("Bétaillère", 9, 20)),
}
TOOL_TYPES = ["Aucun"] + [f"{group} : {tool[0]}" for group, tools in TOOL_RANGES.items() for tool in tools]

TABLES = {
    "equipment": {
        "title": "Matériel",
        "columns": [("name", "Modèle"), ("brand", "Marque"), ("category", "Catégorie"), ("tool_type", "Gamme d'outil"),
                    ("reference", "Référence"), ("condition", "État"), ("price", "Prix (€)")],
        "fields": [
            ("name", "Nom du modèle", "text", None),
            ("brand", "Marque", "text", None),
            ("category", "Catégorie", "choice", ["Tracteur", "Moissonneuse", "Remorque", "Outil", "Autre"]),
            ("tool_type", "Gamme d'outil", "choice", TOOL_TYPES),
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
        "columns": [("name", "Modèle"), ("brand", "Marque"), ("category", "Catégorie"), ("tool_type", "Gamme d'outil"),
                    ("price", "Prix estimé (€)"), ("shop", "Où le trouver")],
        "fields": [
            ("name", "Nom du modèle", "text", None),
            ("brand", "Marque", "text", None),
            ("category", "Catégorie", "choice", ["Tracteur", "Moissonneuse", "Remorque", "Outil", "Autre"]),
            ("tool_type", "Gamme d'outil", "choice", TOOL_TYPES),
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
        "columns": [("name", "Parcelle"), ("crop", "Culture"), ("width", "Largeur (cm)"), ("length", "Longueur (cm)"),
                    ("area", "Surface (m²)"), ("status", "Statut"),
                    ("sow_date", "Semis"), ("harvest_date", "Récolte")],
        "fields": [
            ("name", "Nom", "text", None),
            ("crop", "Culture", "choice", CROPS),
            ("width", "Largeur (cm)", "number", None),
            ("length", "Longueur (cm)", "number", None),
            ("area", "Surface en m²", "number", None),
            ("status", "Statut", "choice", ["À planifier", "Semée", "En croissance", "Récoltée"]),
            ("sow_date", "Date de semis (JJ/MM/AAAA)", "text", None),
            ("harvest_date", "Date de récolte (JJ/MM/AAAA)", "text", None),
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
            ("image", "Photo", "image", None),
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
    if key in ("width", "length", "area"):
        return f"{value:g}" if value else ""
    if key == "tool_type" and value == "Aucun":
        return ""
    return "" if value is None else str(value)

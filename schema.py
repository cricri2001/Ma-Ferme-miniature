"""Définition des fiches, partagée entre le logiciel et l'interface téléphone."""

# Chaque champ : (colonne, libellé, type, choix)
TABLES = {
    "equipment": {
        "title": "Matériel",
        "columns": [("name", "Modèle"), ("brand", "Marque"), ("category", "Catégorie"),
                    ("reference", "Référence"), ("condition", "État")],
        "fields": [
            ("name", "Nom du modèle", "text", None),
            ("brand", "Marque", "text", None),
            ("category", "Catégorie", "choice", ["Tracteur", "Moissonneuse", "Remorque", "Outil", "Autre"]),
            ("scale", "Échelle", "choice", ["1/32", "1/16", "1/43", "Autre"]),
            ("reference", "Référence", "text", None),
            ("condition", "État", "choice", ["Neuf", "Très bon état", "Bon état", "À restaurer"]),
            ("notes", "Notes", "notes", None),
            ("image", "Photo", "image", None),
        ],
    },
    "fields": {
        "title": "Parcelles",
        "columns": [("name", "Parcelle"), ("crop", "Culture"), ("area", "Surface (m²)"), ("status", "Statut")],
        "fields": [
            ("name", "Nom", "text", None),
            ("crop", "Culture", "text", None),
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
            ("category", "Type", "choice", ["Hangar", "Étable", "Silo", "Atelier", "Autre"]),
            ("width", "Largeur (cm)", "number", None),
            ("length", "Longueur (cm)", "number", None),
            ("notes", "Notes", "notes", None),
        ],
    },
}

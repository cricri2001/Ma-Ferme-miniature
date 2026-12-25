# MiniFarm Manager

Logiciel de gestion de ferme miniature à l'échelle 1/32, avec création de dioramas 2D et 3D.

Première étape : application Python avec PySide6 et SQLite, tableau de bord, inventaire du matériel, parcelles et éditeur de diorama 2D. La vue 3D interactive sera ajoutée dans une étape suivante.

## Installation Ubuntu

```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Mises à jour

Dans la version installée depuis le dépôt avec `git clone`, clique sur
**Vérifier les mises à jour** dans la barre latérale. Le logiciel vérifie
GitHub et propose de télécharger les nouveaux commits. Il ne force jamais
l'écrasement de modifications locales et conserve la base de données
`minifarm.db`. Après une mise à jour, l'application redémarre toute seule
(sauf si les dépendances ont changé).

La mise à jour intégrée des exécutables compilés (Windows/Linux) sera ajoutée
lorsque le projet publiera des versions dans GitHub Releases.

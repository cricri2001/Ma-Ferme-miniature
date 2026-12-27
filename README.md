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

## Fonctions

- Matériel et liste de souhaits : recherche, filtres, fiche détaillée avec
  plusieurs photos, prix et date d'achat. « Acheté » déplace un souhait vers le
  matériel.
- Diorama à l'échelle (en cm) : ajout des bâtiments, parcelles et matériels
  enregistrés, dessin selon le type ou la culture, rotation, dimensions,
  suppression d'un élément, taille de la table.
- Cotations des cultures en France (prix de gros hebdomadaires de la
  Commission européenne), consultables aussi sans Internet après un premier
  téléchargement.
- Bouton « Icône sur le bureau » pour lancer le logiciel sans terminal.

## Depuis le téléphone

Au lancement, la barre latérale affiche une adresse et un code. Sur un
téléphone connecté au même réseau Wi-Fi, ouvre l'adresse dans le navigateur et
saisis le code. Le logiciel doit rester ouvert. La connexion n'est pas
chiffrée : à réserver au Wi-Fi de la maison.

Si la page ne s'ouvre pas, autorise le port 8765 dans le pare-feu
(Ubuntu avec ufw : `sudo ufw allow 8765/tcp` ; Windows : autoriser Python sur
les réseaux privés).

### Installer sur un téléphone Android (Chrome)

L'adresse IP de l'ordinateur doit être fixe.

1. Dans Chrome, ouvrir `chrome://flags/#unsafely-treat-insecure-origin-as-secure`.
2. Saisir l'adresse affichée par le logiciel (avec `http://` et `:8765`),
   choisir **Enabled**, puis **Relaunch**.
3. Ouvrir l'adresse, saisir le code, puis menu **⋮** → **Ajouter à l'écran
   d'accueil** → **Installer**.

## Mises à jour

Dans la version installée depuis le dépôt avec `git clone`, clique sur
**Vérifier les mises à jour** dans la barre latérale. Le logiciel vérifie
GitHub et propose de télécharger les nouveaux commits. Il ne force jamais
l'écrasement de modifications locales et conserve la base de données
`minifarm.db`. Après une mise à jour, l'application redémarre toute seule
(sauf si les dépendances ont changé).

La mise à jour intégrée des exécutables compilés (Windows/Linux) sera ajoutée
lorsque le projet publiera des versions dans GitHub Releases.

## Outils, paramètres et photos

- Chaque fiche de matériel peut recevoir une **gamme d'outil** (travail du sol, semis, fenaison…).
- Le bouton ⚙, en bas à gauche, ouvre les paramètres.
- Les cotations ne portent, par défaut, que sur les cultures en cours.
- `python3 exporter_photos.py` (ou ⚙ → Exporter les photos) crée `photos_ferme.zip` dans votre dossier personnel.

## Diorama

- Deux doigts sur le pavé tactile (ou la molette) pour zoomer ; tirer le fond pour se déplacer ; « Vue entière » pour revenir.
- « Atteler / Dételer » place une remorque derrière un tracteur ou un chariot télescopique.
- Le nom d'une machine apparaît au survol.
- « Vue 3D… » montre la table en volumes (aussi sur le téléphone).
- Outils attelés à l'avant ou à l'arrière, décor, plusieurs plans, « Annuler » et export en image.

## Cultures et cours

- Dates de semis et de récolte sur les parcelles, avec rappels sur le tableau de bord.
- « Saisir un cours… » quand le service de la Commission européenne ne répond pas.

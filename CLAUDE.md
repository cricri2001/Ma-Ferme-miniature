# MiniFarm Manager — notes pour éviter les régressions

Application Python (PySide6 + SQLite) de gestion d'une ferme miniature, usage
personnel, non destinée à la diffusion. Interface et commentaires en français.

## Livraison
- Envoyer chaque modification sur `main` sans redemander : le bouton
  « Vérifier les mises à jour » ne voit que ce qui est sur GitHub.
- Une erreur au démarrage rend ce bouton inaccessible : vérifier au minimum
  `python3 -m py_compile *.py`, et lancer l'application si PySide6 est disponible.
- Ne jamais versionner la base (`*.db`).

## Comportements à conserver

### Photos (`image_search.py`)
- Aucune limitation : pas de filtre ni d'avertissement de licence, pas de
  réduction ni de conversion des fichiers, `QImageReader.setAllocationLimit(0)`.
- Sources : Wikimedia Commons (« Plus de résultats »), Google Images dans le
  navigateur, fichier local, collage d'une image ou de son adresse.
- `QStandardPaths` s'importe depuis `PySide6.QtCore`, pas `QtWidgets`.
- `choose_commons_image()` renvoie `(chemin, crédit)`, `("", "")` si annulé.

### Fiches (`main.py`)
- Ajout, modification (bouton ou double-clic) et suppression.
- Seul le nom est obligatoire ; la fiche reste ouverte s'il manque.
- L'ancienne photo n'est supprimée qu'après « Enregistrer » ; annuler ne
  supprime que la photo nouvellement choisie.
- Supprimer un équipement supprime aussi sa photo.
- Les bâtiments ont des photos comme le matériel (pas de marque : la recherche
  d'images part du type).

### Listes et fiches (`ui_records.py`, `records.py`, `search.py`)
- Recherche sans accents ni casse, filtres par choix ; une ligne masquée ne
  reste jamais sélectionnée.
- Photo principale dans `image_path`, photos supplémentaires dans `photos`.
  Toute suppression passe par `records` pour effacer aussi les fichiers.
- Rotation des photos : seul l'angle est enregistré (`photo_rotations`), le
  fichier reste intact. Tout affichage passe par `ui_images.load_pixmap` (qui
  applique aussi l'orientation de l'appareil photo) ou par la rotation CSS.
- La culture d'une parcelle se choisit dans la liste `CROPS` (`schema.py`) ;
  une ancienne valeur hors liste est conservée.
- Souhaits (`wishlist`) : « Acheté » déplace la fiche et ses photos.
- « Où acheter ? » (`shops.py`, logiciel et téléphone) : liens de recherche
  ouverts dans le navigateur, sans lecture automatique des sites.

### Outils et paramètres
- Gammes d'outils : une seule liste, `TOOL_RANGES` (`schema.py`). Une gamme
  choisie détermine le dessin du diorama, devant la catégorie et le nom.
- Paramètres : bouton ⚙ discret à côté du numéro de version (`ui_settings.py`).
- `exporter_photos.py` : zip dans le dossier personnel, base en lecture seule,
  originaux intacts (seules les copies du zip sont réduites).

### Diorama (`ui_diorama.py`, `diorama_data.py`, `shapes.py`)
- Unités en centimètres ; table 190 × 120 cm par défaut, modifiable.
- L'ancien plan est converti une seule fois (`settings.diorama_unit`).
- Ajout des bâtiments, parcelles et matériels enregistrés ; le dessin dépend du
  type de bâtiment, de la culture ou de la catégorie. Les fiches liées gardent
  leur nom et leur type à jour.
- Matériel : le dessin suit le nom (charrue, semoir…) puis la catégorie, et la
  couleur suit la marque.
- `models.py` : dessin propre à chaque modèle de la collection, d'après ses
  photos, reconnu au nom exact de la fiche. Il passe avant la gamme d'outil.
- `shapes.py` sert au logiciel et au téléphone : un seul endroit pour les dessins.
- « Effacer le plan » demande confirmation.
- Parcelles verrouillées : on ne les déplace qu'après « Déplacer » (clic droit),
  pour un seul glissement. Elles restent sous les autres éléments.
- Zoom au pavé tactile (deux doigts ou pincement) ; tirer le fond déplace la vue.
- Le nom du matériel n'est jamais écrit sur le plan : infobulle seulement.
- Attelage (`hitch.py`) : une remorque derrière un tracteur ou un télescopique,
  enregistré par `uid` / `hitch` ; la remorque suit son véhicule.
- Tout est à la même échelle (cm) : parcelles et bâtiments d'après leur fiche
  (une taille modifiée sur le plan y est reportée).
- Attelage avant (godet, fourche, KM 25F) et arrière (remorques, outils) :
  un de chaque par véhicule. Décor (`Décor`) : chemin, cour et mare sont au sol.
- Plans multiples (`diorama_items.plan`), annulation (historique par plan) et
  export en image.
- Calendrier : dates de semis et de récolte, rappels à 30 jours sur l'accueil.
- Cours saisis à la main (`manual_quotes`), toujours affichés.
- Parcelles : largeur et longueur obligatoires, ou surface (réglage ⚙).
- 3D (`view3d.py`, sans bibliothèque) : volumes déduits des vues de dessus,
  partagés entre la fenêtre (`ui_view3d.py`) et le téléphone (`/diorama3d`).
  Un nouveau dessin dans `shapes.py`/`models.py` apparaît donc aussi en 3D.

### Cotations (`cotations.py`, `ui_cotations.py`)
- API publique sans clé de la Commission européenne (`cereal/prices`,
  `oilseeds/prices`, FR). Jamais appelée en vrai par Claude : la lecture des
  champs est tolérante, à confirmer à l'usage.
- Par défaut, seuls les cours des parcelles « Semée » ou « En croissance » sont
  demandés ; aucune requête sans culture en cours.
- Le service peut être très lent : délai de 120 s, 60 jours demandés.
- Derniers cours dans `cotations.json` (non versionné) ; téléchargement hors du
  fil de l'interface.

### Menu
- Boutons de navigation exclusifs (`QButtonGroup`), titres en français.
- Le fond de la barre latérale passe par `QWidget#sidebar` dans
  `ui_theme.STYLE` : un `setStyleSheet` sur le widget masquerait l'état coché.
- L'ordre des pages suit `NAVIGATION` (`main.py`), raccourcis Ctrl+1 à Ctrl+7.

### Règles d'interface (`design.py`, `ui_theme.py`, refonte UX/UI)
- Couleurs uniquement dans `design.COLORS` (logiciel et téléphone), contraste
  4,5:1 au moins ; pas de `setStyleSheet` sur un widget isolé.
- Boutons créés par `ui_theme.button` : une seule action `primary` par zone,
  `danger` pour supprimer.
- En-tête de page par `ui_theme.header` ; texte secondaire par `ui_theme.muted`.
- Les actions sur une sélection sont grisées tant que rien n'est choisi.
- Liste vide : un message qui dit quoi faire.
- Suppressions : `ui_theme.confirm`, bouton nommé d'après l'action, « Annuler »
  par défaut, nom de l'élément dans la question.
- Actions rares regroupées dans un menu (diorama : « Plan et table »).
- Téléphone : cibles de 44 px au moins, rubrique active marquée
  (`aria-current`), tous les onglets visibles sans défilement horizontal.
- L'interface tutoie.

### Interface téléphone (`web_server.py`)
- Démarre avec le logiciel, port 8765, même base et mêmes photos.
- L'adresse IP et le code s'affichent en bas de la barre latérale, sous le
  numéro de version.
- Bibliothèque standard uniquement, sans import de PySide6 (testable seule).
- Code à 6 chiffres obligatoire (`web_code.txt`, jamais versionné) ; toute
  valeur affichée passe par `esc()`.
- Les fiches sont définies une seule fois dans `schema.py`.
- Installable depuis Chrome (`pwa.py`) : manifeste, icônes et service worker
  servis sans code, sans aucune donnée. HTTP local : le téléphone doit déclarer
  l'origine dans `chrome://flags`. Ne pas changer le port.
- Diorama en consultation seule : le logiciel réécrit tout le plan à chaque
  sauvegarde.
- Icône de bureau : `shortcut.py`, écrit uniquement hors du dépôt.
- Icône de l'application (fenêtre, bureau, téléphone) : photo choisie par
  l'utilisateur, `icons/icon-{192,256,512}.png`, lue par `pwa.icon()`.
  Elle vaut pour toute installation : inscription au menu à chaque démarrage
  (`shortcut.register()`, Linux et barre des tâches Windows), `icons/app.ico`
  et `--add-data icons` dans `build.sh` / `build.bat`.

### Base de données (`database.py`)
- Depuis les sources : `minifarm.db` à côté du code. Version compilée : dossier
  utilisateur `MiniFarmManager`, pour survivre à la recompilation.
- Toute nouvelle colonne doit être ajoutée par migration dans `initialize()`
  afin de ne pas casser les bases existantes.

### Mise à jour (`update_manager.py`)
- `git pull --ff-only`, refusé s'il y a des modifications ou commits locaux.
- Redémarrage automatique, sauf si `requirements.txt` a changé.

## À vérifier à la main (jamais testé à l'écran par Claude à ce jour)
1. Ajouter puis modifier un équipement avec photo ; annuler une modification.
2. Déplacer un élément du diorama, relancer, vérifier sa position.
3. Mettre à jour et constater le redémarrage.
4. Ouvrir l'adresse sur un téléphone et ajouter une photo.

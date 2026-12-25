"""Recherche d’images de machines sur Wikimedia Commons."""
import html
import json
import re
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from PySide6.QtCore import Qt, QSize, QStandardPaths
from PySide6.QtGui import QPixmap, QIcon
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton, QListWidget, QListWidgetItem, QLabel, QMessageBox

API = "https://commons.wikimedia.org/w/api.php"

def _plain_text(value):
    """Retire les balises HTML renvoyées par Wikimedia (auteur, licence)."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(value))).split())


def search_commons_images(query, limit=12):
    params = {"action":"query","format":"json","generator":"search","gsrsearch":query + " filetype:bitmap","gsrnamespace":6,"gsrlimit":limit,"prop":"imageinfo","iiprop":"url|extmetadata","iiurlwidth":360}
    url = API + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers={"User-Agent":"MiniFarmManager/0.1 (personal miniature inventory)"})
    with urllib.request.urlopen(request, timeout=15) as response:
        payload = json.loads(response.read().decode("utf-8"))
    results = []
    for page in payload.get("query", {}).get("pages", {}).values():
        info = (page.get("imageinfo") or [{}])[0]
        metadata = info.get("extmetadata", {})
        results.append({"title":page.get("title","Image"), "thumb":info.get("thumburl") or info.get("url"), "url":info.get("descriptionurl",""), "license":_plain_text(metadata.get("LicenseShortName",{}).get("value","Licence non précisée")), "artist":_plain_text(metadata.get("Artist",{}).get("value","Auteur non précisé"))})
    return results

class ImageSearchDialog(QDialog):
    def __init__(self, query, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Rechercher une photo — Wikimedia Commons")
        self.resize(620, 480)
        self.selected_path = ""
        self.selected_credit = ""
        layout = QVBoxLayout(self)
        self.search = QLineEdit(query)
        self.search.setPlaceholderText("Ex. John Deere 6155R")
        bar = QHBoxLayout()
        bar.addWidget(self.search, 1)
        button = QPushButton("Rechercher")
        button.clicked.connect(self.run_search)
        bar.addWidget(button)
        layout.addLayout(bar)
        layout.addWidget(QLabel("Choisis une image parmi les résultats libres de Wikimedia Commons :"))
        self.results = QListWidget()
        self.results.setIconSize(QSize(120, 90))
        layout.addWidget(self.results, 1)
        self.status = QLabel("Les images sont proposées avec leur source et leur licence.")
        layout.addWidget(self.status)
        actions = QHBoxLayout()
        choose = QPushButton("Utiliser cette image")
        cancel = QPushButton("Annuler")
        choose.clicked.connect(self.accept_selection)
        cancel.clicked.connect(self.reject)
        actions.addStretch(); actions.addWidget(choose); actions.addWidget(cancel)
        layout.addLayout(actions)
        if query:
            self.run_search()

    def run_search(self):
        query = self.search.text().strip()
        if not query:
            return
        self.results.clear()
        self.status.setText("Recherche en cours…")
        from PySide6.QtWidgets import QApplication
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.matches = search_commons_images(query)
            for match in self.matches:
                item = QListWidgetItem(match["title"] + "\n" + match["license"] + " — " + match["artist"] )
                item.setData(Qt.UserRole, match)
                try:
                    request = urllib.request.Request(match["thumb"], headers={"User-Agent":"MiniFarmManager/0.1"})
                    with urllib.request.urlopen(request, timeout=10) as response:
                        pixmap = QPixmap()
                        pixmap.loadFromData(response.read())
                    if not pixmap.isNull(): item.setIcon(QIcon(pixmap))
                except Exception:
                    pass
                self.results.addItem(item)
            self.status.setText(str(len(self.matches)) + " résultat(s). Vérifie la licence avant tout partage ou publication.")
        except Exception as error:
            self.status.setText("Recherche impossible : " + str(error))
        finally:
            QApplication.restoreOverrideCursor()

    def accept_selection(self):
        item = self.results.currentItem()
        if item is None:
            QMessageBox.information(self, "Sélection", "Choisis une image dans la liste.")
            return
        match = item.data(Qt.UserRole)
        try:
            request = urllib.request.Request(match["thumb"], headers={"User-Agent":"MiniFarmManager/0.1"})
            with urllib.request.urlopen(request, timeout=15) as response:
                data = response.read()
            pixmap = QPixmap()
            if not pixmap.loadFromData(data): raise ValueError("Format d’image non reconnu")
            folder = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)) / "equipment_images"
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / (str(uuid.uuid4()) + ".png")
            if not pixmap.save(str(path), "PNG"):
                raise OSError("Impossible d’enregistrer l’image")
            self.selected_path = str(path)
            self.selected_credit = " — ".join([match["title"], match["artist"], match["license"], match["url"]])
            self.accept()
        except Exception as error:
            QMessageBox.warning(self, "Téléchargement impossible", str(error))

def choose_commons_image(query, parent=None):
    dialog = ImageSearchDialog(query, parent)
    if dialog.exec() == QDialog.Accepted:
        return dialog.selected_path, dialog.selected_credit
    return "", ""

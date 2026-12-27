"""Choix d’une photo : Wikimedia Commons, fichier local, presse-papiers ou adresse web."""
import html
import json
import re
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from PySide6.QtCore import Qt, QSize, QStandardPaths, QUrl
from PySide6.QtGui import QPixmap, QIcon, QImageReader, QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QDialog, QVBoxLayout, QHBoxLayout, QLineEdit, QPushButton,
    QListWidget, QListWidgetItem, QLabel, QMessageBox, QFileDialog
)

API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "MiniFarmManager/0.1 (personal miniature inventory)"}


def _plain_text(value):
    """Retire les balises HTML renvoyées par Wikimedia."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(value))).split())


def _download(url, timeout=60):
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def search_commons_images(query, offset=0, limit=20):
    """Renvoie (résultats, position de la page suivante ou None)."""
    params = {"action": "query", "format": "json", "generator": "search",
              "gsrsearch": query + " filetype:bitmap", "gsrnamespace": 6,
              "gsrlimit": limit, "gsroffset": offset, "prop": "imageinfo",
              "iiprop": "url|extmetadata", "iiurlwidth": 360}
    payload = json.loads(_download(API + "?" + urllib.parse.urlencode(params), 15).decode("utf-8"))
    results = []
    pages = payload.get("query", {}).get("pages", {}).values()
    for page in sorted(pages, key=lambda p: p.get("index", 0)):
        info = (page.get("imageinfo") or [{}])[0]
        artist = info.get("extmetadata", {}).get("Artist", {}).get("value", "")
        results.append({"title": page.get("title", "Image"),
                        "thumb": info.get("thumburl") or info.get("url"),
                        "full": info.get("url"),
                        "url": info.get("descriptionurl", ""),
                        "artist": _plain_text(artist)})
    return results, payload.get("continue", {}).get("gsroffset")


class ImageSearchDialog(QDialog):
    def __init__(self, query, parent=None):
        super().__init__(parent)
        # Pas de plafond de taille pour les grandes photos.
        QImageReader.setAllocationLimit(0)
        self.setWindowTitle("Choisir une photo")
        self.resize(680, 520)
        self.selected_path = ""
        self.selected_credit = ""
        self.query = ""
        self.next_offset = None
        layout = QVBoxLayout(self)

        self.search = QLineEdit(query)
        self.search.setPlaceholderText("Ex. John Deere 6155R")
        self.search.returnPressed.connect(self.run_search)
        bar = QHBoxLayout()
        bar.addWidget(self.search, 1)
        bar.addWidget(self._button("Rechercher", self.run_search))
        bar.addWidget(self._button("Google Images", self.open_google))
        layout.addLayout(bar)

        others = QHBoxLayout()
        others.addWidget(self._button("Depuis mon ordinateur…", self.pick_file))
        others.addWidget(self._button("Coller une image ou son adresse", self.paste))
        others.addStretch()
        layout.addLayout(others)

        self.results = QListWidget()
        self.results.setIconSize(QSize(120, 90))
        self.results.itemDoubleClicked.connect(lambda item: self.accept_selection())
        layout.addWidget(self.results, 1)
        self.status = QLabel("Depuis Google Images : « Copier l’image », puis « Coller ».")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        actions = QHBoxLayout()
        self.more = self._button("Plus de résultats", self.load_more)
        self.more.setEnabled(False)
        actions.addWidget(self.more)
        actions.addStretch()
        actions.addWidget(self._button("Annuler", self.reject))
        use = self._button("Utiliser cette image", self.accept_selection)
        use.setProperty("kind", "primary")
        actions.addWidget(use)
        layout.addLayout(actions)
        if query:
            self.run_search()

    def _button(self, text, slot):
        button = QPushButton(text)
        button.setAutoDefault(False)
        button.clicked.connect(lambda checked=False: slot())
        return button

    def run_search(self):
        query = self.search.text().strip()
        if not query:
            return
        self.query = query
        self.next_offset = 0
        self.results.clear()
        self.load_more()

    def load_more(self):
        self.status.setText("Recherche en cours…")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            matches, self.next_offset = search_commons_images(self.query, self.next_offset)
            for match in matches:
                item = QListWidgetItem(match["title"] + "\n" + match["artist"])
                item.setData(Qt.UserRole, match)
                try:
                    pixmap = QPixmap()
                    if pixmap.loadFromData(_download(match["thumb"], 10)):
                        item.setIcon(QIcon(pixmap))
                except Exception:
                    pass
                self.results.addItem(item)
            self.status.setText(str(self.results.count()) + " résultat(s).")
        except Exception as error:
            self.status.setText("Recherche impossible : " + str(error))
        finally:
            self.more.setEnabled(self.next_offset is not None)
            QApplication.restoreOverrideCursor()

    def open_google(self):
        params = urllib.parse.urlencode({"q": self.search.text().strip(), "tbm": "isch"})
        QDesktopServices.openUrl(QUrl("https://www.google.com/search?" + params))

    def _new_path(self, suffix):
        folder = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)) / "equipment_images"
        folder.mkdir(parents=True, exist_ok=True)
        return folder / (str(uuid.uuid4()) + suffix)

    def _keep(self, data, suffix, credit):
        """Enregistre l’image telle quelle, sans la réduire ni la convertir."""
        if not QPixmap().loadFromData(data):
            raise ValueError("Format d’image non reconnu")
        path = self._new_path(suffix.lower() or ".img")
        path.write_bytes(data)
        self.selected_path = str(path)
        self.selected_credit = credit
        self.accept()

    def _keep_url(self, url, credit):
        self._keep(_download(url), Path(urllib.parse.urlparse(url).path).suffix, credit)

    def pick_file(self):
        name, _ = QFileDialog.getOpenFileName(
            self, "Choisir une photo", "",
            "Images (*.png *.jpg *.jpeg *.bmp *.gif *.webp *.tif *.tiff);;Tous les fichiers (*)")
        if not name:
            return
        try:
            path = Path(name)
            self._keep(path.read_bytes(), path.suffix, path.name)
        except Exception as error:
            QMessageBox.warning(self, "Image illisible", str(error))

    def paste(self):
        clipboard = QApplication.clipboard()
        try:
            image = clipboard.image()
            if not image.isNull():
                path = self._new_path(".png")
                if not image.save(str(path), "PNG"):
                    raise OSError("Impossible d’enregistrer l’image")
                self.selected_path, self.selected_credit = str(path), "Image collée"
                self.accept()
                return
            text = clipboard.text().strip()
            if not text.lower().startswith(("http://", "https://")):
                raise ValueError("Copie d’abord une image ou l’adresse d’une image.")
            self._keep_url(text, text)
        except Exception as error:
            QMessageBox.warning(self, "Collage impossible", str(error))

    def accept_selection(self):
        item = self.results.currentItem()
        if item is None:
            QMessageBox.information(self, "Sélection", "Choisis une image dans la liste.")
            return
        match = item.data(Qt.UserRole)
        credit = " — ".join(part for part in (match["title"], match["artist"], match["url"]) if part)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            try:
                self._keep_url(match["full"], credit)
            except Exception:
                # Original illisible (certains TIFF) : on prend l’aperçu.
                self._keep_url(match["thumb"], credit)
        except Exception as error:
            QMessageBox.warning(self, "Téléchargement impossible", str(error))
        finally:
            QApplication.restoreOverrideCursor()


def choose_commons_image(query, parent=None):
    dialog = ImageSearchDialog(query, parent)
    if dialog.exec() == QDialog.Accepted:
        return dialog.selected_path, dialog.selected_credit
    return "", ""

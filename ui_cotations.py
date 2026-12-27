"""Page des cours des cultures."""
import threading

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QBrush, QDesktopServices
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QInputDialog, QMessageBox
)

import cotations


class CotationsPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        title = QLabel("Cotations des cultures")
        title.setObjectName("title")
        header.addWidget(title)
        header.addStretch()
        self.update_button = QPushButton("↻  Actualiser")
        self.update_button.clicked.connect(lambda checked=False: self.download())
        header.addWidget(self.update_button)
        live = QPushButton("Cours Euronext (Terre-net)")
        live.clicked.connect(lambda checked=False: QDesktopServices.openUrl(QUrl(cotations.LIVE_URL)))
        header.addWidget(live)
        layout.addLayout(header)
        manual = QHBoxLayout()
        for text, slot in (("Saisir un cours…", self.add_quote), ("Supprimer la saisie", self.delete_quote)):
            button = QPushButton(text)
            button.clicked.connect(lambda checked=False, s=slot: s())
            manual.addWidget(button)
        manual.addStretch()
        layout.addLayout(manual)
        self.rows = []
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.PlainText)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)  # message copiable
        layout.addWidget(self.status)
        columns = ["Culture", "Marché", "Stade", "Prix", "Variation", "Semaine du"]
        self.grid = QTableWidget(0, len(columns))
        self.grid.setHorizontalHeaderLabels(columns)
        self.grid.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.grid.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.grid)
        note = QLabel("Prix de gros hebdomadaires en France, hors TVA. Ce ne sont pas des cours en direct.\n"
                      + cotations.SOURCE)
        note.setObjectName("muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        # Le téléchargement se fait à part pour ne pas figer la fenêtre.
        self.worker = None
        self.error = ""
        self.tried = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check_download)
        self.show_data()

    def refresh(self):
        """Appelé à l'ouverture de la page."""
        self.show_data()
        # Un seul essai automatique, sauf si les cultures demandées changent.
        if self.tried != cotations.needed_services() and cotations.is_stale(cotations.cached()):
            self.download()

    def download(self):
        if self.worker is not None or not cotations.needed_services():
            return
        self.tried = cotations.needed_services()
        self.error = ""
        self.update_button.setEnabled(False)
        self.status.setText("Téléchargement des cours… Le service est lent : cela peut prendre quelques minutes.")
        self.worker = threading.Thread(target=self._download, daemon=True)
        self.worker.start()
        self.timer.start(300)

    def _download(self):
        try:
            cotations.update()
        except Exception as error:  # affiché par la fenêtre principale
            self.error = str(error)

    def check_download(self):
        if self.worker is None or self.worker.is_alive():
            return
        self.timer.stop()
        self.worker = None
        self.update_button.setEnabled(True)
        self.show_data()

    def add_quote(self):
        culture, ok = QInputDialog.getItem(self, "Saisir un cours", "Culture", cotations.choices(), 0, False)
        if not ok:
            return
        price, ok = QInputDialog.getDouble(self, "Saisir un cours", f"{culture} — prix en €/t", 200, 1, 5000, 2)
        if ok:
            cotations.add_manual(culture, price)
            self.show_data()

    def delete_quote(self):
        index = self.grid.currentRow()
        if not 0 <= index < len(self.rows) or "manual_id" not in self.rows[index]:
            QMessageBox.information(self, "Sélection", "Sélectionne d'abord une ligne « Saisie manuelle ».")
            return
        cotations.delete_manual(self.rows[index]["manual_id"])
        self.show_data()

    def show_data(self):
        if self.worker is not None:
            return
        data = cotations.cached()
        message = cotations.describe(data)
        if self.error:
            message = f"Téléchargement impossible : {self.error}\n{message}"
        self.status.setText("\n".join(part for part in (cotations.notice(), message) if part))
        self.update_button.setEnabled(bool(cotations.needed_services()))
        rows = self.rows = cotations.visible_rows(data)
        self.grid.setRowCount(len(rows))
        for r, row in enumerate(rows):
            values = [row["culture"], row["market"], row["stage"],
                      f"{cotations.price_text(row['price'])} {row['unit']}",
                      cotations.change_text(row["change"]), row["date"]]
            for c, value in enumerate(values):
                self.grid.setItem(r, c, QTableWidgetItem(value))
            if row["change"]:
                color = "#2f7d32" if row["change"] > 0 else "#b3352b"
                self.grid.item(r, 4).setForeground(QBrush(QColor(color)))

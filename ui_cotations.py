"""Page des cours des cultures."""
import threading

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QBrush, QDesktopServices
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem, QHeaderView,
    QInputDialog, QMessageBox
)

import cotations
import ui_theme


class CotationsPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)
        live = ui_theme.button("Cours Euronext (Terre-net)",
                               lambda: QDesktopServices.openUrl(QUrl(cotations.LIVE_URL)),
                               tip="S'ouvre dans le navigateur")
        self.update_button = ui_theme.button("↻  Actualiser", self.download, "primary")
        bar, _ = ui_theme.header("Cotations", "Cours des cultures en France", [live, self.update_button])
        layout.addLayout(bar)
        manual = QHBoxLayout()
        manual.addWidget(ui_theme.button("＋ Saisir un cours…", self.add_quote))
        self.delete_button = ui_theme.button("Supprimer la saisie", self.delete_quote, "danger",
                                             "Sélectionne une ligne « Saisie manuelle »")
        manual.addWidget(self.delete_button)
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
        self.grid.verticalHeader().setVisible(False)
        self.grid.setAlternatingRowColors(True)
        self.grid.setShowGrid(False)
        self.grid.setSelectionBehavior(QTableWidget.SelectRows)
        self.grid.setSelectionMode(QTableWidget.SingleSelection)
        self.grid.itemSelectionChanged.connect(self.update_actions)
        layout.addWidget(self.grid, 1)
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

    def update_actions(self):
        index = self.grid.currentRow()
        self.delete_button.setEnabled(0 <= index < len(self.rows) and "manual_id" in self.rows[index]
                                      and bool(self.grid.selectedItems()))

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
        self.update_actions()

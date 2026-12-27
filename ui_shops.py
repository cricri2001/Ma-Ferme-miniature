"""Fenêtre « Où acheter ? » d'un souhait : ouvre les recherches dans le navigateur."""
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout

import shops
import ui_theme


class ShopsDialog(QDialog):
    def __init__(self, record, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Où acheter — {record['name']}")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.addWidget(ui_theme.muted("Recherche envoyée aux sites (tu peux la préciser) :"))
        self.query = QLineEdit(shops.query_for(record))
        layout.addWidget(self.query)
        previous = None
        for index, (group, label, _) in enumerate(shops.SHOPS):
            if group != previous:
                layout.addWidget(QLabel(f"<b>{group}</b>"))
                previous = group
            layout.addWidget(ui_theme.button(label, lambda i=index: self.open(i), tip="S'ouvre dans le navigateur"))
        bar = QHBoxLayout()
        bar.addStretch()
        bar.addWidget(ui_theme.button("Fermer", self.accept))
        layout.addLayout(bar)

    def open(self, index):
        query = self.query.text().strip()
        if query:
            QDesktopServices.openUrl(QUrl(shops.SHOPS[index][2](query)))

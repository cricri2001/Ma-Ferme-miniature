"""Paramètres du logiciel."""
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QMessageBox, QPushButton
)

import cotations
import diorama_data
import exporter_photos
import records


class SettingsDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window_ = window
        self.setWindowTitle("Paramètres")
        layout = QFormLayout(self)
        self.current_only = QCheckBox("Seulement les cultures en cours")
        self.current_only.setChecked(cotations.current_only())
        layout.addRow("Cotations", self.current_only)
        self.by_size = QCheckBox("Saisir la largeur et la longueur (sinon la surface)")
        self.by_size.setChecked(records.fields_by_size())
        layout.addRow("Parcelles", self.by_size)
        self.sizes = []
        for label, value in zip(("Largeur de la table (cm)", "Profondeur de la table (cm)"),
                                diorama_data.table_size()):
            box = QDoubleSpinBox()
            box.setRange(20, 2000)
            box.setValue(value)
            layout.addRow(label, box)
            self.sizes.append(box)
        shortcut = QPushButton("Créer l'icône sur le bureau")
        shortcut.clicked.connect(lambda checked=False: window.add_shortcut())
        layout.addRow("Lancement", shortcut)
        export = QPushButton("Exporter les photos (zip)")
        export.clicked.connect(lambda checked=False: self.export_photos())
        layout.addRow("Visuels", export)
        if window.web is not None:
            renew = QPushButton("Changer le code d'accès")
            renew.clicked.connect(lambda checked=False: self.renew_code())
            layout.addRow("Téléphone", renew)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def export_photos(self):
        try:
            QMessageBox.information(self, "Photos exportées", exporter_photos.export())
        except Exception as error:
            QMessageBox.warning(self, "Export impossible", str(error))

    def renew_code(self):
        """Appliqué tout de suite, même si la fenêtre est ensuite annulée."""
        question = "Créer un nouveau code ? Les téléphones devront le saisir à nouveau."
        if QMessageBox.question(self, "Code d'accès", question) != QMessageBox.Yes:
            return
        self.window_.web.renew_code()
        self.window_.show_phone()
        QMessageBox.information(self, "Code d'accès", f"Nouveau code : {self.window_.web.code}")

    def accept(self):
        records.set_setting("quotes_current_only", "1" if self.current_only.isChecked() else "0")
        records.set_setting("fields_by_size", "1" if self.by_size.isChecked() else "0")
        diorama_data.set_table_size(*(box.value() for box in self.sizes))
        super().accept()

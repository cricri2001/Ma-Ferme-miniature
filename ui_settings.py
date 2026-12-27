"""Paramètres du logiciel."""
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDoubleSpinBox, QFormLayout, QGroupBox, QHBoxLayout, QMessageBox, QVBoxLayout
)

import cotations
import diorama_data
import exporter_photos
import records
import ui_theme


class SettingsDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window_ = window
        self.setWindowTitle("Paramètres")
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)

        def group(title):
            box = QGroupBox(title)
            layout.addWidget(box)
            return QFormLayout(box)

        entry = group("Saisie et cotations")
        self.current_only = QCheckBox("Seulement les cultures en cours")
        self.current_only.setChecked(cotations.current_only())
        entry.addRow("Cotations", self.current_only)
        self.by_size = QCheckBox("Saisir la largeur et la longueur (sinon la surface)")
        self.by_size.setChecked(records.fields_by_size())
        entry.addRow("Parcelles", self.by_size)
        table = group("Table du diorama")
        self.sizes = []
        for label, value in zip(("Largeur (cm)", "Profondeur (cm)"), diorama_data.table_size()):
            box = QDoubleSpinBox()
            box.setRange(20, 2000)
            box.setValue(value)
            table.addRow(label, box)
            self.sizes.append(box)
        tools = group("Outils")
        tools.addRow("Lancement", ui_theme.button("Créer l'icône sur le bureau", window.add_shortcut))
        tools.addRow("Visuels", ui_theme.button("Exporter les photos (zip)", self.export_photos))
        if window.web is not None:
            tools.addRow("Téléphone", ui_theme.button("Changer le code d'accès", self.renew_code))
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(ui_theme.button("Annuler", self.reject))
        save = ui_theme.button("Enregistrer", self.accept, "primary")
        save.setAutoDefault(True)
        save.setDefault(True)
        buttons.addWidget(save)
        layout.addLayout(buttons)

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

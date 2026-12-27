"""Listes, formulaires et fiches détaillées."""
from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QDialog, QFormLayout, QLineEdit, QComboBox, QDoubleSpinBox, QTextEdit, QMessageBox,
    QHeaderView, QListWidget, QListWidgetItem
)

import records
import search
from image_search import choose_commons_image
from schema import IMAGE_TABLES, format_value
from ui_images import load_pixmap


class RecordDialog(QDialog):
    def __init__(self, title, fields, parent=None, table=""):
        super().__init__(parent)
        self.table = table
        hidden = records.hidden_keys(table)
        fields = [field for field in fields if field[0] not in hidden]
        self.setWindowTitle(title)
        self.setMinimumWidth(360)
        self.form = QFormLayout(self)
        self.inputs = {}
        self.image_path = ""
        self.image_credit = ""
        self.original_image = ""
        self.angle = 0
        for key, label, kind, options in fields:
            if kind == "image":
                self.photo = QLabel("Aucune photo")
                choose = QPushButton("Choisir une photo…")
                choose.setAutoDefault(False)
                choose.clicked.connect(self.choose_image)
                self.form.addRow(label, self.photo)
                self.form.addRow("", choose)
                turns = QHBoxLayout()
                for text, angle in (("⟲ Pivoter à gauche", -90), ("⟳ Pivoter à droite", 90)):
                    turn = QPushButton(text)
                    turn.setAutoDefault(False)
                    turn.clicked.connect(lambda checked=False, a=angle: self.rotate(a))
                    turns.addWidget(turn)
                self.form.addRow("", turns)
                continue
            if kind == "choice":
                widget = QComboBox()
                widget.addItems(options)
            elif kind == "number":
                widget = QDoubleSpinBox()
                widget.setRange(0, 1000000)
                widget.setDecimals(2)
            elif kind == "notes":
                widget = QTextEdit()
                widget.setMaximumHeight(80)
            else:
                widget = QLineEdit()
            self.inputs[key] = widget
            self.form.addRow(label, widget)
        buttons = QHBoxLayout()
        save = QPushButton("Enregistrer")
        cancel = QPushButton("Annuler")
        save.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(save)
        buttons.addWidget(cancel)
        self.form.addRow(buttons)

    def load(self, record):
        """Remplit le formulaire avec une fiche existante."""
        for key, widget in self.inputs.items():
            value = record[key]
            if isinstance(widget, QComboBox):
                text = str(value or "")
                if text and widget.findText(text) < 0:
                    widget.addItem(text)
                widget.setCurrentText(text)
            elif isinstance(widget, QDoubleSpinBox):
                widget.setValue(value or 0)
            elif isinstance(widget, QTextEdit):
                widget.setPlainText(value or "")
            else:
                widget.setText(str(value or ""))
        if hasattr(self, "photo"):
            self.image_path = self.original_image = record["image_path"] or ""
            self.image_credit = record["image_credit"] or ""
            self.angle = records.rotation(self.image_path)
            self.show_photo()

    def show_photo(self):
        if self.image_path and Path(self.image_path).exists():
            pixmap = load_pixmap(self.image_path, self.angle)
            self.photo.setPixmap(pixmap.scaled(160, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            self.photo.setToolTip(self.image_credit)

    def choose_image(self):
        first = (self.inputs["brand"].text() if "brand" in self.inputs
                 else self.inputs["category"].currentText())
        query = f"{first.strip()} {self.inputs['name'].text().strip()}".strip()
        path, credit = choose_commons_image(query, self)
        if not path:
            return
        self.discard_image()
        self.image_path, self.image_credit = path, credit
        self.angle = 0
        self.show_photo()

    def rotate(self, angle):
        """La rotation n'est enregistrée qu'avec la fiche."""
        if self.image_path:
            self.angle = (self.angle + angle) % 360
            self.show_photo()

    def discard_image(self):
        # La photo déjà enregistrée n'est jamais supprimée avant validation.
        if self.image_path and self.image_path != self.original_image:
            Path(self.image_path).unlink(missing_ok=True)
            self.image_path = self.image_credit = ""

    def accept(self):
        if "name" in self.inputs and not self.inputs["name"].text().strip():
            QMessageBox.warning(self, "Champ obligatoire", "Merci de renseigner le nom.")
            return
        sizes = {key: self.inputs[key].value() for key in ("width", "length") if key in self.inputs}
        dates = {key: self.inputs[key].text() for key, _ in records.DATE_FIELDS if key in self.inputs}
        message = records.missing_size(self.table, sizes) or records.invalid_dates(self.table, dates)
        if message:
            QMessageBox.warning(self, "Champ à corriger", message)
            return
        if self.image_path:
            records.set_rotation(self.image_path, self.angle)
        super().accept()

    def reject(self):
        self.discard_image()
        super().reject()

    def values(self):
        result = {}
        for key, widget in self.inputs.items():
            if isinstance(widget, QComboBox):
                result[key] = widget.currentText()
            elif isinstance(widget, QDoubleSpinBox):
                result[key] = widget.value()
            elif isinstance(widget, QTextEdit):
                result[key] = widget.toPlainText().strip()
            else:
                result[key] = widget.text().strip()
        if hasattr(self, "photo"):
            result["image_path"] = self.image_path
            result["image_credit"] = self.image_credit
        return result


class DetailDialog(QDialog):
    """Fiche complète avec la photo en grand et les photos supplémentaires."""
    def __init__(self, page, record_id):
        super().__init__(page)
        self.page = page
        self.record_id = record_id
        self.resize(560, 720)
        layout = QVBoxLayout(self)
        self.large = QLabel()
        self.large.setAlignment(Qt.AlignCenter)
        self.large.setMinimumHeight(320)
        layout.addWidget(self.large)
        self.thumbs = QListWidget()
        self.thumbs.setViewMode(QListWidget.IconMode)
        self.thumbs.setIconSize(QSize(100, 75))
        self.thumbs.setFixedHeight(100)
        self.thumbs.currentItemChanged.connect(lambda current, previous: self.show_large())
        layout.addWidget(self.thumbs)
        photo_bar = QHBoxLayout()
        for text, slot in (("Ajouter une photo…", self.add_photo), ("Choisir comme principale", self.set_main),
                           ("Supprimer la photo", self.remove_photo)):
            photo_bar.addWidget(self.button(text, slot))
        layout.addLayout(photo_bar)
        turns = QHBoxLayout()
        turns.addWidget(self.button("⟲ Pivoter à gauche", lambda: self.rotate(-90)))
        turns.addWidget(self.button("⟳ Pivoter à droite", lambda: self.rotate(90)))
        layout.addLayout(turns)
        self.details = QLabel()
        self.details.setTextFormat(Qt.PlainText)
        self.details.setWordWrap(True)
        self.details.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.details)
        layout.addStretch()
        bar = QHBoxLayout()
        bar.addWidget(self.button("Modifier la fiche…", self.edit))
        bar.addWidget(self.button("Fermer", self.accept))
        layout.addLayout(bar)
        self.refresh()

    def button(self, text, slot):
        button = QPushButton(text)
        button.setAutoDefault(False)
        button.clicked.connect(lambda checked=False: slot())
        return button

    def refresh(self):
        record = records.get(self.page.table_name, self.record_id)
        if record is None:
            self.reject()
            return
        self.setWindowTitle(record["name"])
        lines = [f"{label} : {format_value(key, record[key])}"
                 for key, label, kind, _ in self.page.fields
                 if kind != "image" and format_value(key, record[key])]
        self.details.setText("\n".join(lines))
        self.thumbs.clear()
        for photo in records.all_photos(self.page.table_name, self.record_id):
            item = QListWidgetItem(QIcon(load_pixmap(photo["path"])), "Principale" if photo["id"] == 0 else "")
            item.setData(Qt.UserRole, photo)
            self.thumbs.addItem(item)
        if self.thumbs.count():
            self.thumbs.setCurrentRow(0)
        self.show_large()

    def current_photo(self):
        item = self.thumbs.currentItem()
        return item.data(Qt.UserRole) if item else None

    def show_large(self):
        photo = self.current_photo()
        pixmap = load_pixmap(photo["path"]) if photo else QPixmap()
        if pixmap.isNull():
            self.large.setText("Aucune photo")
            self.large.setToolTip("")
            return
        self.large.setPixmap(pixmap.scaled(520, 320, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.large.setToolTip(photo["credit"] or "")

    def add_photo(self):
        record = records.get(self.page.table_name, self.record_id)
        if record is None:
            return
        path, credit = choose_commons_image(f"{record.get('brand', record.get('category')) or ''} {record['name']}".strip(), self)
        if path:
            records.add_photo(self.page.table_name, self.record_id, path, credit)
            self.refresh()

    def rotate(self, angle):
        photo = self.current_photo()
        if photo is None:
            return
        row = self.thumbs.currentRow()
        records.rotate_photo(self.page.table_name, self.record_id, photo["id"], angle)
        self.refresh()
        self.thumbs.setCurrentRow(row)

    def set_main(self):
        photo = self.current_photo()
        if photo and photo["id"]:
            records.set_main_photo(self.page.table_name, self.record_id, photo["id"])
            self.refresh()

    def remove_photo(self):
        photo = self.current_photo()
        if photo and QMessageBox.question(self, "Confirmation", "Supprimer cette photo ?") == QMessageBox.Yes:
            records.remove_photo(self.page.table_name, self.record_id, photo["id"])
            self.refresh()

    def edit(self):
        self.page.edit_by_id(self.record_id)
        self.refresh()


class TablePage(QWidget):
    def __init__(self, table, spec, parent=None):
        super().__init__(parent)
        self.table_name = table
        self.spec = spec
        self.title = spec["title"]
        self.columns = spec["columns"]
        self.fields = spec["fields"]
        self.rows = []
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        heading = QLabel(self.title)
        heading.setObjectName("title")
        header.addWidget(heading)
        header.addStretch()
        actions = [("＋ Ajouter", self.add_record), ("Modifier", self.edit_record),
                   ("Supprimer", self.delete_record)]
        if table in IMAGE_TABLES:
            actions.insert(1, ("Fiche", self.show_record))
        if table == "wishlist":
            actions.insert(1, ("Acheté", self.buy_record))
        for text, slot in actions:
            button = QPushButton(text)
            button.clicked.connect(lambda checked=False, s=slot: s())
            header.addWidget(button)
        layout.addLayout(header)

        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Rechercher (nom, marque, référence…)")
        self.search.textChanged.connect(lambda text: self.apply_filter())
        filters.addWidget(self.search, 1)
        self.combos = {}
        for key, label, options in search.filter_fields(spec):
            combo = QComboBox()
            combo.addItem(label + " : tous", "")
            for option in options:
                combo.addItem(option, option)
            combo.currentIndexChanged.connect(lambda index: self.apply_filter())
            self.combos[key] = combo
            filters.addWidget(combo)
        layout.addLayout(filters)

        self.grid = QTableWidget(0, len(self.columns) + 1)
        self.grid.setHorizontalHeaderLabels(["ID"] + [c[1] for c in self.columns])
        self.grid.setColumnHidden(0, True)
        self.grid.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.grid.setSelectionBehavior(QTableWidget.SelectRows)
        self.grid.setSelectionMode(QTableWidget.SingleSelection)
        self.grid.setEditTriggers(QTableWidget.NoEditTriggers)
        if table in IMAGE_TABLES:
            self.grid.setIconSize(QSize(96, 72))
        self.grid.cellDoubleClicked.connect(lambda row, column: self.edit_record())
        layout.addWidget(self.grid)
        self.refresh()

    def refresh(self):
        self.rows = records.rows(self.table_name)
        hidden = records.hidden_keys(self.table_name)
        for c, (key, _) in enumerate(self.columns, 1):
            self.grid.setColumnHidden(c, key in hidden)
        self.grid.setRowCount(len(self.rows))
        for r, row in enumerate(self.rows):
            self.grid.setItem(r, 0, QTableWidgetItem(str(row["id"])))
            for c, (key, label) in enumerate(self.columns, 1):
                self.grid.setItem(r, c, QTableWidgetItem(format_value(key, row[key])))
            if row.get("image_path"):
                item = self.grid.item(r, 1)
                item.setIcon(QIcon(load_pixmap(row["image_path"])))
                item.setToolTip(row["image_credit"] or "")
                self.grid.setRowHeight(r, 80)
            else:
                self.grid.setRowHeight(r, self.grid.verticalHeader().defaultSectionSize())
        self.apply_filter()

    def apply_filter(self):
        chosen = {key: combo.currentData() for key, combo in self.combos.items()}
        for r, row in enumerate(self.rows):
            hidden = not search.matches(row, self.spec, self.search.text(), chosen)
            self.grid.setRowHidden(r, hidden)
            # Une ligne masquée ne doit pas rester sélectionnée.
            if hidden and r == self.grid.currentRow():
                self.grid.clearSelection()
                self.grid.setCurrentCell(-1, -1)

    def selected_id(self):
        row = self.grid.currentRow()
        if row < 0 or self.grid.isRowHidden(row):
            QMessageBox.information(self, "Sélection", "Sélectionne d'abord une ligne.")
            return None
        return int(self.grid.item(row, 0).text())

    def add_record(self):
        dialog = RecordDialog("Ajouter — " + self.title, self.fields, self, self.table_name)
        if dialog.exec() == QDialog.Accepted:
            data = dialog.values()
            keys = list(data)
            records.query(
                f"INSERT INTO {self.table_name} ({', '.join(keys)}) VALUES ({', '.join('?' for _ in keys)})",
                [data[k] for k in keys])
            self.refresh()

    def edit_record(self):
        record_id = self.selected_id()
        if record_id is not None:
            self.edit_by_id(record_id)

    def edit_by_id(self, record_id):
        record = records.get(self.table_name, record_id)
        if record is None:
            return
        dialog = RecordDialog("Modifier — " + self.title, self.fields, self, self.table_name)
        dialog.load(record)
        if dialog.exec() != QDialog.Accepted:
            return
        data = dialog.values()
        records.query(
            f"UPDATE {self.table_name} SET {', '.join(k + ' = ?' for k in data)} WHERE id = ?",
            [*data.values(), record_id])
        if dialog.original_image and dialog.original_image != dialog.image_path:
            Path(dialog.original_image).unlink(missing_ok=True)
        self.refresh()

    def show_record(self):
        record_id = self.selected_id()
        if record_id is not None:
            DetailDialog(self, record_id).exec()
            self.refresh()

    def buy_record(self):
        record_id = self.selected_id()
        if record_id is None:
            return
        if QMessageBox.question(self, "Acheté", "Ajouter ce modèle au matériel ?") == QMessageBox.Yes:
            records.buy_wish(record_id)
            self.refresh()

    def delete_record(self):
        record_id = self.selected_id()
        if record_id is None:
            return
        if QMessageBox.question(self, "Confirmation", "Supprimer cet élément ?") == QMessageBox.Yes:
            records.delete(self.table_name, record_id)
            self.refresh()

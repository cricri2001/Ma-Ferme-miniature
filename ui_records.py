"""Listes, formulaires et fiches détaillées."""
from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget, QTableWidgetItem,
    QDialog, QFormLayout, QLineEdit, QComboBox, QDoubleSpinBox, QTextEdit, QMessageBox,
    QHeaderView, QListWidget, QListWidgetItem, QScrollArea
)

import records
import search
import ui_theme
from image_search import choose_commons_image
from schema import IMAGE_TABLES, format_value
from ui_images import load_pixmap
from ui_shops import ShopsDialog


class RecordDialog(QDialog):
    def __init__(self, title, fields, parent=None, table=""):
        super().__init__(parent)
        self.table = table
        hidden = records.hidden_keys(table)
        fields = [field for field in fields if field[0] not in hidden]
        self.setWindowTitle(title)
        self.setMinimumWidth(460)
        self.resize(520, 640)
        outer = QVBoxLayout(self)
        outer.addWidget(ui_theme.muted("* champ obligatoire"))
        body = QWidget()
        self.form = QFormLayout(body)
        self.form.setVerticalSpacing(10)
        scroll = QScrollArea()  # les longues fiches restent utilisables sur un petit écran
        scroll.setWidgetResizable(True)
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        self.inputs = {}
        self.image_path = ""
        self.image_credit = ""
        self.original_image = ""
        self.angle = 0
        for key, label, kind, options in fields:
            if kind == "image":
                self.photo = QLabel("Aucune photo")
                choose = ui_theme.button("Choisir une photo…", self.choose_image)
                self.form.addRow(label, self.photo)
                self.form.addRow("", choose)
                turns = QHBoxLayout()
                for text, angle in (("⟲ Pivoter à gauche", -90), ("⟳ Pivoter à droite", 90)):
                    turn = ui_theme.button(text, lambda a=angle: self.rotate(a))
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
                if key.endswith("_date"):
                    widget.setPlaceholderText("JJ/MM/AAAA")
            self.inputs[key] = widget
            self.form.addRow(label + (" *" if key == "name" else ""), widget)
        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel = ui_theme.button("Annuler", self.reject)
        save = ui_theme.button("Enregistrer", self.accept, "primary")
        save.setAutoDefault(True)
        save.setDefault(True)  # touche Entrée
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        outer.addLayout(buttons)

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
            self.inputs["name"].setFocus()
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
        photo_bar.addWidget(self.button("＋ Ajouter une photo…", self.add_photo))
        photo_bar.addWidget(self.button("Photo principale", self.set_main, tip="Choisir comme principale"))
        photo_bar.addWidget(self.button("⟲", lambda: self.rotate(-90), tip="Pivoter à gauche"))
        photo_bar.addWidget(self.button("⟳", lambda: self.rotate(90), tip="Pivoter à droite"))
        photo_bar.addStretch()
        photo_bar.addWidget(self.button("Supprimer la photo", self.remove_photo, "danger"))
        layout.addLayout(photo_bar)
        self.details = QLabel()
        self.details.setTextFormat(Qt.PlainText)
        self.details.setWordWrap(True)
        self.details.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.details)
        layout.addStretch()
        bar = QHBoxLayout()
        bar.addStretch()
        if page.table_name == "wishlist":
            bar.addWidget(self.button("🔎 Où acheter ?", lambda: page.find_shops(self.record_id)))
        bar.addWidget(self.button("Fermer", self.accept))
        bar.addWidget(self.button("Modifier la fiche…", self.edit, "primary"))
        layout.addLayout(bar)
        self.refresh()

    def button(self, text, slot, kind="", tip=""):
        return ui_theme.button(text, slot, kind, tip)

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
        if photo and ui_theme.confirm(self, "Supprimer la photo", "Supprimer définitivement cette photo ?",
                                      "Supprimer"):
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
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)
        add_text = {"equipment": "＋ Ajouter un matériel", "wishlist": "＋ Ajouter un souhait",
                    "fields": "＋ Ajouter une parcelle", "buildings": "＋ Ajouter un bâtiment"}[table]
        add = ui_theme.button(add_text, self.add_record, "primary", "Ctrl+N")
        bar, self.count = ui_theme.header(self.title, "", [add])
        layout.addLayout(bar)

        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔍  Rechercher (nom, marque, référence…)")
        self.search.setClearButtonEnabled(True)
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
        self.grid.verticalHeader().setVisible(False)
        self.grid.setAlternatingRowColors(True)
        self.grid.setShowGrid(False)
        self.grid.setSelectionBehavior(QTableWidget.SelectRows)
        self.grid.setSelectionMode(QTableWidget.SingleSelection)
        self.grid.setEditTriggers(QTableWidget.NoEditTriggers)
        if table in IMAGE_TABLES:
            self.grid.setIconSize(QSize(96, 72))
        self.grid.cellDoubleClicked.connect(lambda row, column: self.edit_record())
        layout.addWidget(self.grid, 1)
        self.empty = QLabel()
        self.empty.setObjectName("empty")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setWordWrap(True)
        layout.addWidget(self.empty, 1)

        # Actions sur la ligne choisie : grisées tant que rien n'est sélectionné.
        actions = QHBoxLayout()
        chosen = []
        if table in IMAGE_TABLES:
            chosen.append(ui_theme.button("Ouvrir la fiche", self.show_record))
        chosen.append(ui_theme.button("Modifier…", self.edit_record, tip="Double-clic"))
        if table == "wishlist":
            chosen.append(ui_theme.button("🔎 Où acheter ?", self.shop_record, tip="Chercher sur internet"))
            chosen.append(ui_theme.button("✓ Acheté", self.buy_record, tip="Déplacer vers le matériel"))
        delete = ui_theme.button("Supprimer", self.delete_record, "danger", "Suppr")
        for widget in chosen:
            actions.addWidget(widget)
        actions.addStretch()
        actions.addWidget(delete)
        layout.addLayout(actions)
        self.row_actions = [*chosen, delete]
        self.grid.itemSelectionChanged.connect(self.update_actions)

        for keys, widget, slot in ((QKeySequence.New, self, self.add_record),
                                   (QKeySequence.Find, self, self.search.setFocus),
                                   (QKeySequence.Delete, self.grid, self.delete_record)):
            shortcut = QShortcut(QKeySequence(keys), widget)
            shortcut.setContext(Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(slot)
        self.refresh()

    def update_actions(self):
        row = self.grid.currentRow()
        chosen = row >= 0 and not self.grid.isRowHidden(row) and bool(self.grid.selectedItems())
        for widget in self.row_actions:
            widget.setEnabled(bool(chosen))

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
        shown = sum(1 for row in self.rows if search.matches(row, self.spec, self.search.text(), chosen))
        total = len(self.rows)
        self.count.setText(f"{total} fiche(s)" if shown == total else f"{shown} sur {total} fiche(s) affichée(s)")
        self.grid.setVisible(shown > 0)
        self.empty.setVisible(shown == 0)
        self.empty.setText("Aucune fiche ne correspond à la recherche ou aux filtres." if total else
                           "Aucune fiche pour l'instant.\nUtilise le bouton « Ajouter » en haut à droite.")
        self.update_actions()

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

    def shop_record(self):
        record_id = self.selected_id()
        if record_id is not None:
            self.find_shops(record_id)

    def find_shops(self, record_id):
        record = records.get(self.table_name, record_id)
        if record:
            ShopsDialog(record, self).exec()

    def buy_record(self):
        record_id = self.selected_id()
        if record_id is None:
            return
        name = records.get(self.table_name, record_id)
        if name and ui_theme.confirm(self, "Acheté", f"Ajouter « {name['name']} » au matériel ?",
                                     "Ajouter au matériel", danger=False):
            records.buy_wish(record_id)
            self.refresh()

    def delete_record(self):
        record_id = self.selected_id()
        if record_id is None:
            return
        record = records.get(self.table_name, record_id)
        if record and ui_theme.confirm(
                self, "Supprimer la fiche",
                f"Supprimer « {record['name']} » ? La fiche et ses photos seront perdues.", "Supprimer"):
            records.delete(self.table_name, record_id)
            self.refresh()

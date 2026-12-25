"""MiniFarm Manager — gestion de ferme miniature à l'échelle 1/32."""
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor, QBrush, QPen, QIcon
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QStackedWidget, QTableWidget, QTableWidgetItem,
    QDialog, QFormLayout, QLineEdit, QComboBox, QDoubleSpinBox,
    QTextEdit, QMessageBox, QGraphicsView, QGraphicsScene,
    QGraphicsRectItem, QHeaderView, QButtonGroup
)
from database import connect, initialize
from update_manager import check_for_updates
from image_search import choose_commons_image


STYLE = """
QMainWindow, QWidget { background: #eef2ed; color: #243328; font-size: 14px; }
QLabel#title { font-size: 25px; font-weight: 700; color: #244b32; padding: 8px; }
QLabel#muted { color: #637568; }
QPushButton { background: #356b45; color: white; border: 0; border-radius: 6px; padding: 9px 14px; }
QPushButton:hover { background: #285638; }
QPushButton#nav { text-align: left; padding: 13px; background: #263d30; }
QPushButton#nav:checked { background: #4c8059; }
QWidget#sidebar, QWidget#sidebar QLabel { background: #263d30; }
QTableWidget { background: white; border: 1px solid #d6dfd5; gridline-color: #e6ece5; }
QHeaderView::section { background: #dce7dc; padding: 8px; border: 0; font-weight: 600; }
QLineEdit, QComboBox, QDoubleSpinBox, QTextEdit { background: white; border: 1px solid #cbd7cb; border-radius: 4px; padding: 6px; }
"""


class RecordDialog(QDialog):
    def __init__(self, title, fields, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(360)
        self.form = QFormLayout(self)
        self.inputs = {}
        self.image_path = ""
        self.image_credit = ""
        self.original_image = ""
        for key, label, kind, options in fields:
            if kind == "image":
                self.photo = QLabel("Aucune photo")
                choose = QPushButton("Rechercher une photo…")
                choose.setAutoDefault(False)
                choose.clicked.connect(self.choose_image)
                self.form.addRow(label, self.photo)
                self.form.addRow("", choose)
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
            self.show_photo()

    def show_photo(self):
        if self.image_path and Path(self.image_path).exists():
            self.photo.setPixmap(QIcon(self.image_path).pixmap(160, 120))
            self.photo.setToolTip(self.image_credit)

    def choose_image(self):
        query = " ".join(self.inputs[k].text().strip() for k in ("brand", "name")).strip()
        path, credit = choose_commons_image(query, self)
        if not path:
            return
        self.discard_image()
        self.image_path, self.image_credit = path, credit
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


class TablePage(QWidget):
    def __init__(self, table, title, columns, fields, parent=None):
        super().__init__(parent)
        self.table_name = table
        self.title = title
        self.columns = columns
        self.fields = fields
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        self.heading = QLabel(title)
        self.heading.setObjectName("title")
        header.addWidget(self.heading)
        header.addStretch()
        add = QPushButton("＋ Ajouter")
        add.clicked.connect(self.add_record)
        edit = QPushButton("Modifier")
        edit.clicked.connect(self.edit_record)
        delete = QPushButton("Supprimer")
        delete.clicked.connect(self.delete_record)
        header.addWidget(add)
        header.addWidget(edit)
        header.addWidget(delete)
        layout.addLayout(header)
        self.grid = QTableWidget(0, len(columns) + 1)
        self.grid.setHorizontalHeaderLabels(["ID"] + [c[1] for c in columns])
        self.grid.setColumnHidden(0, True)
        self.grid.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.grid.setSelectionBehavior(QTableWidget.SelectRows)
        self.grid.setEditTriggers(QTableWidget.NoEditTriggers)
        if table == "equipment":
            self.grid.setIconSize(QSize(96, 72))
        self.grid.cellDoubleClicked.connect(lambda row, column: self.edit_record())
        layout.addWidget(self.grid)
        self.refresh()

    def refresh(self):
        names = [c[0] for c in self.columns]
        if self.table_name == "equipment":
            names += ["image_path", "image_credit"]
        with connect() as db:
            rows = db.execute(f"SELECT id, {', '.join(names)} FROM {self.table_name} ORDER BY id DESC").fetchall()
        self.grid.setRowCount(len(rows))
        for r, row in enumerate(rows):
            self.grid.setItem(r, 0, QTableWidgetItem(str(row["id"])))
            for c, (key, label) in enumerate(self.columns, 1):
                self.grid.setItem(r, c, QTableWidgetItem(str(row[key] if row[key] is not None else "")))
            if self.table_name == "equipment" and row["image_path"]:
                item = self.grid.item(r, 1)
                item.setIcon(QIcon(row["image_path"]))
                item.setToolTip(row["image_credit"] or "")
                self.grid.setRowHeight(r, 80)
            else:
                self.grid.setRowHeight(r, self.grid.verticalHeader().defaultSectionSize())

    def add_record(self):
        dialog = RecordDialog("Ajouter — " + self.title, self.fields, self)
        if dialog.exec() == QDialog.Accepted:
            data = dialog.values()
            keys = list(data)
            with connect() as db:
                db.execute(
                    f"INSERT INTO {self.table_name} ({', '.join(keys)}) VALUES ({', '.join('?' for _ in keys)})",
                    [data[k] for k in keys]
                )
            self.refresh()

    def edit_record(self):
        row = self.grid.currentRow()
        if row < 0:
            QMessageBox.information(self, "Sélection", "Sélectionne d'abord une ligne.")
            return
        record_id = int(self.grid.item(row, 0).text())
        with connect() as db:
            record = db.execute(f"SELECT * FROM {self.table_name} WHERE id = ?", (record_id,)).fetchone()
        dialog = RecordDialog("Modifier — " + self.title, self.fields, self)
        dialog.load(record)
        if dialog.exec() != QDialog.Accepted:
            return
        data = dialog.values()
        with connect() as db:
            db.execute(
                f"UPDATE {self.table_name} SET {', '.join(k + ' = ?' for k in data)} WHERE id = ?",
                [*data.values(), record_id]
            )
        if dialog.original_image and dialog.original_image != dialog.image_path:
            Path(dialog.original_image).unlink(missing_ok=True)
        self.refresh()

    def delete_record(self):
        row = self.grid.currentRow()
        if row < 0:
            QMessageBox.information(self, "Sélection", "Sélectionne d'abord une ligne.")
            return
        record_id = int(self.grid.item(row, 0).text())
        answer = QMessageBox.question(self, "Confirmation", "Supprimer cet élément ?")
        if answer == QMessageBox.Yes:
            with connect() as db:
                if self.table_name == "equipment":
                    row_data = db.execute("SELECT image_path FROM equipment WHERE id = ?", (record_id,)).fetchone()
                    if row_data and row_data["image_path"]:
                        Path(row_data["image_path"]).unlink(missing_ok=True)
                db.execute(f"DELETE FROM {self.table_name} WHERE id = ?", (record_id,))
            self.refresh()


class Dashboard(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        title = QLabel("Bienvenue sur MiniFarm Manager")
        title.setObjectName("title")
        subtitle = QLabel("Le centre de pilotage de ta ferme miniature — échelle 1/32")
        subtitle.setObjectName("muted")
        layout.addWidget(title)
        layout.addWidget(subtitle)
        self.stats = QLabel()
        self.stats.setStyleSheet("font-size:18px; background:white; padding:22px; border-radius:8px;")
        layout.addWidget(self.stats)
        info = QLabel("Commence par enregistrer tes modèles réduits et tes parcelles dans les rubriques à gauche.")
        info.setWordWrap(True)
        layout.addWidget(info)
        layout.addStretch()
        self.refresh()

    def refresh(self):
        with connect() as db:
            equipment = db.execute("SELECT COUNT(*) FROM equipment").fetchone()[0]
            fields = db.execute("SELECT COUNT(*) FROM fields").fetchone()[0]
            buildings = db.execute("SELECT COUNT(*) FROM buildings").fetchone()[0]
        self.stats.setText(
            f"🚜  Matériel : {equipment} modèle(s)\n\n"
            f"🌱  Parcelles : {fields}\n\n"
            f"🏠  Bâtiments : {buildings}"
        )


class DioramaView(QGraphicsView):
    """Vue qui signale la fin d'un déplacement à la souris."""
    def __init__(self, scene, on_release):
        super().__init__(scene)
        self.on_release = on_release

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.on_release()


class DioramaPage(QWidget):
    COLORS = {"Parcelle": "#a8c98d", "Bâtiment": "#c6b49b"}

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        title = QLabel("Atelier diorama 2D")
        title.setObjectName("title")
        layout.addWidget(title)
        bar = QHBoxLayout()
        add_field = QPushButton("＋ Ajouter une parcelle")
        add_hangar = QPushButton("＋ Ajouter un bâtiment")
        clear = QPushButton("Effacer le plan")
        bar.addWidget(add_field)
        bar.addWidget(add_hangar)
        bar.addWidget(clear)
        layout.addLayout(bar)
        self.scene = QGraphicsScene(0, 0, 1000, 650)
        self.scene.setBackgroundBrush(QBrush(QColor("#f9fbf7")))
        # Fond fixe : la zone de travail ne se déplace pas.
        self.scene.addRect(20, 20, 950, 600, QPen(QColor("#55715a"), 2), QBrush(QColor("#dcebd3"))).setZValue(-1)
        self.shapes = []
        self.view = DioramaView(self.scene, self.save)
        self.view.setMinimumHeight(450)
        self.view.setDragMode(QGraphicsView.RubberBandDrag)
        layout.addWidget(self.view)
        add_field.clicked.connect(lambda: self.add_shape("Parcelle"))
        add_hangar.clicked.connect(lambda: self.add_shape("Bâtiment"))
        clear.clicked.connect(self.clear_plan)
        self.load()

    def add_shape(self, kind):
        count = len(self.shapes)
        self.create_item(kind, 40 + (count * 17) % 650, 40 + (count * 13) % 400, 180, 120)
        self.save()

    def create_item(self, kind, x, y, width, height):
        item = QGraphicsRectItem(0, 0, width, height)
        item.setPos(x, y)
        item.setBrush(QBrush(QColor(self.COLORS.get(kind, "#dddddd"))))
        item.setPen(QPen(QColor("#55715a"), 2))
        item.setFlag(QGraphicsRectItem.GraphicsItemFlag.ItemIsMovable, True)
        item.setFlag(QGraphicsRectItem.GraphicsItemFlag.ItemIsSelectable, True)
        item.setToolTip(kind + " — déplaçable à la souris")
        self.scene.addItem(item)
        self.shapes.append((kind, item))

    def load(self):
        with connect() as db:
            rows = db.execute("SELECT kind, x, y, width, height FROM diorama_items ORDER BY id").fetchall()
        for row in rows:
            self.create_item(row["kind"], row["x"], row["y"], row["width"], row["height"])

    def save(self):
        with connect() as db:
            db.execute("DELETE FROM diorama_items")
            db.executemany(
                "INSERT INTO diorama_items (name, kind, x, y, width, height) VALUES (?, ?, ?, ?, ?, ?)",
                [(kind, kind, item.x(), item.y(), item.rect().width(), item.rect().height())
                 for kind, item in self.shapes]
            )

    def clear_plan(self):
        if QMessageBox.question(self, "Confirmation", "Effacer tout le plan ?") != QMessageBox.Yes:
            return
        for _, item in self.shapes:
            self.scene.removeItem(item)
        self.shapes.clear()
        self.save()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MiniFarm Manager")
        self.resize(1100, 720)
        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        sidebar = QVBoxLayout()
        brand = QLabel("🚜 MiniFarm\nManager")
        brand.setStyleSheet("font-size:22px; font-weight:700; color:white; padding:16px;")
        brand.setAlignment(Qt.AlignCenter)
        sidebar.addWidget(brand)
        self.stack = QStackedWidget()
        self.pages = []
        dashboard = Dashboard()
        equipment = TablePage("equipment", "Matériel",
            [("name", "Modèle"), ("brand", "Marque"), ("category", "Catégorie"), ("reference", "Référence"), ("condition", "État")],
            [("name", "Nom du modèle", "text", None), ("brand", "Marque", "text", None),
             ("category", "Catégorie", "choice", ["Tracteur", "Moissonneuse", "Remorque", "Outil", "Autre"]),
             ("scale", "Échelle", "choice", ["1/32", "1/16", "1/43", "Autre"]),
             ("reference", "Référence", "text", None),
             ("condition", "État", "choice", ["Neuf", "Très bon état", "Bon état", "À restaurer"]),
             ("notes", "Notes", "notes", None),
             ("image", "Photo", "image", None)])
        fields = TablePage("fields", "Parcelles",
            [("name", "Parcelle"), ("crop", "Culture"), ("area", "Surface (m²)"), ("status", "Statut")],
            [("name", "Nom", "text", None), ("crop", "Culture", "text", None),
             ("area", "Surface en m²", "number", None),
             ("status", "Statut", "choice", ["À planifier", "Semée", "En croissance", "Récoltée"]),
             ("notes", "Notes", "notes", None)])
        buildings = TablePage("buildings", "Bâtiments",
            [("name", "Bâtiment"), ("category", "Type"), ("width", "Largeur (cm)"), ("length", "Longueur (cm)")],
            [("name", "Nom", "text", None), ("category", "Type", "choice", ["Hangar", "Étable", "Silo", "Atelier", "Autre"]),
             ("width", "Largeur (cm)", "number", None), ("length", "Longueur (cm)", "number", None),
             ("notes", "Notes", "notes", None)])
        diorama = DioramaPage()
        self.pages = [dashboard, equipment, fields, buildings, diorama]
        for page in self.pages:
            self.stack.addWidget(page)
        self.nav_group = QButtonGroup(self)
        for index, label in enumerate(["🏡  Tableau de bord", "🚜  Matériel", "🌱  Parcelles", "🏠  Bâtiments", "🗺️  Diorama 2D"]):
            button = QPushButton(label)
            button.setObjectName("nav")
            button.setCheckable(True)
            self.nav_group.addButton(button)
            button.clicked.connect(lambda checked=False, i=index: self.show_page(i))
            sidebar.addWidget(button)
            if index == 0:
                self.nav_home = button
        update_button = QPushButton("↻  Vérifier les mises à jour")
        update_button.setObjectName("nav")
        update_button.clicked.connect(lambda: check_for_updates(self))
        sidebar.addWidget(update_button)
        sidebar.addStretch()
        foot = QLabel("Version 0.1.0 • Échelle 1/32")
        foot.setStyleSheet("color:#c8d6ca; padding:10px;")
        sidebar.addWidget(foot)
        side_widget = QWidget()
        side_widget.setLayout(sidebar)
        side_widget.setFixedWidth(225)
        side_widget.setObjectName("sidebar")
        side_widget.setAttribute(Qt.WA_StyledBackground, True)
        layout.addWidget(side_widget)
        layout.addWidget(self.stack, 1)
        self.nav_home.setChecked(True)

    def show_page(self, index):
        self.stack.setCurrentIndex(index)
        page = self.pages[index]
        if hasattr(page, "refresh"):
            page.refresh()


def main():
    initialize()
    app = QApplication(sys.argv)
    app.setApplicationName("MiniFarmManager")
    app.setStyleSheet(STYLE)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

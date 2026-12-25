"""Atelier diorama 2D à l'échelle : une unité de la scène vaut un centimètre."""
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QBrush, QPen, QPainter, QShortcut, QKeySequence, QPolygonF
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox, QDialog, QFormLayout,
    QLineEdit, QDoubleSpinBox, QDialogButtonBox, QMessageBox, QGraphicsView, QGraphicsScene,
    QGraphicsRectItem, QGraphicsSimpleTextItem
)

import diorama_data
import shapes


def _pen():
    pen = QPen(QColor("#55715a"), 2)
    pen.setCosmetic(True)  # même épaisseur quel que soit le zoom
    return pen


def _paint_shape(painter, shape):
    if shape[0] == "line":
        _, x1, y1, x2, y2, color, thickness = shape
        painter.setPen(QPen(QColor(color), thickness))
        painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        return
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(QColor(shape[-1])))
    if shape[0] == "polygon":
        painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in shape[1]]))
    else:
        rect = QRectF(*shape[1:5])
        painter.drawEllipse(rect) if shape[0] == "ellipse" else painter.drawRect(rect)


class DioramaItem(QGraphicsRectItem):
    def __init__(self, data):
        super().__init__()
        self.kind, self.name, self.ref_id = data["kind"], data["name"], data["ref_id"]
        self.detail = data["detail"] or ""
        self.style = shapes.style_of(self.kind, self.detail)
        self.backing = QGraphicsRectItem(self)  # fond clair derrière le nom
        self.backing.setBrush(QBrush(QColor(255, 255, 255, 190)))
        self.backing.setPen(QPen(Qt.NoPen))
        self.label = QGraphicsSimpleTextItem(self)
        self.setFlag(QGraphicsRectItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsRectItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.resize(data["width"], data["height"])
        self.setPos(data["x"], data["y"])
        self.setRotation(data["rotation"] or 0)

    def resize(self, width, height):
        self.setRect(0, 0, width, height)
        self.setTransformOriginPoint(width / 2, height / 2)
        self.drawing = shapes.drawing(self.style, width, height)
        self.label.setText(self.name)
        bounds = self.label.boundingRect()
        scale = min(width * 0.9 / max(bounds.width(), 1), height * 0.3 / max(bounds.height(), 1), 0.25)
        self.label.setScale(scale)
        x, y = (width - bounds.width() * scale) / 2, (height - bounds.height() * scale) / 2
        self.label.setPos(x, y)
        self.backing.setRect(x - 0.3, y, bounds.width() * scale + 0.6, bounds.height() * scale)
        self.setToolTip(f"{self.kind} : {self.name} — {width:g} × {height:g} cm")
        self.update()

    def paint(self, painter, option, widget=None):
        painter.save()
        for shape in self.drawing:
            _paint_shape(painter, shape)
        painter.restore()
        if self.isSelected():
            pen = QPen(QColor("#d2302c"), 2, Qt.DashLine)
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(self.rect())

    def data_dict(self):
        return {"kind": self.kind, "name": self.name, "detail": self.detail, "ref_id": self.ref_id,
                "x": self.x(), "y": self.y(), "width": self.rect().width(), "height": self.rect().height(),
                "rotation": self.rotation()}


class DioramaView(QGraphicsView):
    """Vue ajustée à la table, qui signale la fin d'un déplacement."""
    def __init__(self, scene, on_release):
        super().__init__(scene)
        self.on_release = on_release
        self.setRenderHint(QPainter.Antialiasing)

    def fit(self):
        self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()

    def showEvent(self, event):
        super().showEvent(event)
        self.fit()

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.on_release()


class DioramaPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        title = QLabel("Atelier diorama 2D")
        title.setObjectName("title")
        layout.addWidget(title)

        add_bar = QHBoxLayout()
        self.catalog = QComboBox()
        add_bar.addWidget(self.catalog, 1)
        add_bar.addWidget(self.button("＋ Ajouter au plan", self.add_item))
        layout.addLayout(add_bar)

        bar = QHBoxLayout()
        for text, slot in (("Modifier…", self.edit_item), ("Pivoter 15°", lambda: self.rotate(15)),
                           ("Pivoter 90°", lambda: self.rotate(90)), ("Supprimer l'élément", self.delete_items),
                           ("Table…", self.edit_table), ("Effacer le plan", self.clear_plan)):
            bar.addWidget(self.button(text, slot))
        layout.addLayout(bar)

        self.scene = QGraphicsScene()
        self.items = []
        self.view = DioramaView(self.scene, self.save)
        self.view.setMinimumHeight(420)
        self.view.setDragMode(QGraphicsView.RubberBandDrag)
        layout.addWidget(self.view)
        self.size_label = QLabel()
        self.size_label.setObjectName("muted")
        layout.addWidget(self.size_label)
        shortcut = QShortcut(QKeySequence(QKeySequence.Delete), self.view)
        shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self.delete_items)
        self.refresh()

    def button(self, text, slot):
        button = QPushButton(text)
        button.clicked.connect(lambda checked=False: slot())
        return button

    def refresh(self):
        """Recharge le plan et la liste des éléments."""
        self.entries = diorama_data.catalog()
        self.catalog.clear()
        self.catalog.addItems([entry["label"] for entry in self.entries])
        self.items = []
        self.scene.clear()
        width, depth = diorama_data.table_size()
        self.scene.setSceneRect(-3, -3, width + 6, depth + 6)
        self.scene.setBackgroundBrush(QBrush(QColor("#f9fbf7")))
        self.scene.addRect(0, 0, width, depth, _pen(), QBrush(QColor("#dcebd3"))).setZValue(-1)
        for data in diorama_data.load_items():
            self.create_item(data)
        self.size_label.setText(f"Table : {width:g} × {depth:g} cm")
        self.view.fit()

    def create_item(self, data):
        item = DioramaItem(data)
        self.scene.addItem(item)
        self.items.append(item)
        return item

    def save(self):
        diorama_data.save_items([item.data_dict() for item in self.items])

    def add_item(self):
        index = self.catalog.currentIndex()
        if index < 0:
            return
        offset = len(self.items) % 10 * 4
        data = dict(self.entries[index], x=5 + offset, y=5 + offset, rotation=0)
        self.scene.clearSelection()
        self.create_item(data).setSelected(True)
        self.save()

    def selected(self):
        items = [item for item in self.items if item.isSelected()]
        if not items:
            QMessageBox.information(self, "Sélection", "Clique d'abord sur un élément du plan.")
        return items

    def ask(self, title, values, name=None):
        """Petite fenêtre : nom facultatif et dimensions en cm."""
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        form = QFormLayout(dialog)
        name_input = None
        if name is not None:
            name_input = QLineEdit(name)
            form.addRow("Nom", name_input)
        spins = []
        for label, value in values:
            spin = QDoubleSpinBox()
            spin.setRange(1, 2000)
            spin.setSuffix(" cm")
            spin.setValue(value)
            form.addRow(label, spin)
            spins.append(spin)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() != QDialog.Accepted:
            return None
        return (name_input.text().strip() if name_input else None, [spin.value() for spin in spins])

    def edit_item(self):
        items = self.selected()
        if not items:
            return
        item = items[0]
        result = self.ask("Modifier l'élément", [("Largeur", item.rect().width()),
                                                 ("Longueur", item.rect().height())],
                          None if item.ref_id else item.name)
        if result:
            item.name = result[0] or item.name  # fiche liée : nom inchangé
            item.resize(*result[1])
            self.save()

    def rotate(self, angle):
        items = self.selected()
        for item in items:
            item.setRotation((item.rotation() + angle) % 360)
        if items:
            self.save()

    def delete_items(self):
        items = self.selected()
        for item in items:
            self.items.remove(item)
            self.scene.removeItem(item)
        if items:
            self.save()

    def edit_table(self):
        width, depth = diorama_data.table_size()
        result = self.ask("Taille de la table", [("Largeur", width), ("Profondeur", depth)])
        if result:
            diorama_data.set_table_size(*result[1])
            self.refresh()

    def clear_plan(self):
        if QMessageBox.question(self, "Confirmation", "Effacer tout le plan ?") != QMessageBox.Yes:
            return
        for item in self.items:
            self.scene.removeItem(item)
        self.items = []
        self.save()

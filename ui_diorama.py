"""Atelier diorama 2D à l'échelle : une unité de la scène vaut un centimètre."""
import uuid
from pathlib import Path

from PySide6.QtCore import Qt, QEvent, QPointF, QRectF
from PySide6.QtGui import QColor, QBrush, QPen, QPainter, QShortcut, QKeySequence, QPolygonF, QImage
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QComboBox, QDialog, QFormLayout,
    QLineEdit, QDoubleSpinBox, QDialogButtonBox, QMessageBox, QGraphicsView, QGraphicsScene,
    QGraphicsRectItem, QGraphicsSimpleTextItem, QMenu,
    QFileDialog, QInputDialog
)

import diorama_data
import hitch
import shapes
import ui_theme
from ui_view3d import View3DDialog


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
        self.uid = data.get("uid") or uuid.uuid4().hex
        self.hitch = data.get("hitch") or ""  # uid du véhicule qui tire
        self.backing = QGraphicsRectItem(self)  # fond clair derrière le nom
        self.backing.setBrush(QBrush(QColor(255, 255, 255, 190)))
        self.backing.setPen(QPen(Qt.NoPen))
        self.label = QGraphicsSimpleTextItem(self)
        self.ground = shapes.is_ground(self.kind, self.detail)
        self.side = hitch.slot(self.kind, self.detail)
        self.unlocked = False  # une surface au sol ne se déplace que depuis son menu
        self.update_lock()
        self.setFlag(QGraphicsRectItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setZValue(0 if self.ground else 1)  # les surfaces restent sous le reste
        self.resize(data["width"], data["height"])
        self.setPos(data["x"], data["y"])
        self.setRotation(data["rotation"] or 0)

    def movable(self):
        return not self.hitch and (not self.ground or self.unlocked)

    def update_lock(self):
        self.setFlag(QGraphicsRectItem.GraphicsItemFlag.ItemIsMovable, self.movable())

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
        # Le nom du matériel n'apparaît que dans l'infobulle.
        named = self.kind in ("Parcelle", "Bâtiment")
        self.label.setVisible(named)
        self.backing.setVisible(named)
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
                "rotation": self.rotation(), "uid": self.uid, "hitch": self.hitch}

    def geometry_cm(self):
        return self.x(), self.y(), self.rect().width(), self.rect().height(), self.rotation()


class DioramaView(QGraphicsView):
    """Vue de la table : zoom au pavé tactile ou à la molette, déplacement en tirant le fond."""
    MAX_ZOOM = 15.0

    def __init__(self, scene, on_move, on_release, on_menu):
        super().__init__(scene)
        self.on_menu = on_menu
        self.on_move = on_move
        self.on_release = on_release
        self.zoom = 1.0  # 1 = table entière
        self.setRenderHint(QPainter.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)

    def fit(self):
        self.fitInView(self.sceneRect(), Qt.KeepAspectRatio)
        self.scale(self.zoom, self.zoom)

    def show_all(self):
        self.zoom = 1.0
        self.fit()

    def zoom_by(self, factor):
        target = min(max(self.zoom * factor, 1.0), self.MAX_ZOOM)
        if target == 1.0:
            self.show_all()
        else:
            factor, self.zoom = target / self.zoom, target
            self.scale(factor, factor)

    def wheelEvent(self, event):  # deux doigts sur le pavé tactile, ou molette
        delta = event.angleDelta().y() or event.pixelDelta().y()
        self.zoom_by(1.0015 ** delta)
        event.accept()

    def viewportEvent(self, event):  # pincement, quand le système le transmet
        if event.type() == QEvent.NativeGesture and event.gestureType() == Qt.ZoomNativeGesture:
            self.zoom_by(1.0 + event.value())
            return True
        return super().viewportEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.zoom == 1.0:  # zoomé, les barres de défilement ne doivent pas recentrer
            self.fit()

    def showEvent(self, event):
        super().showEvent(event)
        self.fit()

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        self.on_move()

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.on_release(event.button() == Qt.LeftButton)

    def contextMenuEvent(self, event):
        item = self.itemAt(event.pos())
        while item is not None and not isinstance(item, DioramaItem):
            item = item.parentItem()  # clic sur le nom écrit dans l'élément
        if item is not None:
            self.on_menu(item, event.globalPos())


class DioramaPage(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(10)
        self.history, self.last, self.shown_plan = [], None, None

        # En-tête : choix du plan, réglages du plan regroupés dans un menu, vue 3D.
        self.plan_choice = QComboBox()
        self.plan_choice.setMinimumWidth(170)
        self.plan_choice.setToolTip("Plan affiché")
        self.plan_choice.activated.connect(lambda index: self.choose_plan())
        options = ui_theme.button("Plan et table")
        menu = QMenu(options)
        for text, slot in (("Nouveau plan…", self.new_plan), ("Dupliquer le plan…", lambda: self.new_plan(True)),
                           ("Renommer le plan…", self.rename_plan), (None, None),
                           ("Exporter en image…", self.export_image), ("Taille de la table…", self.edit_table),
                           (None, None), ("Effacer le plan…", self.clear_plan),
                           ("Supprimer le plan…", self.delete_plan)):
            if text is None:
                menu.addSeparator()
            else:
                menu.addAction(text).triggered.connect(lambda checked=False, s=slot: s())
        options.setMenu(menu)
        bar, self.size_label = ui_theme.header(
            "Diorama", "", [self.plan_choice, options, self.button("Vue 3D", self.show_3d, tip="Voir le plan en volume")])
        layout.addLayout(bar)

        add_bar = QHBoxLayout()
        self.catalog = QComboBox()
        self.catalog.setMaxVisibleItems(20)
        add_bar.addWidget(self.catalog, 1)
        add_bar.addWidget(self.button("＋ Ajouter au plan", self.add_item, "primary"))
        add_bar.addSpacing(16)
        self.undo_button = self.button("↶ Annuler", self.undo, tip="Ctrl+Z")
        add_bar.addWidget(self.undo_button)
        add_bar.addWidget(self.button("Vue entière", lambda: self.view.show_all(), tip="Revenir à toute la table"))
        layout.addLayout(add_bar)

        # Actions sur l'élément choisi, grisées sans sélection.
        selection_bar = QHBoxLayout()
        self.selection_label = ui_theme.muted()
        selection_bar.addWidget(self.selection_label, 1)
        self.hitch_button = self.button("Atteler", self.toggle_hitch)
        self.item_actions = [
            self.button("Modifier…", self.edit_item, tip="Dimensions de l'élément"),
            self.button("⟳ 15°", lambda: self.rotate(15), tip="Pivoter de 15°"),
            self.button("⟳ 90°", lambda: self.rotate(90), tip="Pivoter de 90°"),
        ]
        delete = self.button("Supprimer", self.delete_items, "danger", "Suppr")
        for widget in (*self.item_actions, self.hitch_button, delete):
            selection_bar.addWidget(widget)
        self.item_actions.append(delete)
        layout.addLayout(selection_bar)

        self.scene = QGraphicsScene()
        self.items = []
        self.scene.selectionChanged.connect(self.update_actions)
        self.view = DioramaView(self.scene, self.follow, self.released, self.show_menu)
        self.view.setMinimumHeight(380)
        self.view.setDragMode(QGraphicsView.ScrollHandDrag)
        layout.addWidget(self.view, 1)
        layout.addWidget(ui_theme.muted("Zoom : deux doigts sur le pavé tactile · Clic droit : menu de l'élément · "
                                        "Parcelles et surfaces : clic droit puis « Déplacer »"))
        shortcut = QShortcut(QKeySequence(QKeySequence.Delete), self.view)
        shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        shortcut.activated.connect(self.delete_items)
        undo = QShortcut(QKeySequence(QKeySequence.Undo), self.view)
        undo.setContext(Qt.WidgetWithChildrenShortcut)
        undo.activated.connect(self.undo)
        self.refresh()

    def button(self, text, slot, kind="", tip=""):
        return ui_theme.button(text, slot, kind, tip)

    def update_actions(self):
        """Adapte la barre à l'élément choisi."""
        try:
            chosen = [item for item in self.items if item.isSelected()]
            item = chosen[0] if chosen else None
            for widget in self.item_actions:
                widget.setEnabled(item is not None)
            towing = item is not None and any(other.hitch == item.uid for other in self.items)
            attached = item is not None and bool(item.hitch)
            self.hitch_button.setText("Dételer" if attached or towing else "Atteler")
            self.hitch_button.setEnabled(item is not None and bool(
                attached or item.side or hitch.can_pull(item.kind, item.detail)))
            self.selection_label.setText(f"Sélection : {item.name}" if item else
                                         "Clique un élément du plan pour le modifier.")
            self.undo_button.setEnabled(bool(self.history))
        except RuntimeError:  # la scène est détruite à la fermeture du logiciel
            pass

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
        self.follow()
        plan = diorama_data.current_plan()
        if plan != self.shown_plan:
            self.history, self.shown_plan = [], plan
        self.last = [item.data_dict() for item in self.items]
        self.plan_choice.clear()
        self.plan_choice.addItems(diorama_data.plans())
        self.plan_choice.setCurrentText(plan)
        self.size_label.setText(f"Table de {width:g} × {depth:g} cm · échelle 1/32")
        self.view.fit()
        self.update_actions()

    def create_item(self, data):
        item = DioramaItem(data)
        self.scene.addItem(item)
        self.items.append(item)
        return item

    def show_3d(self):
        self.save()
        View3DDialog(self).exec()

    def show_menu(self, item, position):
        """Clic droit : actions de l'élément ; seul moyen de déplacer une surface au sol."""
        self.scene.clearSelection()
        item.setSelected(True)
        menu = QMenu(self)
        entries = [("Modifier…", self.edit_item), ("Pivoter 90°", lambda: self.rotate(90)),
                   ("Supprimer", self.delete_items)]
        if item.ground:
            entries.insert(0, ("Déplacer", lambda: self.unlock(item)))
        elif item.hitch or item.side or hitch.can_pull(item.kind, item.detail):
            entries.insert(0, ("Atteler / Dételer", self.toggle_hitch))
        for text, slot in entries:
            menu.addAction(text).triggered.connect(lambda checked=False, s=slot: s())
        menu.exec(position)

    def unlock(self, item):
        item.unlocked = True
        item.update_lock()
        item.setCursor(Qt.SizeAllCursor)

    def released(self, left):
        """Fin d'un glissement : enregistre, et reverrouille les parcelles."""
        if left:
            for item in self.items:
                if item.unlocked:
                    item.unlocked = False
                    item.update_lock()
                    item.unsetCursor()
        self.save()

    def follow(self):
        """Replace chaque outil attelé devant ou derrière son véhicule."""
        pullers = {item.uid: item for item in self.items}
        for item in self.items:
            puller = pullers.get(item.hitch)
            if item.hitch and puller is None:  # véhicule supprimé
                item.hitch = ""
            item.update_lock()
            if item.hitch:
                x, y, angle = hitch.place(puller.geometry_cm(), item.rect().width(), item.rect().height(),
                                          item.side or hitch.REAR, puller.style.partition(":")[0] in hitch.LOADERS)
                item.setZValue(2)
                item.setPos(x, y)
                item.setRotation(angle)

    def toggle_hitch(self):
        items = self.selected()
        if not items:
            return
        item = items[0]
        if item.hitch:
            item.hitch = ""
            item.setZValue(1)
        elif hitch.can_pull(item.kind, item.detail):
            attached = [other for other in self.items if other.hitch == item.uid]
            if attached:
                for other in attached:
                    other.hitch = ""
            else:
                free = [o for o in self.items if not o.hitch and o.side]
                if not free:
                    QMessageBox.information(self, "Attelage", "Ajoute d'abord une remorque ou un outil libre.")
                    return
                self.nearest(item, free).hitch = item.uid
        elif item.side:
            busy = {other.hitch for other in self.items if other.side == item.side}
            free = [o for o in self.items if o.uid not in busy and hitch.can_pull(o.kind, o.detail)]
            if not free:
                QMessageBox.information(self, "Attelage",
                                        "Aucun tracteur ou chariot télescopique libre sur le plan.")
                return
            item.hitch = self.nearest(item, free).uid
        else:
            QMessageBox.information(self, "Attelage",
                                    "Sélectionne une remorque, un outil, un tracteur ou un télescopique.")
            return
        self.follow()
        self.save()

    def nearest(self, item, others):
        def distance(other):
            (x1, y1, w1, h1, _), (x2, y2, w2, h2, _) = item.geometry_cm(), other.geometry_cm()
            return (x1 + w1 / 2 - x2 - w2 / 2) ** 2 + (y1 + h1 / 2 - y2 - h2 / 2) ** 2
        return min(others, key=distance)

    def save(self):
        self.follow()
        data = [item.data_dict() for item in self.items]
        if data != self.last:
            if self.last is not None:
                self.history = self.history[-49:] + [self.last]
            self.last = data
        diorama_data.save_items(data)
        self.update_actions()

    def undo(self):
        if not self.history:
            QMessageBox.information(self, "Annuler", "Rien à annuler sur ce plan.")
            return
        data = self.history.pop()
        diorama_data.save_items(data)
        for item in data:  # la taille d'une parcelle ou d'un bâtiment vit sur sa fiche
            if item["ref_id"] and item["kind"] in ("Parcelle", "Bâtiment"):
                diorama_data.set_record_size(item["kind"], item["ref_id"], item["width"], item["height"])
        self.refresh()

    def choose_plan(self):
        diorama_data.set_current_plan(self.plan_choice.currentText())
        self.refresh()

    def ask_name(self, title, text=""):
        name, ok = QInputDialog.getText(self, title, "Nom du plan", QLineEdit.Normal, text)
        return name if ok else None

    def plan_action(self, action):
        try:
            action()
        except ValueError as error:
            QMessageBox.warning(self, "Plan", str(error))
        self.refresh()

    def new_plan(self, duplicate=False):
        name = self.ask_name("Dupliquer le plan" if duplicate else "Nouveau plan")
        if name is not None:
            self.plan_action(lambda: diorama_data.new_plan(name, duplicate))

    def rename_plan(self):
        name = self.ask_name("Renommer le plan", diorama_data.current_plan())
        if name is not None:
            self.plan_action(lambda: diorama_data.rename_plan(name))

    def delete_plan(self):
        question = f"Supprimer le plan « {diorama_data.current_plan()} » ?"
        if ui_theme.confirm(self, "Supprimer le plan", question, "Supprimer le plan"):
            self.plan_action(diorama_data.delete_plan)

    def export_image(self):
        path, _ = QFileDialog.getSaveFileName(self, "Exporter le plan", str(Path.home() / "diorama.png"),
                                              "Image PNG (*.png)")
        if not path:
            return
        self.scene.clearSelection()
        area = self.scene.sceneRect()
        image = QImage(int(area.width() * 10), int(area.height() * 10), QImage.Format_ARGB32)
        image.fill(QColor("#f9fbf7"))
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        self.scene.render(painter)
        painter.end()
        if not image.save(path if path.lower().endswith(".png") else path + ".png"):
            QMessageBox.warning(self, "Export impossible", "L'image n'a pas pu être enregistrée.")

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
            if item.ref_id and item.kind in ("Parcelle", "Bâtiment"):
                diorama_data.set_record_size(item.kind, item.ref_id, *result[1])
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
        if not ui_theme.confirm(self, "Effacer le plan", "Retirer tous les éléments de ce plan ?",
                                "Effacer le plan"):
            return
        for item in self.items:
            self.scene.removeItem(item)
        self.items = []
        self.save()

"""Fenêtre 3D du diorama : tirer pour tourner, deux doigts pour zoomer."""
from pathlib import Path

from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QColor, QBrush, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget
)

import diorama_data
import view3d

START = (30.0, 40.0)


class Canvas(QWidget):
    def __init__(self):
        super().__init__()
        self.items = diorama_data.load_items()
        self.table = diorama_data.table_size()
        self.azimuth, self.elevation = START
        self.zoom = 1.0
        self.last = None
        self.faces = None
        self.setMinimumSize(600, 400)

    def turn(self, azimuth, elevation):
        self.azimuth = azimuth % 360
        self.elevation = min(max(elevation, 15.0), 90.0)
        self.faces = None  # à recalculer
        self.update()

    def paintEvent(self, event):
        if self.faces is None:
            self.faces = view3d.scene(self.items, self.table, self.azimuth, self.elevation)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor("#eef2ed"))
        # Échelle d'après la diagonale : la table ne change pas de taille en tournant.
        scale = min(self.width(), self.height() * 1.6) / ((self.table[0] ** 2 + self.table[1] ** 2) ** 0.5 + 6)
        painter.translate(self.width() / 2, self.height() / 2)
        painter.scale(scale * self.zoom, scale * self.zoom)
        for points, color in self.faces:
            pen = QPen(QColor(color), 1)  # évite les liserés entre faces voisines
            pen.setCosmetic(True)
            painter.setPen(pen)
            painter.setBrush(QBrush(QColor(color)))
            painter.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points]))
        painter.end()

    def mousePressEvent(self, event):
        self.last = event.position()

    def mouseMoveEvent(self, event):
        if self.last is None:
            return
        move = event.position() - self.last
        self.last = event.position()
        self.turn(self.azimuth - move.x() * 0.5, self.elevation + move.y() * 0.3)

    def mouseReleaseEvent(self, event):
        self.last = None

    def wheelEvent(self, event):
        delta = event.angleDelta().y() or event.pixelDelta().y()
        self.zoom = min(max(self.zoom * 1.0015 ** delta, 0.6), 8.0)
        self.update()
        event.accept()


class View3DDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Diorama 3D")
        self.resize(1000, 680)
        layout = QVBoxLayout(self)
        self.canvas = Canvas()
        layout.addWidget(self.canvas, 1)
        bar = QHBoxLayout()
        hint = QLabel("Tirer pour tourner et incliner • deux doigts pour zoomer")
        hint.setObjectName("muted")
        bar.addWidget(hint, 1)
        for text, slot in (("Exporter en image…", self.export_image), ("Vue de départ", self.reset), ("Fermer", self.accept)):
            button = QPushButton(text)
            button.clicked.connect(lambda checked=False, s=slot: s())
            bar.addWidget(button)
        layout.addLayout(bar)

    def export_image(self):
        path, _ = QFileDialog.getSaveFileName(self, "Exporter la vue", str(Path.home() / "diorama-3d.png"),
                                              "Image PNG (*.png)")
        if path and not self.canvas.grab().save(path if path.lower().endswith(".png") else path + ".png"):
            QMessageBox.warning(self, "Export impossible", "L'image n'a pas pu être enregistrée.")

    def reset(self):
        self.canvas.zoom = 1.0
        self.canvas.turn(*START)

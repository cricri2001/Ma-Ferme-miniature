"""Chargement des photos pour l'affichage (le fichier d'origine n'est jamais modifié)."""
from PySide6.QtGui import QImageReader, QPixmap, QTransform

import records


def load_pixmap(path, angle=None):
    """Photo redressée (orientation de l'appareil) puis pivotée comme demandé."""
    reader = QImageReader(str(path))
    reader.setDecideFormatFromContent(True)
    reader.setAutoTransform(True)
    pixmap = QPixmap.fromImage(reader.read())
    if angle is None:
        angle = records.rotation(path)
    if angle and not pixmap.isNull():
        pixmap = pixmap.transformed(QTransform().rotate(angle))
    return pixmap

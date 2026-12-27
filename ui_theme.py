"""Style du logiciel et composants communs à toutes les pages."""
from string import Template

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from design import COLORS

# Boutons : « primary » pour l'action principale (une seule par zone),
# « danger » pour ce qui supprime, sans type pour le reste.
STYLE = Template("""
QWidget { color: $text; font-size: 14px; }
QMainWindow, QDialog { background: $bg; }
QLabel { background: transparent; }
QLabel#title { font-size: 24px; font-weight: 700; }
QLabel#muted { color: $muted; }
QLabel#empty { color: $muted; font-size: 16px; background: $surface; border: 1px dashed $border_strong;
    border-radius: 8px; padding: 36px; }
QLabel#todo { background: $warning_bg; border: 1px solid $warning_border; border-radius: 8px; padding: 16px; }
QToolTip { background: $text; color: $surface; border: 0; padding: 5px; }

QPushButton { background: $surface; color: $text; border: 1px solid $border_strong; border-radius: 6px;
    padding: 8px 14px; }
QPushButton:hover { background: $hover; }
QPushButton[kind="primary"] { background: $primary; color: white; border-color: $primary; font-weight: 600; }
QPushButton[kind="primary"]:hover { background: $primary_hover; }
QPushButton[kind="danger"] { color: $danger; border-color: $danger; }
QPushButton[kind="danger"]:hover { background: $danger_bg; }
QPushButton[kind="card"] { text-align: left; padding: 16px 18px; font-size: 16px; border-color: $border; }
QPushButton:focus { border: 2px solid $focus; }
QPushButton:disabled { background: $disabled_bg; color: $disabled; border-color: $border; }

QWidget#sidebar, QWidget#sidebar QLabel { background: $sidebar; color: $sidebar_text; }
QWidget#sidebar QLabel#brand { font-size: 20px; font-weight: 700; padding: 14px 8px; }
QWidget#sidebar QLabel#section { color: $sidebar_muted; font-size: 11px; font-weight: 700; padding: 12px 12px 2px; }
QWidget#sidebar QLabel#foot { color: $sidebar_muted; font-size: 12px; padding: 6px 10px; }
QPushButton#nav { background: transparent; color: $sidebar_text; text-align: left; border: 0;
    border-left: 4px solid transparent; border-radius: 4px; padding: 10px 10px; }
QPushButton#nav:hover { background: $sidebar_active; }
QPushButton#nav:checked { background: $sidebar_active; border-left-color: $accent; font-weight: 700; }
QPushButton#nav:focus { border-left-color: white; }
QPushButton#gear { background: transparent; color: $sidebar_muted; border: 0; padding: 4px; font-size: 18px; }
QPushButton#gear:hover, QPushButton#gear:focus { background: $sidebar_active; }

QLineEdit, QComboBox, QDoubleSpinBox, QTextEdit { background: $surface; border: 1px solid $border_strong;
    border-radius: 6px; padding: 6px; min-height: 20px; selection-background-color: $selection;
    selection-color: $text; }
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QTextEdit:focus { border: 2px solid $focus; }
QComboBox QAbstractItemView, QMenu { background: $surface; border: 1px solid $border_strong;
    selection-background-color: $selection; selection-color: $text; }
QMenu::item { padding: 7px 22px; }
QMenu::item:selected { background: $selection; }

QTableWidget, QListWidget { background: $surface; border: 1px solid $border; border-radius: 8px;
    alternate-background-color: $bg; gridline-color: $border; selection-background-color: $selection;
    selection-color: $text; }
QHeaderView::section { background: $hover; padding: 8px; border: 0; border-bottom: 1px solid $border_strong;
    font-weight: 600; }
QScrollArea { border: 0; background: transparent; }
QGroupBox { background: $surface; border: 1px solid $border; border-radius: 8px; margin-top: 18px;
    padding: 12px; font-weight: 700; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
""").substitute(COLORS)


def apply(app):
    """Style clair identique quel que soit le thème du système."""
    app.setStyle("Fusion")
    palette = QPalette()
    for role, name in ((QPalette.Window, "bg"), (QPalette.WindowText, "text"), (QPalette.Base, "surface"),
                       (QPalette.AlternateBase, "bg"), (QPalette.Text, "text"), (QPalette.Button, "surface"),
                       (QPalette.ButtonText, "text"), (QPalette.Highlight, "selection"),
                       (QPalette.HighlightedText, "text"), (QPalette.PlaceholderText, "muted")):
        palette.setColor(role, QColor(COLORS[name]))
    app.setPalette(palette)
    app.setStyleSheet(STYLE)


def button(text, slot=None, kind="", tip=""):
    widget = QPushButton(text)
    widget.setProperty("kind", kind)
    widget.setCursor(Qt.PointingHandCursor)
    widget.setAutoDefault(False)
    if tip:
        widget.setToolTip(tip)
    if slot:
        widget.clicked.connect(lambda checked=False: slot())
    return widget


def muted(text=""):
    label = QLabel(text)
    label.setObjectName("muted")
    label.setWordWrap(True)
    return label


def header(title, subtitle="", actions=()):
    """En-tête de page : titre et sous-titre à gauche, actions de la page à droite."""
    bar = QHBoxLayout()
    texts = QVBoxLayout()
    heading = QLabel(title)
    heading.setObjectName("title")
    info = muted(subtitle)
    texts.addWidget(heading)
    texts.addWidget(info)
    bar.addLayout(texts, 1)
    for action in actions:
        bar.addWidget(action, 0, Qt.AlignTop)
    return bar, info


def confirm(parent, title, text, action, danger=True):
    """Confirmation dont le bouton dit ce qu'il fait ; « Annuler » par défaut."""
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    yes = box.addButton(action, QMessageBox.DestructiveRole if danger else QMessageBox.AcceptRole)
    yes.setProperty("kind", "danger" if danger else "primary")
    cancel = box.addButton("Annuler", QMessageBox.RejectRole)
    box.setDefaultButton(cancel)
    box.setEscapeButton(cancel)
    box.exec()
    return box.clickedButton() == yes

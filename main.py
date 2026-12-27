"""MiniFarm Manager — gestion de ferme miniature à l'échelle 1/32."""
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QStandardPaths, QTimer
from PySide6.QtGui import QIcon, QImageReader, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QStackedWidget, QMessageBox, QButtonGroup, QGridLayout
)
import pwa
import records
import ui_theme
from database import initialize
from schema import TABLES, money
from shortcut import create_shortcut, register
from ui_cotations import CotationsPage
from ui_diorama import DioramaPage
from ui_records import TablePage
from ui_settings import SettingsDialog
from update_manager import check_for_updates
from web_server import WebServer


NAVIGATION = (  # (titre de section ou None, libellé) dans l'ordre des pages
    (None, "🏡  Accueil"),
    ("COLLECTION", "🚜  Matériel"), (None, "⭐  Souhaits"),
    ("FERME", "🌱  Parcelles"), (None, "🏠  Bâtiments"), (None, "🗺️  Diorama"), (None, "📈  Cotations"),
)
EQUIPMENT, WISHLIST, FIELDS, BUILDINGS, DIORAMA = 1, 2, 3, 4, 5


class Dashboard(QWidget):
    """Accueil : chiffres cliquables, rappels et raccourcis."""
    def __init__(self, open_page=None, add_record=None):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)
        bar, _ = ui_theme.header("Accueil", "Ta ferme miniature en un coup d'œil — échelle 1/32")
        layout.addLayout(bar)

        grid = QGridLayout()
        grid.setSpacing(12)
        self.cards = []
        for position, index in enumerate((EQUIPMENT, WISHLIST, FIELDS, BUILDINGS)):
            card = ui_theme.button("", (lambda i=index: open_page(i)) if open_page else None, "card",
                                   "Ouvrir la rubrique")
            grid.addWidget(card, position // 2, position % 2)
            self.cards.append(card)
        layout.addLayout(grid)

        layout.addWidget(QLabel("<b>À faire dans les 30 jours</b>"))
        self.due = QLabel()
        self.due.setObjectName("todo")
        self.due.setWordWrap(True)
        self.due.setTextFormat(Qt.PlainText)
        layout.addWidget(self.due)
        self.nothing = ui_theme.muted("Rien de prévu. Les dates de semis et de récolte des parcelles "
                                      "apparaissent ici.")
        layout.addWidget(self.nothing)

        layout.addWidget(QLabel("<b>Raccourcis</b>"))
        shortcuts = QHBoxLayout()
        if add_record:
            shortcuts.addWidget(ui_theme.button("＋ Ajouter un matériel", lambda: add_record(EQUIPMENT), "primary"))
            shortcuts.addWidget(ui_theme.button("＋ Ajouter une parcelle", lambda: add_record(FIELDS)))
        if open_page:
            shortcuts.addWidget(ui_theme.button("Ouvrir le diorama", lambda: open_page(DIORAMA)))
        shortcuts.addStretch()
        layout.addLayout(shortcuts)
        layout.addStretch()
        self.refresh()

    def refresh(self):
        figures = records.summary()
        texts = (
            f"🚜  Matériel\n{figures['equipment']} modèle(s) · {money(figures['equipment_value'])}",
            f"⭐  Souhaits\n{figures['wishlist']} · environ {money(figures['wishlist_value'])}",
            f"🌱  Parcelles\n{figures['fields']}",
            f"🏠  Bâtiments\n{figures['buildings']}",
        )
        for card, text in zip(self.cards, texts):
            card.setText(text)
        due = records.reminders()
        self.due.setText("\n".join(due))
        self.due.setVisible(bool(due))
        self.nothing.setVisible(not due)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MiniFarm Manager")
        self.resize(1180, 760)
        self.setMinimumSize(940, 640)
        root = QWidget()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        sidebar = QVBoxLayout()
        sidebar.setSpacing(2)
        brand = QLabel("🚜 MiniFarm Manager")
        brand.setObjectName("brand")
        brand.setWordWrap(True)
        sidebar.addWidget(brand)
        self.stack = QStackedWidget()
        dashboard = Dashboard(self.show_page, self.add_record)
        tables = [TablePage(name, spec) for name, spec in TABLES.items()]
        diorama = DioramaPage()
        self.pages = [dashboard, *tables, diorama, CotationsPage()]
        for page in self.pages:
            self.stack.addWidget(page)
        self.nav_group = QButtonGroup(self)
        self.nav_buttons = []
        for index, (section, label) in enumerate(NAVIGATION):
            if section:
                heading = QLabel(section)
                heading.setObjectName("section")
                sidebar.addWidget(heading)
            button = QPushButton(label)
            button.setObjectName("nav")
            button.setCheckable(True)
            button.setToolTip(f"Ctrl+{index + 1}")
            self.nav_group.addButton(button)
            button.clicked.connect(lambda checked=False, i=index: self.show_page(i))
            sidebar.addWidget(button)
            self.nav_buttons.append(button)
            shortcut = QShortcut(QKeySequence(f"Ctrl+{index + 1}"), self)
            shortcut.activated.connect(lambda i=index: self.show_page(i))
        sidebar.addStretch()
        update_button = QPushButton("↻  Vérifier les mises à jour")
        update_button.setObjectName("nav")
        update_button.clicked.connect(lambda: check_for_updates(self))
        sidebar.addWidget(update_button)
        foot = QLabel("Version 0.1.0 • Échelle 1/32")
        foot.setObjectName("foot")
        gear = QPushButton("⚙")
        gear.setObjectName("gear")
        gear.setToolTip("Paramètres")
        gear.setAccessibleName("Paramètres")
        gear.setFixedWidth(34)
        gear.clicked.connect(lambda checked=False: self.open_settings())
        foot_bar = QHBoxLayout()
        foot_bar.addWidget(foot, 1)
        foot_bar.addWidget(gear)
        sidebar.addLayout(foot_bar)
        self.phone = QLabel()
        self.phone.setObjectName("foot")
        self.phone.setWordWrap(True)
        self.phone.setTextInteractionFlags(Qt.TextSelectableByMouse)
        sidebar.addWidget(self.phone)
        self.web = None
        self.start_web_server()
        side_widget = QWidget()
        side_widget.setLayout(sidebar)
        side_widget.setFixedWidth(230)
        side_widget.setObjectName("sidebar")
        side_widget.setAttribute(Qt.WA_StyledBackground, True)
        layout.addWidget(side_widget)
        layout.addWidget(self.stack, 1)
        self.nav_buttons[0].setChecked(True)

    def open_settings(self):
        if SettingsDialog(self).exec():
            self.show_page(self.stack.currentIndex())

    def show_phone(self):
        self.phone.setText(f"📱 Sur le téléphone :\n{self.web.url}\nCode : {self.web.code}")

    def add_shortcut(self):
        try:
            QMessageBox.information(self, "Icône de lancement", create_shortcut())
        except Exception as error:
            QMessageBox.warning(self, "Icône non créée", str(error))

    def start_web_server(self):
        """Rend les données accessibles au téléphone sur le même réseau Wi-Fi."""
        folder = Path(QStandardPaths.writableLocation(QStandardPaths.AppDataLocation)) / "equipment_images"
        try:
            self.web = WebServer(folder)
        except OSError as error:
            self.phone.setText("📱 Accès téléphone indisponible\n" + str(error))
            return
        self.web.start()
        QApplication.instance().aboutToQuit.connect(self.web.stop)
        self.show_phone()
        self.seen_revision = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_from_phone)
        self.timer.start(2000)

    def refresh_from_phone(self):
        if self.web.revision != self.seen_revision:
            self.seen_revision = self.web.revision
            self.show_page(self.stack.currentIndex())

    def add_record(self, index):
        self.show_page(index)
        self.pages[index].add_record()

    def show_page(self, index):
        self.stack.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)
        page = self.pages[index]
        if hasattr(page, "refresh"):
            page.refresh()


def main():
    initialize()
    app = QApplication(sys.argv)
    app.setApplicationName("MiniFarmManager")
    app.setDesktopFileName("minifarm")
    try:
        register()
    except OSError:
        pass  # l'icône ne doit jamais empêcher le démarrage
    pixmap = QPixmap()
    pixmap.loadFromData(pwa.icon(256))
    app.setWindowIcon(QIcon(pixmap))
    QImageReader.setAllocationLimit(0)
    ui_theme.apply(app)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

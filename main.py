"""MiniFarm Manager — gestion de ferme miniature à l'échelle 1/32."""
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QStandardPaths, QTimer
from PySide6.QtGui import QIcon, QImageReader, QPixmap
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QStackedWidget, QMessageBox, QButtonGroup
)
import pwa
import records
from database import initialize
from schema import TABLES, money
from shortcut import create_shortcut
from ui_cotations import CotationsPage
from ui_diorama import DioramaPage
from ui_records import TablePage
from ui_settings import SettingsDialog
from update_manager import check_for_updates
from web_server import WebServer


STYLE = """
QMainWindow, QWidget { background: #eef2ed; color: #243328; font-size: 14px; }
QLabel#title { font-size: 25px; font-weight: 700; color: #244b32; padding: 8px; }
QLabel#muted { color: #637568; }
QPushButton { background: #356b45; color: white; border: 0; border-radius: 6px; padding: 9px 14px; }
QPushButton:hover { background: #285638; }
QPushButton#nav { text-align: left; padding: 13px; background: #263d30; }
QPushButton#nav:checked { background: #4c8059; }
QPushButton#gear { background: transparent; color: #c8d6ca; padding: 4px; font-size: 18px; }
QPushButton#gear:hover { background: #4c8059; }
QWidget#sidebar, QWidget#sidebar QLabel { background: #263d30; }
QTableWidget { background: white; border: 1px solid #d6dfd5; gridline-color: #e6ece5; }
QHeaderView::section { background: #dce7dc; padding: 8px; border: 0; font-weight: 600; }
QLineEdit, QComboBox, QDoubleSpinBox, QTextEdit { background: white; border: 1px solid #cbd7cb; border-radius: 4px; padding: 6px; }
"""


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
        self.due = QLabel()
        self.due.setWordWrap(True)
        self.due.setTextFormat(Qt.PlainText)
        self.due.setStyleSheet("font-size:16px; background:#fff3d6; padding:18px; border-radius:8px;")
        layout.addWidget(self.due)
        info = QLabel("Commence par enregistrer tes modèles réduits et tes parcelles dans les rubriques à gauche.")
        info.setWordWrap(True)
        layout.addWidget(info)
        layout.addStretch()
        self.refresh()

    def refresh(self):
        figures = records.summary()
        self.stats.setText(
            f"🚜  Matériel : {figures['equipment']} modèle(s)\n"
            f"       Valeur de la collection : {money(figures['equipment_value'])}\n\n"
            f"⭐  Souhaits : {figures['wishlist']} — environ {money(figures['wishlist_value'])}\n\n"
            f"🌱  Parcelles : {figures['fields']}\n\n"
            f"🏠  Bâtiments : {figures['buildings']}"
        )
        due = records.reminders()
        self.due.setText("📅  À faire\n" + "\n".join(due) if due else "")
        self.due.setVisible(bool(due))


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
        tables = [TablePage(name, spec) for name, spec in TABLES.items()]
        diorama = DioramaPage()
        self.pages = [dashboard, *tables, diorama, CotationsPage()]
        for page in self.pages:
            self.stack.addWidget(page)
        self.nav_group = QButtonGroup(self)
        for index, label in enumerate(["🏡  Tableau de bord", "🚜  Matériel", "⭐  Souhaits", "🌱  Parcelles", "🏠  Bâtiments", "🗺️  Diorama 2D", "📈  Cotations"]):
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
        gear = QPushButton("⚙")
        gear.setObjectName("gear")
        gear.setToolTip("Paramètres")
        gear.setFixedWidth(34)
        gear.clicked.connect(lambda checked=False: self.open_settings())
        foot_bar = QHBoxLayout()
        foot_bar.addWidget(foot, 1)
        foot_bar.addWidget(gear)
        sidebar.addLayout(foot_bar)
        self.phone = QLabel()
        self.phone.setWordWrap(True)
        self.phone.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.phone.setStyleSheet("color:white; padding:10px;")
        sidebar.addWidget(self.phone)
        self.web = None
        self.start_web_server()
        side_widget = QWidget()
        side_widget.setLayout(sidebar)
        side_widget.setFixedWidth(225)
        side_widget.setObjectName("sidebar")
        side_widget.setAttribute(Qt.WA_StyledBackground, True)
        layout.addWidget(side_widget)
        layout.addWidget(self.stack, 1)
        self.nav_home.setChecked(True)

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

    def show_page(self, index):
        self.stack.setCurrentIndex(index)
        page = self.pages[index]
        if hasattr(page, "refresh"):
            page.refresh()


def main():
    initialize()
    app = QApplication(sys.argv)
    app.setApplicationName("MiniFarmManager")
    app.setDesktopFileName("minifarm")
    pixmap = QPixmap()
    pixmap.loadFromData(pwa.icon(256))
    app.setWindowIcon(QIcon(pixmap))
    QImageReader.setAllocationLimit(0)
    app.setStyleSheet(STYLE)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

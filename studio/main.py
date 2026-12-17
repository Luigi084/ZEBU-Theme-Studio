"""Démarrage du Studio."""
import os
import sys

from . import APP_NAME, i18n, paths


def main():
    os.environ.setdefault("QT_QUICK_BACKEND", "software")     # même rendu que sur l'imprimante
    from PyQt6.QtCore import QSettings
    from PyQt6.QtWidgets import QApplication, QMessageBox

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setDesktopFileName("zebu-theme-studio")              # Wayland : relie la fenêtre au .desktop (icône)
    from PyQt6.QtGui import QIcon
    app.setWindowIcon(QIcon(os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.png")))
    os.makedirs(paths.config_dir(), exist_ok=True)
    settings = QSettings(os.path.join(paths.config_dir(), "studio.ini"), QSettings.Format.IniFormat)
    lang = settings.value("language", "", str) or i18n.system()
    i18n.use(lang)

    from . import style
    style.apply(app)
    problem = paths.missing()
    if problem:
        QMessageBox.critical(None, i18n.tr("Missing submodule"), i18n.tr(problem))
        sys.exit(1)

    from .window import MainWindow
    win = MainWindow(settings)
    win.show()
    sys.exit(app.exec())

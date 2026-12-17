"""Démarrage du Studio."""
import os
import sys

from . import APP_NAME, i18n, paths


def main():
    os.environ.setdefault("QT_QUICK_BACKEND", "software")     # même rendu que sur l'imprimante
    from PyQt6.QtCore import QLocale, QSettings
    from PyQt6.QtWidgets import QApplication, QMessageBox

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    os.makedirs(paths.config_dir(), exist_ok=True)
    settings = QSettings(os.path.join(paths.config_dir(), "studio.ini"), QSettings.Format.IniFormat)
    lang = settings.value("language", "", str) or ("fr" if QLocale.system().name().startswith("fr") else "en")
    i18n.use(lang)

    from . import style
    style.apply(app)
    problem = paths.missing()
    if problem:
        QMessageBox.critical(None, i18n.tr("Sous-module manquant"), problem)
        sys.exit(1)

    from .window import MainWindow
    win = MainWindow(settings)
    win.show()
    sys.exit(app.exec())

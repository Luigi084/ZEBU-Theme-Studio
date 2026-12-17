#!/usr/bin/env python3
"""Captures d'écran du README, dans chaque langue demandée :

    python tools/screenshots.py fr en        → docs/screenshots/<langue>-<scène>.png

Sous Linux sans écran : xvfb-run -s "-screen 0 1440x900x24" python tools/screenshots.py fr en
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PyQt6.QtCore import QSettings, QTimer  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from studio import i18n, style  # noqa: E402

OUT = os.path.join(ROOT, "docs", "screenshots")
SCENES = [
    # nom, réglages, page de l'aperçu, ouvrir theme.json
    ("main", {"name": "Aurore", "author": "Luigi", "bg": "#081420", "text": "#eefaf8", "accent": "#43d9a4"}, 0, False),
    ("checks", {"name": "Sable", "author": "Luigi", "bg": "#efe9df", "text": "#8b8478", "accent": "#f2c230"}, 1, False),
    ("fixed", None, 1, True),             # même thème après « Tout corriger »
]


def run(lang):
    app = QApplication.instance() or QApplication(sys.argv)
    i18n.use(lang)
    style.apply(app)
    from studio.window import MainWindow
    settings = QSettings(os.path.join(tempfile.mkdtemp(), "s.ini"), QSettings.Format.IniFormat)
    settings.setValue("check_updates", False)
    w = MainWindow(settings)
    w.resize(1360, 820)
    w.move(0, 0)
    w.show()
    os.makedirs(OUT, exist_ok=True)
    steps, t = [], 4000                    # la fausse imprimante démarre

    def scene(name, values, page, show_json):
        def setup():
            if values is None:
                w._fix_all()
            else:
                for k, v in values.items():
                    if k in w.rows:
                        w.rows[k].set_color(v, emit=True)
                    else:
                        getattr(w, k).setText(v)
                        w._set(k, v)
            w.preview.page.setCurrentIndex(page)
            if show_json != w.json.isVisible():
                w._toggle_json()
            w._check_catalog()

        def shoot():
            app.processEvents()
            g = w.frameGeometry()
            w.screen().grabWindow(0, g.x(), g.y(), g.width(), g.height()).save(os.path.join(OUT, f"{lang}-{name}.png"))
            print("→", f"{lang}-{name}.png")
        return setup, shoot

    for name, values, page, show_json in SCENES:
        setup, shoot = scene(name, values, page, show_json)
        steps += [(t, setup), (t + 1500, shoot)]
        t += 2500
    steps.append((t, lambda: (w.close(), app.quit())))
    for when, f in steps:
        QTimer.singleShot(when, f)
    app.exec()


if __name__ == "__main__":
    langs = sys.argv[1:] or ["fr", "en"]
    if len(langs) > 1:                     # un processus par langue : Qt et le QML repartent de zéro
        import subprocess
        for lang in langs:
            subprocess.run([sys.executable, __file__, lang], check=True)
    else:
        run(langs[0])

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
from PyQt6.QtWidgets import QApplication, QScrollArea  # noqa: E402

from studio import i18n, style  # noqa: E402

OUT = os.path.join(ROOT, "docs", "screenshots")
SCENES = [
    # nom, réglages, page de l'aperçu, ouvrir theme.json, fond (mode, texture), montrer la section Fond
    ("main", {"name": "Aurore", "author": "Luigi", "bg": "#081420", "text": "#eefaf8", "accent": "#43d9a4"}, 0, False,
     ("plain", ""), False),
    ("checks", {"name": "Sable", "author": "Luigi", "bg": "#efe9df", "text": "#8b8478", "accent": "#f2c230"}, 1, False,
     ("plain", ""), False),
    ("fixed", None, 1, True, ("plain", ""), False),                  # même thème après « Tout corriger »
    ("honeycomb", {"name": "Ruche", "author": "Luigi", "bg": "#1d2329", "text": "#eef2f4", "accent": "#f2a93b"}, 0, False,
     ("texture", "honeycomb"), True),
    ("treadplate", {"name": "Atelier alu", "author": "Luigi", "bg": "#3a4047", "text": "#f4f6f7", "accent": "#e8473c"}, 1, False,
     ("texture", "treadplate"), True),
    ("wood", {"name": "Parquet", "author": "Luigi", "bg": "#5a3e2b", "text": "#fbf3e9", "accent": "#e9b44c"}, 0, False,
     ("texture", "wood"), True),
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

    def scene(name, values, page, show_json, back, show_back):
        def setup():
            if values is None:
                w._fix_all()
            else:
                for k in ("hot", "ok", "warn", "err"):       # chaque scène repart des couleurs d'état automatiques
                    w.raw.pop(k, None)
                for k, v in values.items():
                    if k in w.rows:
                        w.rows[k].set_color(v, emit=True)
                    else:
                        getattr(w, k).setText(v)
                        w._set(k, v)
            mode, kind = back
            if kind:
                w.background.kind = kind
            w.background.set_mode(mode)
            if kind:
                w.background.set_kind(kind)
            if show_back:
                w._fix_all()                                  # thème prêt pour le catalogue
            w.preview.page.setCurrentIndex(page)
            scroll = w.findChild(QScrollArea)
            if show_back:
                scroll.ensureWidgetVisible(w.background, 0, 0)
                scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())
            else:
                scroll.verticalScrollBar().setValue(0)
            if show_json != w.json.isVisible():
                w._toggle_json()
            w._check_catalog()

        def shoot():
            app.processEvents()
            g = w.frameGeometry()
            w.screen().grabWindow(0, g.x(), g.y(), g.width(), g.height()).save(os.path.join(OUT, f"{lang}-{name}.png"))
            print("→", f"{lang}-{name}.png")
        return setup, shoot

    for name, values, page, show_json, back, show_back in SCENES:
        setup, shoot = scene(name, values, page, show_json, back, show_back)
        steps += [(t, setup), (t + 2500, shoot)]
        t += 3500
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

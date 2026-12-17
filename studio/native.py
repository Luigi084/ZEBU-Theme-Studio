"""Motifs dessinés par ZEBU Screen lui-même (qml/Patterns.js, clé « pattern », ZEBU Screen 1.11.0 et plus).

Le Studio fait dessiner le même fichier Patterns.js dans une vue QML cachée pour fabriquer l'image de secours
(background.jpg) lue par les versions plus anciennes : elle est donc identique au rendu natif.
Avec un ZEBU Screen plus ancien dans zebu/, kinds est vide et toutes les textures passent par textures.py.
"""
import os
import tempfile

from PIL import Image
from PyQt6.QtCore import QCoreApplication, QMetaObject, QUrl
from PyQt6.QtGui import QImage
from PyQt6.QtQuick import QQuickView

from . import paths

paths.setup()
from zscreen import theme as ztheme  # noqa: E402

JS = os.path.join(paths.ZEBU, "qml", "Patterns.js")
QML = """import QtQuick 2.15
import "%s" as Patterns
Canvas {
    width: 1280; height: 1280
    property var theme: ({})
    property bool done: false
    renderStrategy: Canvas.Immediate
    onPaint: { Patterns.paint(getContext("2d"), width, height, theme); done = true }
}
"""


def kinds():
    return tuple(getattr(ztheme, "PATTERNS", ())) if os.path.isfile(JS) else ()


class Native:
    def __init__(self):
        self.kinds = kinds()
        self.view = None

    def _view(self):
        if self.view is None:
            path = os.path.join(tempfile.gettempdir(), "zebu-studio-motif.qml")
            with open(path, "w", encoding="utf-8") as f:
                f.write(QML % QUrl.fromLocalFile(JS).toString())
            self.view = QQuickView()
            self.view.setSource(QUrl.fromLocalFile(path))
        return self.view

    def render(self, kind, bg, relief, scale, n=1280):
        """Image PIL n×n du motif, telle que ZEBU Screen la dessine. À appeler depuis le fil principal."""
        v = self._view()
        root = v.rootObject()
        v.resize(n, n)
        root.setProperty("width", n)
        root.setProperty("height", n)
        root.setProperty("theme", {"bg": bg, "pattern": kind, "pattern_relief": int(round(relief * 100)),
                                   "pattern_scale": int(round(scale * 100))})
        root.setProperty("done", False)
        QMetaObject.invokeMethod(root, "requestPaint")
        # le Canvas peint pendant un rendu de la fenêtre : rendre jusqu'à ce qu'il l'ait fait
        for _ in range(20):
            q = v.grabWindow()
            if root.property("done"):
                q = v.grabWindow()
                break
            QCoreApplication.processEvents()
        q = q.convertToFormat(QImage.Format.Format_RGB888)
        ptr = q.constBits()
        ptr.setsize(q.sizeInBytes())
        return Image.frombuffer("RGB", (q.width(), q.height()), bytes(ptr), "raw", "RGB", q.bytesPerLine(), 1).copy()

    def close(self):
        if self.view is not None:
            self.view.setSource(QUrl())
            self.view.deleteLater()
            self.view = None

"""Pipette : fige une capture de chaque écran, l'affiche par-dessus tout, et rend la couleur cliquée."""
from PyQt6.QtCore import QPoint, QRect, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QFont, QGuiApplication, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from .i18n import tr

ZOOM, CELLS = 10, 11            # loupe : 11 x 11 pixels grossis 10 fois


class _Overlay(QWidget):
    def __init__(self, picker, screen):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.picker, self.shot = picker, screen.grabWindow(0)
        self.image = self.shot.toImage()
        self.ratio = self.shot.devicePixelRatio() or 1
        self.setGeometry(screen.geometry())
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.pos_ = self.mapFromGlobal(QCursor.pos())

    def color_at(self, p):
        x, y = int(p.x() * self.ratio), int(p.y() * self.ratio)
        if 0 <= x < self.image.width() and 0 <= y < self.image.height():
            return QColor(self.image.pixel(x, y))
        return None

    def paintEvent(self, _):
        p = QPainter(self)
        p.drawPixmap(self.rect(), self.shot)
        c = self.color_at(self.pos_)
        if c is None:
            return
        size = ZOOM * CELLS
        box = QRect(self.pos_ + QPoint(24, 24), self.pos_ + QPoint(24 + size, 24 + size + 28))
        if box.right() > self.width():
            box.moveRight(self.pos_.x() - 24)
        if box.bottom() > self.height():
            box.moveBottom(self.pos_.y() - 24)
        p.fillRect(box.adjusted(-2, -2, 2, 2), QColor("#111"))
        half = CELLS // 2
        for j in range(CELLS):
            for i in range(CELLS):
                q = self.color_at(self.pos_ + QPoint(i - half, j - half)) or QColor("#000")
                p.fillRect(box.left() + i * ZOOM, box.top() + j * ZOOM, ZOOM, ZOOM, q)
        p.setPen(QPen(QColor("#fff"), 1))
        p.drawRect(box.left() + half * ZOOM, box.top() + half * ZOOM, ZOOM - 1, ZOOM - 1)
        band = QRect(box.left(), box.top() + size, size, 28)
        p.fillRect(band, c)
        p.setPen(QColor("#000" if c.lightnessF() > 0.55 else "#fff"))
        f = QFont(self.font())
        f.setBold(True)
        p.setFont(f)
        p.drawText(band, Qt.AlignmentFlag.AlignCenter, c.name())
        hint = tr("Clic : prendre la couleur — Échap : annuler")
        r = p.fontMetrics().boundingRect(hint).adjusted(-10, -6, 10, 6)
        r.moveCenter(QPoint(self.width() // 2, 30))
        p.fillRect(r, QColor(0, 0, 0, 190))
        p.setPen(QColor("#fff"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, hint)

    def mouseMoveEvent(self, e):
        self.pos_ = e.position().toPoint()
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            c = self.color_at(e.position().toPoint())
            self.picker.finish(c.name() if c else "")
        else:
            self.picker.finish("")

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.picker.finish("")


class Picker(QWidget):
    """picked(couleur) une fois ; chaîne vide si annulé."""
    picked = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self.overlays = []

    def start(self):
        self.overlays = [_Overlay(self, s) for s in QGuiApplication.screens()]
        for o in self.overlays:
            o.show()
            o.raise_()
        under = QGuiApplication.screenAt(QCursor.pos())
        for o in self.overlays:
            if under and o.geometry() == under.geometry():
                o.activateWindow()
                o.setFocus()

    def finish(self, color):
        for o in self.overlays:
            o.close()
            o.deleteLater()
        self.overlays = []
        self.picked.emit(color)

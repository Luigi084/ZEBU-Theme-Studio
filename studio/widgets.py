"""Éléments de l'interface : réglage d'une couleur, ligne de contrôle."""
from PyQt6.QtCore import QRectF, QRegularExpression, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QRegularExpressionValidator
from PyQt6.QtWidgets import (QColorDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSizePolicy, QToolButton,
                             QVBoxLayout, QWidget)

from .i18n import tr
from .picker import Picker

HEX = QRegularExpression(r"#?[0-9a-fA-F]{0,6}")


def pipette_icon(color="#d8d8d8", size=20):
    """Icône dessinée ici : pas de thème d'icônes sous Windows."""
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size * 2 / 24, size * 2 / 24)
    p.setPen(QPen(QColor(color), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    body = QPainterPath()
    body.moveTo(13.5, 6.5)
    body.lineTo(4.5, 15.5)
    body.lineTo(4, 20)
    body.lineTo(8.5, 19.5)
    body.lineTo(17.5, 10.5)
    p.drawPath(body)
    p.setBrush(QColor(color))
    bulb = QPainterPath()
    bulb.moveTo(12, 5)
    bulb.lineTo(14.8, 2.2)
    bulb.cubicTo(16.2, 0.8, 23.2, 7.8, 21.8, 9.2)
    bulb.lineTo(19, 12)
    bulb.closeSubpath()
    p.drawPath(bulb)
    p.end()
    pm.setDevicePixelRatio(2)
    return QIcon(pm)


class Swatch(QPushButton):
    """Grand aplat de la couleur ; un clic ouvre le sélecteur."""

    def __init__(self, height=52):
        super().__init__()
        self.color = QColor("#000000")
        self.setFixedHeight(height)
        self.setMinimumWidth(64)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_color(self, c):
        self.color = QColor(c)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor(255, 255, 255, 60 if not self.underMouse() else 140), 1))
        p.setBrush(self.color)
        p.drawRoundedRect(r, 6, 6)
        if self.hasFocus():
            p.setPen(QPen(QColor("#9a9a9a"), 1.5, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(3, 3, -3, -3), 4, 4)

    def sizeHint(self):
        return QSize(160, self.height())


class IssueLine(QWidget):
    """« texte sur fond : contraste 3,5, il faut 7 » + bouton Corriger (+ un second, facultatif)."""
    fix = pyqtSignal()
    alt = pyqtSignal()

    def __init__(self, text, can_fix=True, severity="warn", alt_label="", fix_label=""):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(3)
        lay = QHBoxLayout()
        lay.setSpacing(8)
        outer.addLayout(lay)
        dot = QLabel("●")
        dot.setObjectName("dot_" + severity)
        dot.setAlignment(Qt.AlignmentFlag.AlignTop)
        lab = QLabel(text)
        lab.setWordWrap(True)
        lab.setObjectName("issue")
        lay.addWidget(dot)
        lay.addWidget(lab, 1)
        buttons = []
        if can_fix:
            b = QPushButton(fix_label or tr("Fix"))
            b.setObjectName("small")
            b.clicked.connect(self.fix)
            buttons.append(b)
        if alt_label:
            b = QPushButton(alt_label)
            b.setObjectName("small")
            b.clicked.connect(self.alt)
            buttons.append(b)
        if len(buttons) == 1 and not alt_label and not fix_label:
            lay.addWidget(buttons[0], 0, Qt.AlignmentFlag.AlignTop)      # « Corriger » seul : sur la même ligne
        elif buttons:
            row = QHBoxLayout()                                           # boutons plus longs : en dessous
            row.setContentsMargins(18, 0, 0, 2)
            row.addStretch(1)
            for b in buttons:
                row.addWidget(b)
            outer.addLayout(row)


class ColorRow(QWidget):
    """Une couleur : titre, aplat, champ #rrggbb, pipette, et ses contrôles en dessous.

    changed(couleur) à chaque modification, y compris pendant qu'on fait glisser dans le sélecteur."""
    changed = pyqtSignal(str)

    def __init__(self, title, hint, color):
        super().__init__()
        self.color = color
        self._dialog = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        head = QHBoxLayout()
        head.setSpacing(10)
        t = QLabel(title)
        t.setObjectName("rowTitle")
        h = QLabel(hint)
        h.setObjectName("hint")
        h.setWordWrap(True)
        h.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        h.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        head.addWidget(t, 0, Qt.AlignmentFlag.AlignBaseline)
        head.addWidget(h, 1, Qt.AlignmentFlag.AlignBaseline)
        lay.addLayout(head)

        line = QHBoxLayout()
        line.setSpacing(6)
        self.swatch = Swatch()
        self.swatch.setToolTip(tr("Pick the color"))
        self.swatch.clicked.connect(self._open_dialog)
        self.edit = QLineEdit()
        self.edit.setObjectName("hex")
        self.edit.setValidator(QRegularExpressionValidator(HEX))
        self.edit.setFixedWidth(92)
        self.edit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.edit.textEdited.connect(self._typed)
        self.edit.editingFinished.connect(lambda: self.edit.setText(self.color))
        self.pip = QToolButton()
        self.pip.setIcon(pipette_icon())
        self.pip.setIconSize(QSize(20, 20))
        self.pip.setFixedSize(52, 52)
        self.pip.setToolTip(tr("Eyedropper: pick a color on the screen"))
        self.pip.clicked.connect(self._pipette)
        line.addWidget(self.swatch, 1)
        col = QVBoxLayout()
        col.addStretch(1)
        col.addWidget(self.edit)
        col.addStretch(1)
        line.addLayout(col)
        line.addWidget(self.pip)
        lay.addLayout(line)

        self.issues = QVBoxLayout()
        self.issues.setSpacing(4)
        lay.addLayout(self.issues)
        self.extra = QVBoxLayout()           # place pour un bloc propre à ce réglage
        lay.addLayout(self.extra)
        self.set_color(color)

    # ------------------------------------------------------------------
    def set_color(self, c, emit=False):
        c = c.lower()
        self.color = c
        self.swatch.set_color(c)
        if self.edit.text().lower().lstrip("#") != c.lstrip("#") or not self.edit.hasFocus():
            self.edit.setText(c)
        if emit:
            self.changed.emit(c)

    def _typed(self, s):
        s = s.strip()
        if not s.startswith("#"):
            s = "#" + s
        if len(s) == 7:
            self.color = s.lower()
            self.swatch.set_color(self.color)
            self.changed.emit(self.color)

    def _open_dialog(self):
        start = self.color
        d = QColorDialog(QColor(start), self)
        d.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog, True)
        d.setWindowTitle(tr("Pick the color"))
        d.currentColorChanged.connect(lambda c: self.set_color(c.name(), emit=True))
        self._dialog = d
        if d.exec() != QColorDialog.DialogCode.Accepted:
            self.set_color(start, emit=True)
        else:
            self.set_color(d.selectedColor().name(), emit=True)
        self._dialog = None

    def _pipette(self):
        self._picker = Picker()
        self._picker.picked.connect(lambda c: c and self.set_color(c, emit=True))
        self._picker.start()

    def set_issues(self, lines):
        """lines : liste de QWidget (IssueLine)."""
        while self.issues.count():
            w = self.issues.takeAt(0).widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        for w in lines:
            self.issues.addWidget(w)

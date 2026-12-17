"""Section « Fond » : uni, carbone (dessiné par ZEBU Screen), texture générée ou image.

Une texture ou une image devient le fichier background.jpg du thème. Elle est préparée dans un fil à part :
d'abord en petit (aperçu immédiat), puis en taille réelle dès qu'on s'arrête de régler.
"""
import hashlib
import os
import re
import tempfile
import threading

from PyQt6.QtCore import QObject, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QIcon, QImage, QPixmap
from PyQt6.QtWidgets import (QButtonGroup, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                             QSlider, QToolButton, QVBoxLayout, QWidget)

from . import paths, textures
from .native import Native
from .i18n import tr

MODES = (("plain", "Plain"), ("carbon", "Carbon"), ("texture", "Texture"), ("image", "Image"))
READ = re.compile(r"« (\w+) » se lit mal sur l'image : contraste ([\d.]+), il faut au moins ([\d.]+)")


def workdir():
    d = os.path.join(paths.config_dir(), "travail")
    os.makedirs(d, exist_ok=True)
    return d


class _Worker(QObject):
    """Prépare l'image dans un fil à part ; seule la dernière demande compte."""
    done = pyqtSignal(int, str, bool)          # numéro de demande, fichier, taille réelle
    failed = pyqtSignal(int, str)

    def __init__(self):
        super().__init__()
        self._cache = {}
        self._lock = threading.Lock()
        self.serial = 0

    def request(self, spec, full, image=None):
        """image : motif déjà dessiné (natif) ; sinon la texture ou l'image est préparée ici."""
        self.serial += 1
        threading.Thread(target=self._run, args=(self.serial, dict(spec), full, image), daemon=True).start()
        return self.serial

    def base(self, spec, n):
        key = (spec["mode"], spec.get("kind"), spec.get("bg"), round(spec.get("relief", 0), 3),
               round(spec.get("scale", 1), 3), spec.get("path"), n)
        with self._lock:
            if key in self._cache:
                return self._cache[key]
        if spec["mode"] == "texture":
            im = textures.base(spec["kind"], spec["bg"], spec["relief"], spec["scale"], n)
        else:
            im = textures.fit_image(spec["path"])
            if n < textures.SIZE:
                k = n / max(im.size)
                im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))))
        with self._lock:
            if len(self._cache) > 8:
                self._cache.clear()
            self._cache[key] = im
        return im

    def _run(self, serial, spec, full, image):
        try:
            n = textures.SIZE if full else textures.SIZE // 2
            im = image if image is not None else textures.finish(self.base(spec, n), spec["light"], spec["blur"])
            if serial != self.serial:
                return
            data = textures.encode(im)
            name = "apercu-" + hashlib.sha1(data).hexdigest()[:12] + ".jpg"   # nom changeant : pas de cache QML
            path = os.path.join(workdir(), name)
            if not os.path.exists(path):
                with open(path, "wb") as f:
                    f.write(data)
            self.done.emit(serial, path, full)
        except Exception as e:
            self.failed.emit(serial, str(e))


def _slider(lo, hi, value):
    s = QSlider(Qt.Orientation.Horizontal)
    s.setRange(lo, hi)
    s.setValue(value)
    return s


class BackgroundPanel(QWidget):
    """changed() quand le fond change. file : image prête (aperçu), ou chaîne vide."""
    changed = pyqtSignal()
    status = pyqtSignal(str)

    def __init__(self, bg):
        super().__init__()
        self.bg, self.mode, self.kind = bg, "plain", "brushed"
        self.path, self.file, self.full = "", "", False
        for f in os.listdir(workdir()):                       # restes d'une session précédente
            if f.startswith("apercu-"):
                try:
                    os.remove(os.path.join(workdir(), f))
                except OSError:
                    pass
        self.native = Native()                                 # motifs que ZEBU Screen dessine lui-même
        self.worker = _Worker()
        self.worker.done.connect(self._done)
        self.worker.failed.connect(lambda _, e: self.status.emit(e))
        self.idle = QTimer(self)                               # taille réelle quand on s'arrête
        self.idle.setSingleShot(True)
        self.idle.setInterval(350)
        self.idle.timeout.connect(lambda: self._render(True))

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(4)
        self.group = QButtonGroup(self)
        for key, label in MODES:
            b = QPushButton(tr(label))
            b.setCheckable(True)
            b.setObjectName("seg")
            b.setChecked(key == self.mode)
            b.clicked.connect(lambda _, k=key: self.set_mode(k))
            self.group.addButton(b)
            row.addWidget(b)
        lay.addLayout(row)
        self.carbon_hint = QLabel(tr("Drawn by ZEBU Screen itself."))
        self.carbon_hint.setWordWrap(True)
        self.carbon_hint.setObjectName("hint")
        lay.addWidget(self.carbon_hint)

        # --- textures
        self.tex_box = QWidget()
        grid = QGridLayout(self.tex_box)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(6)
        self.tex_buttons = {}
        tg = QButtonGroup(self)
        for i, k in enumerate(textures.KINDS):
            b = QToolButton()
            b.setObjectName("tex")
            b.setCheckable(True)
            b.setChecked(k == self.kind)
            b.setText(tr(textures.LABELS[k]))
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            b.setIconSize(QSize(72, 48))
            b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            b.clicked.connect(lambda _, k=k: self.set_kind(k))
            tg.addButton(b)
            self.tex_buttons[k] = b
            grid.addWidget(b, i // 3, i % 3)
        lay.addWidget(self.tex_box)
        self.native_hint = QLabel(tr("Drawn by ZEBU Screen 1.11 and later; older versions show the same picture."))
        self.native_hint.setObjectName("hint")
        self.native_hint.setWordWrap(True)
        lay.addWidget(self.native_hint)

        # --- image
        self.img_box = QWidget()
        il = QHBoxLayout(self.img_box)
        il.setContentsMargins(0, 0, 0, 0)
        pick = QPushButton(tr("Choose an image…"))
        pick.clicked.connect(self._pick)
        self.img_name = QLabel()
        self.img_name.setObjectName("hint")
        il.addWidget(pick)
        il.addWidget(self.img_name, 1)
        lay.addWidget(self.img_box)

        # --- réglages
        self.sliders = {}
        self.adjust = QWidget()
        al = QGridLayout(self.adjust)
        al.setContentsMargins(0, 2, 0, 0)
        al.setHorizontalSpacing(10)
        al.setVerticalSpacing(4)
        for i, (key, label, lo, hi, val) in enumerate((("relief", "Relief", 0, 100, 50), ("scale", "Pattern size", 50, 200, 100),
                                                       ("light", "Brightness", -80, 80, 0), ("blur", "Blur", 0, 100, 0))):
            t = QLabel(tr(label))
            t.setObjectName("hint")
            s = _slider(lo, hi, val)
            s.valueChanged.connect(self._moved)
            s.sliderReleased.connect(lambda: self._render(True))
            self.sliders[key] = (t, s)
            al.addWidget(t, i, 0)
            al.addWidget(s, i, 1)
        lay.addWidget(self.adjust)

        self.issues = QVBoxLayout()
        self.issues.setSpacing(4)
        lay.addLayout(self.issues)
        self._update_visibility()

    # ------------------------------------------------------------------ état
    def spec(self):
        v = {k: s.value() for k, (_, s) in self.sliders.items()}
        return {"mode": self.mode, "kind": self.kind, "bg": self.bg, "path": self.path,
                "relief": v["relief"] / 100, "scale": v["scale"] / 100, "light": v["light"] / 100, "blur": v["blur"] / 100}

    def uses_image(self):
        return self.mode in ("texture", "image")

    def is_native(self):
        return self.mode == "texture" and self.kind in self.native.kinds

    def raw_part(self):
        """Clés de theme.json qui viennent du fond. Un motif natif garde son image, pour les anciennes versions."""
        if self.mode == "carbon":
            return {"background": "carbon"}
        out = {}
        if self.is_native():
            v = self.spec()
            out["pattern"] = self.kind
            if round(v["relief"] * 100) != 50:
                out["pattern_relief"] = round(v["relief"] * 100)
            if round(v["scale"] * 100) != 100:
                out["pattern_scale"] = round(v["scale"] * 100)
        if self.uses_image() and self.file:
            out["background_image"] = "background.jpg"
        return out

    def set_mode(self, mode):
        self.mode = mode
        for b, (key, _) in zip(self.group.buttons(), MODES):
            b.setChecked(key == mode)
        if mode == "image" and not self.path:
            self._pick()
            if not self.path:
                return
        self.file = ""
        self._update_visibility()
        if self.uses_image():
            self._render(False)
        self.changed.emit()

    def set_kind(self, kind):
        self.kind = kind
        for k, b in self.tex_buttons.items():
            b.setChecked(k == kind)
        self._update_visibility()
        self._render(False)

    def set_bg(self, bg):
        """La texture prend la couleur de fond : à refaire quand elle change."""
        if bg == self.bg:
            return
        self.bg = bg
        if self.mode == "texture":
            self._render(False)
        self._thumbs_later()

    def set_light(self, light):
        s = self.sliders["light"][1]
        s.blockSignals(True)
        s.setValue(round(light * 100))
        s.blockSignals(False)
        self._render(True)

    def _update_visibility(self):
        self.carbon_hint.setVisible(self.mode == "carbon")
        self.tex_box.setVisible(self.mode == "texture")
        self.img_box.setVisible(self.mode == "image")
        self.adjust.setVisible(self.uses_image())
        self.native_hint.setVisible(self.is_native())
        for key in ("relief", "scale"):
            for w in self.sliders[key]:
                w.setVisible(self.mode == "texture")
        for key in ("light", "blur"):                  # ZEBU Screen dessine le motif tel quel : ni luminosité ni flou
            for w in self.sliders[key]:
                w.setVisible(not self.is_native())
        if self.mode == "texture":
            self._thumbs_later()

    # ------------------------------------------------------------------ rendu
    def _moved(self):
        self._render(False)

    def _render(self, full):
        if not self.uses_image() or (self.mode == "image" and not self.path):
            return
        self.full = False
        image = None
        if self.is_native():
            v = self.spec()
            n = textures.SIZE if full else textures.SIZE // 2
            image = self.native.render(self.kind, self.bg, v["relief"], v["scale"], n)
        self._serial = self.worker.request(self.spec(), full, image)
        if not full:
            self.idle.start()

    def _done(self, serial, path, full):
        if serial != self.worker.serial:
            return
        old, self.file, self.full = self.file, path, full
        if old and old != path and os.path.basename(old).startswith("apercu-"):
            QTimer.singleShot(3000, lambda: os.path.exists(old) and old != self.file and os.remove(old))
        self.changed.emit()

    def _thumbs_later(self):
        if not hasattr(self, "_thumb_timer"):
            self._thumb_timer = QTimer(self)
            self._thumb_timer.setSingleShot(True)
            self._thumb_timer.setInterval(400)
            self._thumb_timer.timeout.connect(self._thumbs)
        self._thumb_timer.start()

    def _thumbs(self):
        if self.mode != "texture":
            return
        for k, b in self.tex_buttons.items():
            if k in self.native.kinds:
                im = self.native.render(k, self.bg, 0.5, 1.0, 320)
            else:
                im = textures.base(k, self.bg, 0.5, 1.0, 320)
            im = im.resize((144, 96), box=(0, 0, 320, 213))
            q = QImage(im.tobytes(), im.width, im.height, im.width * 3, QImage.Format.Format_RGB888).copy()
            pm = QPixmap.fromImage(q)
            pm.setDevicePixelRatio(2)
            b.setIcon(QIcon(pm))

    def _pick(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Choose an image…"), os.path.expanduser("~"),
                                              tr("Images") + " (*.jpg *.jpeg *.png *.webp *.bmp)")
        if not path:
            return
        try:
            textures.fit_image(path)
        except Exception as e:
            self.status.emit(tr("Unreadable image: %1", e))
            return
        self.path = path
        self.img_name.setText(os.path.basename(path))
        if self.mode == "image":
            self.file = ""
            self._render(False)

    # ------------------------------------------------------------------ lisibilité
    def shutdown(self):
        self.native.close()

    def make_readable(self, catalog, theme):
        """Cherche la luminosité la plus proche de l'actuelle qui rend le texte lisible sur l'image
        (calcul de tools/themes.py, image_info). Renvoie True si trouvé."""
        if not catalog.mod or not self.uses_image():
            return False
        spec = self.spec()
        tmp = os.path.join(tempfile.gettempdir(), "zebu-studio-lisible.jpg")
        if self.is_native():                                   # motif natif : seul le relief se règle
            for i in range(round(spec["relief"] * 100), -1, -5):
                self.native.render(self.kind, self.bg, i / 100, spec["scale"], 320).save(tmp, "JPEG", quality=90)
                _, _, errors = catalog.mod.image_info(tmp, theme)
                if not any(READ.search(e) for e in errors):
                    s = self.sliders["relief"][1]
                    s.blockSignals(True)
                    s.setValue(i)
                    s.blockSignals(False)
                    self._render(True)
                    return True
            return False
        small = self.worker.base(spec, textures.SIZE // 4)
        start = spec["light"]
        direction = -1 if theme.get("dark") else 1               # texte clair : assombrir le fond
        for blur in (spec["blur"], max(spec["blur"], 0.25)):
            for i in range(0, 41):
                light = max(-0.9, min(0.9, start + direction * i * 0.02))
                textures.finish(small, light, blur).save(tmp, "JPEG", quality=90)
                _, _, errors = catalog.mod.image_info(tmp, theme)
                if not any(READ.search(e) for e in errors):
                    self.sliders["blur"][1].blockSignals(True)
                    self.sliders["blur"][1].setValue(round(blur * 100))
                    self.sliders["blur"][1].blockSignals(False)
                    self.set_light(light)
                    return True
        return False

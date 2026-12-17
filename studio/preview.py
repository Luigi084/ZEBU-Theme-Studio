"""L'aperçu : le vrai ZEBU Screen, intégré à la fenêtre et relié à une fausse imprimante."""
import os
import socket
import tempfile
import time

from PyQt6.QtCore import QObject, QProcess, QProcessEnvironment, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from . import paths
from .i18n import tr

paths.setup()
from zscreen import i18n as zi18n  # noqa: E402
from zscreen.app import PAGES, create_screen  # noqa: E402
from zscreen.config import Config  # noqa: E402

SIZES = [(800, 480), (1024, 600), (480, 320), (480, 800), (1920, 480)]
STATES = [("standby", "Ready"), ("printing", "Printing"), ("paused", "Paused"), ("shutdown", "Emergency stop")]


def free_port():
    """Un port libre, ainsi que port + 100 (caméra de la fausse imprimante)."""
    for _ in range(50):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        if port + 100 > 65535:
            continue
        try:
            with socket.socket() as s:
                s.bind(("127.0.0.1", port + 100))
            return port
        except OSError:
            continue
    raise OSError("aucun port libre")


class Simulator(QObject):
    """Une fausse imprimante (tools/sim_moonraker.py) dans un processus à part."""
    ready = pyqtSignal()
    failed = pyqtSignal(str)

    def __init__(self, state, parent=None):
        super().__init__(parent)
        self.state, self.port, self.ok = state, free_port(), False
        cmd = paths.sim_command(self.port, state)
        self.proc = QProcess(self)
        self.proc.setProgram(cmd[0])
        self.proc.setArguments(cmd[1:])
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUNBUFFERED", "1")
        env.insert("PYTHONIOENCODING", "utf-8")
        self.proc.setProcessEnvironment(env)
        self.proc.setStandardOutputFile(QProcess.nullDevice())
        self._err = b""                                          # fin du journal d'erreurs, lu au fil de l'eau
        self.proc.readyReadStandardError.connect(
            lambda: setattr(self, "_err", (self._err + bytes(self.proc.readAllStandardError()))[-2000:]))
        self.proc.finished.connect(self._ended)
        self.proc.errorOccurred.connect(lambda e: self.ok or self.failed.emit(str(e)))
        self.proc.start()
        # prête quand son port répond (pas de sortie standard dans un exe sans console)
        self._poll = QTimer(self)
        self._poll.setInterval(100)
        self._poll.timeout.connect(self._try)
        self._poll.start()
        self._t0 = time.monotonic()

    def _try(self):
        try:
            with socket.create_connection(("127.0.0.1", self.port), timeout=0.05):
                pass
        except OSError:
            if time.monotonic() - self._t0 > 30:
                self._poll.stop()
                self.failed.emit("timeout")
            return
        self._poll.stop()
        self.ok = True
        self.ready.emit()

    def _ended(self, *_):
        self._poll.stop()
        if not self.ok:
            err = (self._err + bytes(self.proc.readAllStandardError())).decode("utf-8", "replace").strip().splitlines()
            self.failed.emit(err[-1] if err else "?")

    def stop(self):
        if self.proc.state() != QProcess.ProcessState.NotRunning:
            self._poll.stop()
            self.proc.finished.disconnect()
            self.proc.kill()
            self.proc.waitForFinished(2000)


class Preview(QWidget):
    """Barre (page, taille, état) + écran. show_theme(brut, dossier) → (erreurs, avertissements)."""
    status = pyqtSignal(str)

    def __init__(self, lang, parent=None):
        super().__init__(parent)
        zi18n.use(lang)
        self.sim = Simulator("printing", self)
        self.cfg = Config(os.path.join(tempfile.gettempdir(), "zebu-studio-apercu-inexistant.json"))
        self.cfg.set = lambda k, v: self.cfg.data.__setitem__(k, v)     # ne rien écrire sur le disque
        self.cfg.data.update(language=lang, standby_min=0, auto_update=False, hide_cursor=False,
                             printers=[{"name": tr("Preview"), "host": "127.0.0.1", "port": self.sim.port}])
        self.cfg.user = {}
        self.scr = create_screen(self.cfg)                  # à garder aussi longtemps que la vue
        self.sim.ready.connect(lambda: self.scr.ui.setPrinter(0))
        self.sim.failed.connect(lambda e: self.status.emit(tr("The simulated printer did not start: %1", e)))

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.page = QComboBox()
        for key in self.cfg.data["pages"]:
            if isinstance(key, str) and key in PAGES:
                self.page.addItem(zi18n.tr(PAGES[key][0]))
        self.size = QComboBox()
        for w, h in SIZES:
            self.size.addItem(f"{w} × {h}" + (f"  ({tr('portrait')})" if h > w else ""))
        self.state = QComboBox()
        for _, label in STATES:
            self.state.addItem(tr(label))
        self.state.setCurrentIndex(1)
        for label, box in ((tr("Page"), self.page), (tr("Size"), self.size), (tr("State"), self.state)):
            t = QLabel(label)
            t.setObjectName("barLabel")
            bar.addWidget(t)
            bar.addWidget(box)
            bar.addSpacing(10)
        bar.addStretch(1)
        lay.addLayout(bar)

        self.box = QWidget.createWindowContainer(self.scr.view)
        self.box.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        holder = QWidget()
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.addWidget(self.box, 0, Qt.AlignmentFlag.AlignCenter)
        area = QScrollArea()
        area.setObjectName("screenArea")
        area.setWidget(holder)
        area.setWidgetResizable(True)
        area.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(area, 1)
        self.set_size(0)

        self.page.currentIndexChanged.connect(self.set_page)
        self.size.currentIndexChanged.connect(self.set_size)
        self.state.currentIndexChanged.connect(lambda i: self.set_state(STATES[i][0]))
        # la page change aussi quand on touche l'écran de l'aperçu : suivre
        self._follow = QTimer(self)
        self._follow.setInterval(250)
        self._follow.timeout.connect(self._sync_page)
        self._follow.start()

    # ------------------------------------------------------------------
    def _root(self):
        r = self.scr.view.rootObject()
        kids = r.childItems() if r else []
        return kids[0] if kids else None

    def set_page(self, n):
        r = self._root()
        if r is not None and r.property("page") != n:
            r.setProperty("settingsPage", "")
            r.setProperty("page", n)

    def _sync_page(self):
        r = self._root()
        if r is not None:
            n = r.property("page")
            if isinstance(n, int) and n != self.page.currentIndex():
                self.page.blockSignals(True)
                self.page.setCurrentIndex(n)
                self.page.blockSignals(False)

    def set_size(self, i):
        w, h = SIZES[i]
        self.box.setFixedSize(w, h)

    def set_state(self, state):
        """La fausse imprimante ne change pas d'état sur commande : en relancer une autre, puis s'y relier."""
        if self.sim and self.sim.state == state:
            return
        new = Simulator(state, self)
        self.sim = new

        def go():
            if self.sim is not new:
                return
            self.cfg.data["printers"] = [dict(self.cfg.data["printers"][0], port=new.port)]
            self.scr.ui.setPrinter(0)
            for s in self.findChildren(Simulator):        # l'ancienne, et celles lancées entre-temps
                if s is not new:
                    s.stop()
                    s.deleteLater()
        new.ready.connect(go)
        new.failed.connect(lambda e: self.status.emit(tr("The simulated printer did not start: %1", e)))

    def show_theme(self, raw, folder=""):
        return self.scr.ui.showTheme(raw, folder)

    def shutdown(self):
        """La vue doit disparaître avant les objets qu'elle affiche ; puis arrêter les fausses imprimantes."""
        self._follow.stop()
        try:
            self.scr.camera._stop()
        except Exception:
            pass
        self.box.setParent(None)
        self.box.deleteLater()
        self.scr.view.setSource(type(self.scr.view.source())())     # décharge le QML
        for s in self.findChildren(Simulator):
            s.stop()

"""Fenêtre « Publier » : vérifie, montre ce qui part, connecte à GitHub, envoie, puis suit la proposition."""
import json
import os
import threading
import time

from PyQt6.QtCore import QObject, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QFont, QGuiApplication, QPixmap
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QStackedWidget, QVBoxLayout,
                             QWidget)

from . import github, paths, rules
from .i18n import tr

STATES = {"checking": "Automatic check in progress", "approval": "Waiting for the check to be allowed to run",
          "waiting": "Check passed: waiting for approval", "failed": "To be fixed", "accepted": "Accepted: in the catalog",
          "closed": "Closed without being accepted"}
STEPS = {"fork": "Copying the themes repository to your account…", "base": "Reading the catalog…",
         "upload": "Sending the files…", "branch": "Creating the branch…", "pull": "Opening the proposal…"}


# ---------------------------------------------------------------- suivi des propositions (fichier local)

def _store_path():
    return os.path.join(paths.config_dir(), "publications.json")


def records():
    try:
        with open(_store_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def remember(tid, rec):
    data = records()
    data[tid] = dict(data.get(tid, {}), **rec)
    os.makedirs(paths.config_dir(), exist_ok=True)
    tmp = _store_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _store_path())


# ---------------------------------------------------------------- travail en arrière-plan

class Task(QObject):
    done = pyqtSignal(object)
    failed = pyqtSignal(object)
    step = pyqtSignal(str)

    def run(self, fn, *args):
        def go():
            try:
                self.done.emit(fn(*args))
            except Exception as e:                   # noqa: BLE001 — tout échec réseau doit arriver à l'écran
                self.failed.emit(e)
        threading.Thread(target=go, daemon=True).start()


def _message(e):
    if isinstance(e, github.GitHubError):
        if e.status in (401, 403) and "rate limit" not in str(e).lower():
            return tr("GitHub refused the access (expired or withdrawn connection). Sign in again.")
        return tr("GitHub answered: %1", str(e))
    return tr("No connection to GitHub (%1).", e)


# ---------------------------------------------------------------- fenêtre

class PublishDialog(QDialog):
    """theme : le dict écrit dans theme.json (sans « version ») ; image : chemin de background.jpg ou ""."""

    def __init__(self, parent, theme, tid, image, session):
        super().__init__(parent)
        self.setWindowTitle(tr("Publish to the catalog"))
        self.setMinimumSize(620, 520)
        self.theme, self.tid, self.image, self.session = dict(theme), tid, image, session
        self.task = Task(self)
        self.files = {}
        lay = QVBoxLayout(self)
        self.pages = QStackedWidget()
        lay.addWidget(self.pages, 1)
        self.buttons = QHBoxLayout()
        lay.addLayout(self.buttons)
        self.cancel = QPushButton(tr("Cancel"))
        self.cancel.clicked.connect(self.reject)
        self.go = QPushButton()
        self.go.setDefault(True)
        self.buttons.addStretch(1)
        self.buttons.addWidget(self.cancel)
        self.buttons.addWidget(self.go)
        self._wait(tr("Checking the catalog…"))
        self.task.done.connect(self._prepared)
        self.task.failed.connect(self._failed)
        self.task.run(github.fetch_index)

    # ---------------------------------------------------------------- pages
    def _page(self, *widgets):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 4, 4, 4)
        v.setSpacing(10)
        for x in widgets:
            v.addWidget(x) if not isinstance(x, int) else v.addStretch(x)
        self.pages.addWidget(w)
        self.pages.setCurrentWidget(w)
        return w

    @staticmethod
    def _label(text, name="", wrap=True):
        lab = QLabel(text)
        lab.setWordWrap(wrap)
        if "<a " in text:
            lab.setTextFormat(Qt.TextFormat.RichText)
            lab.setOpenExternalLinks(True)
        else:
            lab.setTextFormat(Qt.TextFormat.PlainText)
        if name:
            lab.setObjectName(name)
        return lab

    def _wait(self, text):
        self._page(self._label(text, "badge"), 1)
        self.go.hide()

    def _stop(self, text):
        self._page(self._label(text), 1)
        self.go.hide()
        self.cancel.setText(tr("Close"))

    def _failed(self, e):
        self._stop(_message(e))

    # ---------------------------------------------------------------- 1. vérifier et montrer
    def _prepared(self, index):
        self.task.done.disconnect()
        mine = records().get(self.tid)
        row = index.get(self.tid)
        name = self.theme["name"].strip().lower()
        other = next((r for r in index.values() if r["id"] != self.tid and r["theme"].get("name", "").strip().lower() == name), None)
        if other:
            return self._stop(tr("The name “%1” is already used in the catalog by another theme (%2). Choose another name.",
                                 self.theme["name"], other["id"]))
        if row and not mine and str(row.get("author", "")).strip().lower() != str(self.theme.get("author", "")).strip().lower():
            return self._stop(tr("The identifier “%1” is already taken in the catalog by a theme of %2. Change the name "
                                 "of your theme: it gives a new identifier.", self.tid, row.get("author", "?")))
        if row:                                    # déjà au catalogue : une modification publiée prend +1
            version = int(row.get("version", 1)) + 1
        elif mine:                                 # proposé mais pas encore accepté : la proposition est mise à jour
            version = int(mine.get("version", 1))
        else:
            version = 1
        self.theme["version"] = version
        self.files = {"theme.json": rules.to_json(self.theme).encode("utf-8")}
        if self.image:
            with open(self.image, "rb") as f:
                self.files["background.jpg"] = f.read()
        errors = rules.Catalog().check(self.theme, self.tid,
                                       [("background.jpg", self.image)] if self.image else [])
        if errors:
            return self._stop(tr("The catalog would refuse this theme:") + "\n\n• " + "\n• ".join(errors))
        self.update_of = row
        self._summary()

    def _summary(self):
        what = tr("Update of “%1” (version %2)", self.theme["name"], self.theme["version"]) if self.update_of else \
            tr("New theme “%1”", self.theme["name"])
        head = self._label(what, "badge")
        dest = self._label(tr("Destination: proposal to %1, folder themes/%2. Luigi checks and accepts it; nothing is "
                              "written directly to the catalog.", f"{github.OWNER}/{github.REPO}", self.tid))
        files = self._label(tr("Files sent:") + "  " + ", ".join(
            f"{n} ({len(b) // 1024 + 1} {tr('KB')})" for n, b in self.files.items()))
        text = QPlainTextEdit(self.files["theme.json"].decode("utf-8"))
        text.setReadOnly(True)
        text.setFont(QFont("monospace"))
        widgets = [head, dest, files, text]
        if self.image:
            pic = QLabel()
            pm = QPixmap(self.image)
            pic.setPixmap(pm.scaled(220, 140, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            widgets.append(pic)
        self._page(*widgets)
        if not github.CLIENT_ID:
            # pas d'application GitHub configurée : seule la publication sans compte est possible (sans image)
            if self.image:
                return self._stop(tr("Publishing with a background picture needs the GitHub connection, which is not "
                                     "configured in this build of the Studio."))
            self.go.setText(tr("Open GitHub"))
            self.go.show()
            self.go.clicked.connect(self._without_account)
            return
        self.go.setText(tr("Publish"))
        self.go.show()
        self.go.clicked.connect(self._confirmed)

    def _without_account(self):
        content = self.files["theme.json"].decode("utf-8")
        if self.update_of:
            QGuiApplication.clipboard().setText(content)
            QDesktopServices.openUrl(QUrl(github.edit_file_url(self.tid)))
            msg = tr("GitHub opens the file: replace its content (already copied, Ctrl+V), then “Propose changes”.")
        else:
            QDesktopServices.openUrl(QUrl(github.new_file_url(self.tid, content)))
            msg = tr("GitHub opens with the file filled in: click “Propose new file”, then “Create pull request”.")
        self._stop(msg)

    # ---------------------------------------------------------------- 2. se connecter
    def _confirmed(self):
        self.go.clicked.disconnect()
        if self.session.token:
            return self._send()
        self._wait(tr("Connecting to GitHub…"))
        self.task = Task(self)
        self.task.done.connect(self._code)
        self.task.failed.connect(self._failed)
        self.task.run(github.device_start)

    def _code(self, d):
        self.device = d
        code = self._label(d["user_code"], "code", False)
        code.setAlignment(Qt.AlignmentFlag.AlignCenter)
        f = code.font()
        f.setPointSize(26)
        f.setBold(True)
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 4)
        code.setFont(f)
        code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.code_state = self._label(tr("The code is already copied: paste it on the page (Ctrl+V).") + "\n" +
                                      tr("Waiting for your approval on GitHub…"), "hint")
        self.code_state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._page(self._label(tr("Sign in to GitHub: open the page, type this code, then allow “ZEBU Theme Studio”. "
                                  "The Studio only asks for the right to propose changes to public repositories.")),
                   code, self.code_state, 1)
        QGuiApplication.clipboard().setText(d["user_code"])
        self.go.setText(tr("Open github.com/login/device"))
        self.go.show()
        self.go.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(d.get("verification_uri") or f"{github.WEB}/login/device")))
        self.go.clicked.connect(lambda: QGuiApplication.clipboard().setText(d["user_code"]))
        self._interval = max(1, int(d.get("interval", 5)))           # GitHub donne 5 s
        self._deadline = time.monotonic() + int(d.get("expires_in", 900))
        self.poll = Task(self)
        self.poll.done.connect(self._polled)
        self.poll.failed.connect(self._failed)
        QTimer.singleShot(self._interval * 1000, self._poll)

    def _poll(self):
        if not self.isVisible():
            return
        if time.monotonic() > self._deadline:
            return self._stop(tr("The code expired. Try again."))
        self.poll.run(github.device_poll, self.device["device_code"])

    def _polled(self, result):
        token, state = result
        if token:
            self.session.set_token(token)
            self.go.clicked.disconnect()
            return self._send()
        if state == "slow_down":
            self._interval += 5
        QTimer.singleShot(self._interval * 1000, self._poll)

    # ---------------------------------------------------------------- 3. envoyer
    def _send(self):
        self.progress = self._label("", "badge")
        self._page(self.progress, 1)
        self.go.hide()
        self.cancel.setEnabled(False)
        # titre lu par Luigi, toujours en français et en anglais
        name, v = self.theme["name"], self.theme["version"]
        title = (f"Mise à jour du thème / Theme update : {name} (version {v})" if self.update_of
                 else f"Nouveau thème / New theme : {name}")
        # le texte de la proposition est lu par Luigi : toujours en français et en anglais
        body = (f"Thème proposé avec ZEBU Theme Studio / Theme proposed with ZEBU Theme Studio.\n\n"
                f"- id : `{self.tid}`\n- version : {self.theme['version']}\n"
                f"- auteur / author : {self.theme.get('author', '')}\n"
                f"- fond / background : {self.theme.get('pattern') or ('image' if self.image else self.theme.get('background', 'plain'))}\n")
        client = github.Client(self.session.token)
        self.task = Task(self)
        self.task.step.connect(lambda s: self.progress.setText(tr(STEPS.get(s, s))))
        self.task.done.connect(self._sent)
        self.task.failed.connect(self._send_failed)
        self.task.run(client.publish, self.tid, self.files, title, body, self.task.step.emit)

    def _send_failed(self, e):
        self.cancel.setEnabled(True)
        if isinstance(e, github.GitHubError) and e.status == 401:
            self.session.set_token("")
        self._failed(e)

    def _sent(self, pr):
        self.cancel.setEnabled(True)
        remember(self.tid, {"number": pr["number"], "url": pr["url"], "version": self.theme["version"],
                            "name": self.theme["name"], "sha": pr["sha"], "accepted": False, "state": "checking"})
        link = f'<a style="color:#a9c7e6" href="{pr["url"]}">{pr["url"]}</a>'
        self._stop(tr("Proposal sent. The catalog checks it automatically, then Luigi accepts it. You can follow it "
                      "in the Catalog section.") + "<br><br>" + link)
        self.sent = pr


class Session(QObject):
    """Jeton GitHub de la session : dans le coffre du système, sinon en mémoire seulement."""
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.token = github.load_token()
        self.stored = bool(self.token)

    def set_token(self, token):
        self.token = token
        if token:
            self.stored = github.save_token(token)
        else:
            github.forget_token()
            self.stored = False
        self.changed.emit()


def refresh_status(token, tids):
    """Interroge GitHub pour chaque proposition suivie. → {id: état}. Sans jeton, l'API publique suffit."""
    client = github.Client(token)
    out = {}
    data = records()
    for tid in tids:
        rec = data.get(tid)
        if not rec:
            continue
        try:
            st = client.status(rec["number"])
        except Exception as e:                       # noqa: BLE001
            st = {"state": "unknown", "detail": str(e), "url": rec.get("url", "")}
        out[tid] = st
        remember(tid, {"state": st["state"], "accepted": st["state"] == "accepted"})
    return out

"""Fenêtre principale : réglages à gauche, aperçu à droite."""
import json
import os
import sys
import time

from PyQt6.QtCore import QProcess, Qt, QTimer, QUrl
from PyQt6.QtGui import QAction, QActionGroup, QDesktopServices
from PyQt6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QProgressDialog, QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit,
                             QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget)

from . import APP_NAME, VERSION, i18n, paths, rules
from .i18n import tr
from .background import READ, BackgroundPanel, workdir
from .preview import Preview
from .publish import STATES as PUB_STATES, PublishDialog, Session, Task, records, refresh_status
from .updater import Updater, install_command, manual_command
from .widgets import ColorRow, IssueLine, Swatch

DEBUG = bool(os.environ.get("ZEBU_STUDIO_DEBUG"))
MAIN = (("bg", "Background", "Screen background"), ("text", "Text", "Text and figures"),
        ("accent", "Accent", "Main button, active choice, progress"))


def starting_colors():
    """Le thème par défaut de ZEBU Screen comme point de départ."""
    try:
        with open(os.path.join(paths.ZEBU, "themes", "atelier.json"), encoding="utf-8") as f:
            t = json.load(f)
        return {k: t[k].lower() for k in ("bg", "text", "accent")}
    except (OSError, ValueError, KeyError):
        return {"bg": "#171c20", "text": "#f0f2ef", "accent": "#4fb3e8"}


def section(title):
    lab = QLabel(title.upper())
    lab.setObjectName("section")
    return lab


def separator():
    f = QFrame()
    f.setObjectName("sep")
    return f


def contrast_text(issue):
    value = int(issue.value * 100) / 100                   # tronqué : 2,99 ne doit pas s'afficher 3,0
    need = i18n.number(issue.minimum, 1).replace(",0", "").replace(".0", "")
    return tr("%1 on %2: contrast %3, needs %4", tr(rules.NAMES[issue.a]).capitalize(), tr(rules.NAMES[issue.b]),
              i18n.number(value, 2), need)


class MainWindow(QMainWindow):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.setWindowTitle(APP_NAME)
        self.raw = {"name": "", "author": settings.value("author", "", str), "version": 1, **starting_colors()}
        self.catalog = rules.Catalog()
        self._pending = False
        self._busy_since = 0.0

        self.session = Session()
        self.preview = Preview(i18n.LANG)
        self.preview.status.connect(self._status)
        self._build()
        self._menus()

        self.throttle = QTimer(self)                         # au plus un aperçu toutes les 100 ms
        self.throttle.setSingleShot(True)
        self.throttle.setInterval(100)
        self.throttle.timeout.connect(self._tick)
        self.slow = QTimer(self)                             # contrôle du catalogue, quand on s'arrête
        self.slow.setSingleShot(True)
        self.slow.setInterval(250)
        self.slow.timeout.connect(self._check_catalog)
        self.changed()
        self.resize(1360, 820)
        self.logout.setEnabled(bool(self.session.token))
        self.session.changed.connect(lambda: self.logout.setEnabled(bool(self.session.token)))
        self._show_proposals({})
        if records():
            QTimer.singleShot(4000, self._refresh_proposals)

        self.updater = Updater(self)
        self.updater.found.connect(self._update_found)
        self.updater.none.connect(lambda: self._manual and QMessageBox.information(
            self, APP_NAME, tr("%1 %2 is up to date.", APP_NAME, VERSION)))
        self.updater.failed.connect(self._update_failed)
        self.updater.progress.connect(self._update_progress)
        self.updater.downloaded.connect(self._update_install)
        self._manual = False
        if self.settings.value("check_updates", True, bool):
            QTimer.singleShot(3000, self._check_updates)

    # ------------------------------------------------------------------ construction
    def _build(self):
        left = QWidget()
        left.setObjectName("leftInner")
        lay = QVBoxLayout(left)
        lay.setContentsMargins(20, 14, 18, 20)
        lay.setSpacing(10)

        lay.addWidget(section(tr("Theme")))
        self.name = self._field(lay, tr("Name"), tr("Theme name, as shown on the screen"), "name")
        self.ident = QLabel()
        self.ident.setObjectName("ident")
        lay.addWidget(self.ident)
        self.name_issues = QVBoxLayout()
        self.name_issues.setSpacing(4)
        lay.addLayout(self.name_issues)
        self.author = self._field(lay, tr("Author"), tr("Your name or nickname"), "author")
        self.author_issues = QVBoxLayout()
        lay.addLayout(self.author_issues)

        lay.addSpacing(6)
        lay.addWidget(separator())
        lay.addWidget(section(tr("Colors")))
        self.rows = {}
        for key, title, hint in MAIN:
            row = ColorRow(tr(title), tr(hint), self.raw[key])
            row.changed.connect(lambda c, k=key: self._set(k, c))
            if key == "bg":
                row.changed.connect(lambda c: self.background.set_bg(c))
            self.rows[key] = row
            lay.addWidget(row)
            lay.addSpacing(6)
        self.status_box = QWidget()                          # couleurs d'état écrites par « Corriger »
        sl = QHBoxLayout(self.status_box)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(6)
        t = QLabel(tr("Status colors"))
        t.setObjectName("hint")
        sl.addWidget(t)
        self.status_swatches = {}
        for k in rules.STATUS:
            s = Swatch(22)
            s.setFixedWidth(30)
            s.setEnabled(False)
            s.setToolTip(tr(rules.NAMES[k]))
            self.status_swatches[k] = s
            sl.addWidget(s)
        sl.addStretch(1)
        auto = QPushButton(tr("Auto"))
        auto.setToolTip(tr("Back to automatic"))
        auto.setObjectName("small")
        auto.clicked.connect(self._status_auto)
        sl.addWidget(auto)
        self.rows["bg"].extra.addWidget(self.status_box)

        lay.addWidget(separator())
        lay.addWidget(section(tr("Pattern and picture")))
        self.background = BackgroundPanel(self.raw["bg"])
        self.background.changed.connect(self.changed)
        self.background.status.connect(self._status)
        lay.addWidget(self.background)

        lay.addWidget(separator())
        lay.addWidget(section(tr("Catalog")))
        bl = QHBoxLayout()
        self.badge_dot = QLabel("●")
        self.badge = QLabel()
        self.badge.setObjectName("badge")
        self.badge.setWordWrap(True)
        bl.addWidget(self.badge_dot, 0, Qt.AlignmentFlag.AlignTop)
        bl.addWidget(self.badge, 1)
        self.fix_all = QPushButton(tr("Fix everything"))
        self.fix_all.setObjectName("small")
        self.fix_all.clicked.connect(self._fix_all)
        bl.addWidget(self.fix_all, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(bl)
        self.general = QVBoxLayout()                         # messages de l'aperçu
        lay.addLayout(self.general)
        self.cat_general = QVBoxLayout()                     # autres refus du catalogue
        lay.addLayout(self.cat_general)
        pub = QHBoxLayout()
        self.publish_btn = QPushButton(tr("Publish…"))
        self.publish_btn.clicked.connect(self._publish)
        pub.addWidget(self.publish_btn)
        pub.addStretch(1)
        lay.addLayout(pub)
        follow = QHBoxLayout()
        t = QLabel(tr("My proposals"))
        t.setObjectName("hint")
        follow.addWidget(t)
        follow.addStretch(1)
        self.refresh_btn = QPushButton(tr("Refresh"))
        self.refresh_btn.setObjectName("small")
        self.refresh_btn.clicked.connect(self._refresh_proposals)
        follow.addWidget(self.refresh_btn)
        self.follow_box = QWidget()
        fl = QVBoxLayout(self.follow_box)
        fl.setContentsMargins(0, 4, 0, 0)
        fl.addLayout(follow)
        self.proposals = QVBoxLayout()
        self.proposals.setSpacing(4)
        fl.addLayout(self.proposals)
        lay.addWidget(self.follow_box)

        lay.addSpacing(6)
        self.json_toggle = QPushButton("▸  " + tr("theme.json file"))
        self.json_toggle.setObjectName("flat")
        self.json_toggle.clicked.connect(self._toggle_json)
        lay.addWidget(self.json_toggle)
        self.json = QPlainTextEdit()
        self.json.setReadOnly(True)
        self.json.setFixedHeight(210)
        self.json.setToolTip(tr("Only the values you set are written."))
        self.json.hide()
        lay.addWidget(self.json)
        lay.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidget(left)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(380)

        right = QWidget()
        right.setObjectName("right")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(14, 14, 18, 12)
        rl.addWidget(self.preview, 1)
        self.status = QLabel()
        self.status.setObjectName("status")
        rl.addWidget(self.status)

        split = QSplitter()
        split.addWidget(scroll)
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        split.setSizes([420, 940])
        split.setChildrenCollapsible(False)
        self.setCentralWidget(split)

    def _field(self, lay, title, placeholder, key):
        t = QLabel(title)
        t.setObjectName("fieldTitle")
        e = QLineEdit(self.raw.get(key, ""))
        e.setObjectName("big")
        e.setPlaceholderText(placeholder)
        e.textEdited.connect(lambda s, k=key: self._set(k, s.strip()))
        lay.addWidget(t)
        lay.addWidget(e)
        return e

    def _menus(self):
        m = self.menuBar().addMenu(tr("File"))
        a = QAction(tr("Publish…"), self)
        a.triggered.connect(self._publish)
        m.addAction(a)
        self.logout = QAction(tr("Sign out of GitHub"), self)
        self.logout.triggered.connect(lambda: self.session.set_token(""))
        m.addAction(self.logout)
        m.addSeparator()
        q = QAction(tr("Quit"), self)
        q.setShortcut("Ctrl+Q")
        q.triggered.connect(self.close)
        m.addAction(q)
        m = self.menuBar().addMenu(tr("Language"))
        g = QActionGroup(self)
        for code, label in i18n.available():
            a = QAction(label, self, checkable=True, checked=(code == i18n.LANG))
            a.triggered.connect(lambda _, c=code: self._language(c))
            g.addAction(a)
            m.addAction(a)
        m = self.menuBar().addMenu(tr("Help"))
        a = QAction(tr("Check for updates…"), self)
        a.triggered.connect(lambda: self._check_updates(manual=True))
        m.addAction(a)
        a = QAction(tr("Check at startup"), self, checkable=True,
                    checked=self.settings.value("check_updates", True, bool))
        a.toggled.connect(lambda on: self.settings.setValue("check_updates", on))
        m.addAction(a)
        m.addSeparator()
        a = QAction(tr("About"), self)
        a.triggered.connect(self._about)
        m.addAction(a)

    # ------------------------------------------------------------------ modèle
    def _set(self, key, value):
        if value == "" and key in ("name", "author"):
            self.raw[key] = ""
        else:
            self.raw[key] = value
        if key == "author":
            self.settings.setValue("author", value)
        self.changed()

    def changed(self):
        """Tout réglage passe par ici. Le premier changement s'affiche tout de suite, les suivants
        au plus toutes les 100 ms (curseurs, sélecteur de couleur qu'on fait glisser)."""
        if not self._pending:
            self._busy_since = time.perf_counter()
        self._pending = True
        if not self.throttle.isActive():
            self._tick()
        self.slow.start()

    def _tick(self):
        if not self._pending:
            return
        self._pending = False
        self.apply()
        self.throttle.start()

    def theme(self):
        """Ce qui sera écrit dans theme.json : seulement ce qui a été réglé."""
        out = {k: v for k, v in self.raw.items() if v not in ("", None)}
        out.update(self.background.raw_part())
        return out

    def _shown(self, raw):
        """Thème pour l'aperçu : l'image de fond est celle en préparation dans le dossier de travail."""
        shown = rules.preview_raw(raw)
        folder = ""
        if "background_image" in raw:
            shown["background_image"] = os.path.basename(self.background.file)
            folder = workdir()
        return shown, folder

    def apply(self):
        t0 = time.perf_counter()
        raw = self.theme()
        shown, folder = self._shown(raw)
        errors, warns = self.preview.show_theme(shown, folder)
        full, _, _ = rules.complete(shown, "_")
        found, other = rules.issues(warns, raw, full or None)
        self._issues = found

        by_row = {k: [] for k in self.rows}
        if not errors and rules.dead_zone(raw):
            # gris moyen : ni texte clair ni texte foncé n'y sera assez lisible
            line = IssueLine(tr("No text color can be read well on this background: make it darker or lighter."),
                             True, "err", fix_label=tr("Fix the background"))
            line.fix.connect(self._fix_bg)
            by_row["bg"].append(line)
        for i in found:
            row = "bg" if i.owner in rules.STATUS else i.owner
            alt = tr("Fix the background") if i.a in rules.TEXTS else ""
            line = IssueLine(contrast_text(i), alt_label=alt, fix_label=tr("Fix the text") if alt else "")
            line.fix.connect(lambda i=i: self._fix(i))
            line.alt.connect(self._fix_bg)
            by_row.setdefault(row, []).append(line)
        for k, row in self.rows.items():
            row.set_issues(by_row.get(k, []))
        self._fill(self.general, [IssueLine(e, False, "err") for e in errors] +
                   [IssueLine(w, False) for w in other])

        set_status = [k for k in rules.STATUS if k in raw]
        self.status_box.setVisible(bool(set_status))
        for k, s in self.status_swatches.items():
            s.set_color(raw.get(k) or (full or {}).get(k, "#000000"))
            s.setVisible(k in raw)

        tid = rules.slug(raw.get("name", ""))
        self.ident.setText(tr("Identifier: %1", tid or "—"))
        self.json.setPlainText(rules.to_json(raw))
        self._errors, self._contrast = errors, bool(found)
        self._badge()
        if DEBUG:
            print(f"aperçu : {1000 * (time.perf_counter() - t0):.0f} ms "
                  f"(depuis le réglage : {1000 * (time.perf_counter() - self._busy_since):.0f} ms)", file=sys.stderr)

    def _check_catalog(self):
        raw = self.theme()
        tid = rules.slug(raw.get("name", ""))
        files = [("background.jpg", self.background.file)] if "background_image" in raw else []
        self._catalog = self.catalog.check(raw, tid, files)
        found = list(self._catalog or [])
        if any(rules.classify(e)[0] == "name" for e in found):
            # inspect() s'arrête à un identifiant refusé : refaire le contrôle avec un identifiant
            # valable pour connaître aussi le reste (auteur, longueur du nom…)
            found += self.catalog.check(raw, "zebu-studio-essai", files) or []
        kinds = {rules.classify(e)[1] for e in found}
        name, author, general, picture, seen = [], [], [], [], set()
        for e in found:
            where, kind = rules.classify(e)
            if where == "contrast":
                continue
            m = READ.search(e)
            if m:
                if e not in seen:
                    seen.add(e)
                    line = IssueLine(tr("%1 is hard to read on the picture: contrast %2, needs %3", tr(rules.NAMES[m[1]]).capitalize(),
                                        i18n.number(int(float(m[2]) * 10) / 10, 1), m[3].replace(".", "," if i18n.LANG != "en" else ".")))
                    line.fix.connect(self._readable)
                    picture.append(line)
                continue
            if "image" in e and where == "":
                if e not in seen:
                    seen.add(e)
                    picture.append(IssueLine(e, False))
                continue
            if where == "name":
                if kind == "id" and "length" in kinds:          # nom vide ou trop court : un seul message
                    continue
                text = {"length": tr("2 to 24 characters"), "id": tr("The name needs at least two letters or digits."),
                        "reserved": tr("This name gives the identifier of a theme shipped with ZEBU Screen: pick another one.")}[kind]
                if text not in seen:
                    name.append(IssueLine(text, False))
                seen.add(text)
            elif where == "author":
                if "author" not in seen:
                    author.append(IssueLine(tr("2 to 30 characters"), False))
                seen.add("author")
            elif e not in seen:
                seen.add(e)
                general.append(IssueLine(e, False))
        self._fill(self.name_issues, name)
        self._fill(self.author_issues, author)
        self._fill(self.cat_general, general)
        self._fill(self.background.issues, picture)
        self._badge()

    def _badge(self):
        cat = getattr(self, "_catalog", [])
        if self._errors:
            text, color = tr("Not usable yet"), "err"
        elif cat is None:
            text, color = tr("Catalog check unavailable (“themes” submodule missing)"), "warn"
        elif cat or self._contrast:
            text, color = tr("Usable at home, not yet publishable"), "warn"
        else:
            text, color = tr("Ready for the catalog"), "ok"
        self.badge.setText(text)
        self.badge_dot.setObjectName("dot_" + color)
        self.badge_dot.style().unpolish(self.badge_dot)
        self.badge_dot.style().polish(self.badge_dot)
        self.fix_all.setVisible(self._contrast)
        ready = not self._errors and cat is not None and not cat and not self._contrast and \
            (not self.background.uses_image() or self.background.full)
        self.publish_btn.setEnabled(ready)
        self.publish_btn.setToolTip("" if ready else tr("Fix what is listed above first."))

    @staticmethod
    def _fill(layout, widgets):
        while layout.count():
            w = layout.takeAt(0).widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        for w in widgets:
            layout.addWidget(w)

    # ------------------------------------------------------------------ corrections
    def _fix(self, issue):
        c = rules.fix(self.theme(), issue)
        if not c:
            if issue.a in rules.TEXTS:
                self._status(tr("The text cannot become readable enough on this background: use “Fix the background”."))
            else:
                self._status(tr("No readable color with this hue"))
            return
        self.raw[issue.owner] = c
        if issue.owner in self.rows:
            self.rows[issue.owner].set_color(c)
        self._pending = True
        self._tick()
        self._check_catalog()

    def _fix_bg(self):
        c = rules.fix_bg(self.theme())
        if not c:
            self._status(tr("No readable color with this hue"))
            return
        self.raw["bg"] = c
        self.rows["bg"].set_color(c)
        self.background.set_bg(c)
        self._pending = True
        self._tick()
        self._check_catalog()

    def _fix_all(self):
        for _ in range(16):
            raw = self.theme()
            full, _, warns = rules.complete(rules.preview_raw(raw), "_")
            found, _ = rules.issues(warns, raw, full or None)
            if not found:
                break
            c = rules.fix(raw, found[0])
            if c:
                self.raw[found[0].owner] = c
                continue
            if found[0].a in rules.TEXTS:                  # le texte ne suffit pas : déplacer le fond
                c = rules.fix_bg(raw)
                if c:
                    self.raw["bg"] = c
                    continue
            break
        for k, row in self.rows.items():
            row.set_color(self.raw[k])
        self.background.set_bg(self.raw["bg"])
        self._pending = True
        self._tick()
        self._check_catalog()

    def _readable(self):
        full, _, _ = rules.complete(rules.preview_raw(self.theme()), "_")
        if not full or not self.background.make_readable(self.catalog, full):
            self._status(tr("No readable setting found: change the text color or the background color"))

    def _status_auto(self):
        for k in rules.STATUS:
            self.raw.pop(k, None)
        self.changed()

    # ------------------------------------------------------------------ divers
    def _toggle_json(self):
        show = not self.json.isVisible()
        self.json.setVisible(show)
        self.json_toggle.setText(("▾  " if show else "▸  ") + tr("theme.json file"))

    def _status(self, text):
        self.status.setText(text)
        QTimer.singleShot(6000, lambda: self.status.text() == text and self.status.setText(""))

    def _language(self, code):
        if code == i18n.LANG:
            return
        self.settings.setValue("language", code)
        old = i18n.LANG
        i18n.use(code)                                    # pour la question elle-même
        box = QMessageBox(QMessageBox.Icon.Question, APP_NAME, tr("The language will change the next time the Studio starts."),
                          parent=self)
        now = box.addButton(tr("Restart now"), QMessageBox.ButtonRole.AcceptRole)
        box.addButton(tr("Later"), QMessageBox.ButtonRole.RejectRole)
        box.exec()
        i18n.use(old)
        if box.clickedButton() is now:
            args = sys.argv[1:] if paths.FROZEN else sys.argv
            QProcess.startDetached(sys.executable, args)
            self.close()

    # ------------------------------------------------------------------ publication
    def _publish(self):
        if not self.publish_btn.isEnabled():
            return
        raw = self.theme()
        raw.pop("version", None)
        tid = rules.slug(raw.get("name", ""))
        image = self.background.file if "background_image" in raw else ""
        d = PublishDialog(self, raw, tid, image, self.session)
        d.exec()
        self._show_proposals({})

    def _show_proposals(self, states):
        data = records()
        self.follow_box.setVisible(bool(data))
        lines = []
        for tid, rec in sorted(data.items(), key=lambda x: x[1].get("name", x[0]).lower()):
            st = states.get(tid) or {"state": rec.get("state", "checking"), "detail": "", "url": rec.get("url", "")}
            label = tr(PUB_STATES.get(st["state"], "Unknown state"))
            text = f'{rec.get("name", tid)} (v{rec.get("version", 1)}) — {label}'
            if st.get("detail"):
                text += " : " + st["detail"][:160]
            sev = {"failed": "err", "closed": "err", "accepted": "ok"}.get(st["state"], "warn")
            line = IssueLine(text, True, sev, fix_label=tr("Open"))
            line.fix.connect(lambda u=st.get("url") or rec.get("url", ""): QDesktopServices.openUrl(QUrl(u)))
            lines.append(line)
        self._fill(self.proposals, lines)

    def _refresh_proposals(self):
        data = records()
        if not data:
            return
        self.refresh_btn.setEnabled(False)
        self._status_task = Task(self)
        self._status_task.done.connect(lambda st: (self._show_proposals(st), self.refresh_btn.setEnabled(True)))
        self._status_task.failed.connect(lambda e: (self._status(str(e)), self.refresh_btn.setEnabled(True)))
        self._status_task.run(refresh_status, self.session.token, list(data))

    # ------------------------------------------------------------------ mise à jour
    def _check_updates(self, manual=False):
        self._manual = manual
        self.updater.check()

    def _update_failed(self, err):
        if hasattr(self, "_progress"):
            self._progress.close()
            del self._progress
        if self._manual and err:
            QMessageBox.warning(self, APP_NAME, tr("Could not check or download the update (no Internet connection?).")
                                + "\n\n" + err)

    def _update_found(self, info):
        if not self._manual and self.settings.value("skip_version", "", str) == info["version"]:
            return
        box = QMessageBox(QMessageBox.Icon.Information, APP_NAME,
                          tr("Version %1 is available (you have %2).", info["version"], VERSION), parent=self)
        notes = info["notes"].strip()
        if notes:
            box.setDetailedText(notes)
        if info["asset"]:
            go = box.addButton(tr("Install"), QMessageBox.ButtonRole.AcceptRole)
        else:
            box.setInformativeText(tr("Download it from the GitHub page. From the sources: git pull, then git submodule update."))
            go = box.addButton(tr("Open the page"), QMessageBox.ButtonRole.AcceptRole)
        box.addButton(tr("Later"), QMessageBox.ButtonRole.RejectRole)
        skip = None if self._manual else box.addButton(tr("Skip this version"), QMessageBox.ButtonRole.DestructiveRole)
        box.exec()
        if box.clickedButton() is skip:
            self.settings.setValue("skip_version", info["version"])
        elif box.clickedButton() is go:
            if not info["asset"]:
                QDesktopServices.openUrl(QUrl(info["page"]))
                return
            self._manual = True                                 # désormais, une erreur doit se voir
            self._progress = QProgressDialog(tr("Downloading %1…", info["asset"]), tr("Cancel"), 0, 100, self)
            self._progress.setWindowTitle(APP_NAME)
            self._progress.setMinimumDuration(0)
            self._progress.canceled.connect(lambda: setattr(self.updater, "cancel", True))
            self.updater.download(info)

    def _update_progress(self, done, total):
        if hasattr(self, "_progress") and total:
            self._progress.setValue(int(100 * done / total))

    def _update_install(self, path):
        self._progress.close()
        del self._progress
        cmd = install_command(path)
        if path.endswith(".exe"):
            # l'installeur ferme le Studio, le remplace, puis le relance
            if QProcess.startDetached(cmd[0], cmd[1:])[0]:
                self.close()
                QApplication.quit()
            return
        if not cmd:
            box = QMessageBox(QMessageBox.Icon.Information, APP_NAME,
                              tr("The update is downloaded. Install it with this command, then restart the Studio:"), parent=self)
            box.setInformativeText(manual_command(path))
            box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            box.exec()
            return
        self._install = QProcess(self)                      # pkexec demande le mot de passe dans sa fenêtre
        self._install.finished.connect(lambda code, _: self._update_done(code == 0, path))
        self._install.start(cmd[0], cmd[1:])

    def _update_done(self, ok, path):
        if not ok:
            err = bytes(self._install.readAllStandardError()).decode("utf-8", "replace").strip()[-400:]
            QMessageBox.warning(self, APP_NAME, tr("The installation did not finish. You can run it yourself:")
                                + "\n\n" + manual_command(path) + ("\n\n" + err if err else ""))
            return
        if QMessageBox.question(self, APP_NAME, tr("Update installed. Restart the Studio now?")) \
                == QMessageBox.StandardButton.Yes:
            QProcess.startDetached(sys.executable, sys.argv[1:] if paths.FROZEN else sys.argv)
            self.close()

    def _about(self):
        from zscreen import VERSION as ZV
        QMessageBox.about(self, APP_NAME, f"<b>{APP_NAME} {VERSION}</b><br><br>"
                          + tr("ZEBU Theme Studio is built on ZEBU Screen %1. GPL-3.0 license.", ZV)
                          + "<br><br><a href='https://github.com/Luigi084/ZEBU-Theme-Studio'>github.com/Luigi084/ZEBU-Theme-Studio</a>")

    def closeEvent(self, e):
        self.background.shutdown()
        self.preview.shutdown()
        super().closeEvent(e)

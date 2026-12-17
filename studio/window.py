"""Fenêtre principale : réglages à gauche, aperçu à droite."""
import json
import os
import sys
import time

from PyQt6.QtCore import QProcess, Qt, QTimer
from PyQt6.QtGui import QAction, QActionGroup
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit,
                             QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget)

from . import APP_NAME, VERSION, i18n, paths, rules
from .i18n import tr
from .preview import Preview
from .widgets import ColorRow, IssueLine, Swatch

DEBUG = bool(os.environ.get("ZEBU_STUDIO_DEBUG"))
MAIN = (("bg", "Fond", "Fond de l'écran"), ("text", "Texte", "Textes et chiffres"),
        ("accent", "Accent", "Bouton principal, choix actif, progression"))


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
    return tr("%1 sur %2 : contraste %3, il faut %4", tr(rules.NAMES[issue.a]).capitalize(), tr(rules.NAMES[issue.b]),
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

    # ------------------------------------------------------------------ construction
    def _build(self):
        left = QWidget()
        left.setObjectName("leftInner")
        lay = QVBoxLayout(left)
        lay.setContentsMargins(20, 14, 18, 20)
        lay.setSpacing(10)

        lay.addWidget(section(tr("Thème")))
        self.name = self._field(lay, tr("Nom"), tr("Nom du thème, tel qu'il apparaîtra sur l'écran"), "name")
        self.ident = QLabel()
        self.ident.setObjectName("ident")
        lay.addWidget(self.ident)
        self.name_issues = QVBoxLayout()
        self.name_issues.setSpacing(4)
        lay.addLayout(self.name_issues)
        self.author = self._field(lay, tr("Auteur"), tr("Votre nom ou pseudo"), "author")
        self.author_issues = QVBoxLayout()
        lay.addLayout(self.author_issues)

        lay.addSpacing(6)
        lay.addWidget(separator())
        lay.addWidget(section(tr("Couleurs")))
        self.rows = {}
        for key, title, hint in MAIN:
            row = ColorRow(tr(title), tr(hint), self.raw[key])
            row.changed.connect(lambda c, k=key: self._set(k, c))
            self.rows[key] = row
            lay.addWidget(row)
            lay.addSpacing(6)
        self.status_box = QWidget()                          # couleurs d'état écrites par « Corriger »
        sl = QHBoxLayout(self.status_box)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(6)
        t = QLabel(tr("Couleurs d'état"))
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
        auto.setToolTip(tr("Remettre en automatique"))
        auto.setObjectName("small")
        auto.clicked.connect(self._status_auto)
        sl.addWidget(auto)
        self.rows["bg"].extra.addWidget(self.status_box)

        lay.addWidget(separator())
        lay.addWidget(section(tr("Catalogue")))
        bl = QHBoxLayout()
        self.badge_dot = QLabel("●")
        self.badge = QLabel()
        self.badge.setObjectName("badge")
        self.badge.setWordWrap(True)
        bl.addWidget(self.badge_dot, 0, Qt.AlignmentFlag.AlignTop)
        bl.addWidget(self.badge, 1)
        self.fix_all = QPushButton(tr("Tout corriger"))
        self.fix_all.setObjectName("small")
        self.fix_all.clicked.connect(self._fix_all)
        bl.addWidget(self.fix_all, 0, Qt.AlignmentFlag.AlignTop)
        lay.addLayout(bl)
        self.general = QVBoxLayout()                         # messages de l'aperçu
        lay.addLayout(self.general)
        self.cat_general = QVBoxLayout()                     # autres refus du catalogue
        lay.addLayout(self.cat_general)

        lay.addSpacing(6)
        self.json_toggle = QPushButton("▸  " + tr("Fichier theme.json"))
        self.json_toggle.setObjectName("flat")
        self.json_toggle.clicked.connect(self._toggle_json)
        lay.addWidget(self.json_toggle)
        self.json = QPlainTextEdit()
        self.json.setReadOnly(True)
        self.json.setFixedHeight(210)
        self.json.setToolTip(tr("Seules les valeurs réglées sont écrites."))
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
        m = self.menuBar().addMenu(tr("Fichier"))
        q = QAction(tr("Quitter"), self)
        q.setShortcut("Ctrl+Q")
        q.triggered.connect(self.close)
        m.addAction(q)
        m = self.menuBar().addMenu(tr("Langue"))
        g = QActionGroup(self)
        for code, label in (("fr", "Français"), ("en", "English")):
            a = QAction(label, self, checkable=True, checked=(code == i18n.LANG))
            a.triggered.connect(lambda _, c=code: self._language(c))
            g.addAction(a)
            m.addAction(a)
        m = self.menuBar().addMenu(tr("Aide"))
        a = QAction(tr("À propos"), self)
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
        return {k: v for k, v in self.raw.items() if v not in ("", None)}

    def apply(self):
        t0 = time.perf_counter()
        raw = self.theme()
        shown = rules.preview_raw(raw)
        errors, warns = self.preview.show_theme(shown)
        full, _, _ = rules.complete(shown, "_")
        found, other = rules.issues(warns, raw, full or None)
        self._issues = found

        by_row = {k: [] for k in self.rows}
        for i in found:
            row = "bg" if i.owner in rules.STATUS else i.owner
            line = IssueLine(contrast_text(i))
            line.fix.connect(lambda i=i: self._fix(i))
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
        self.ident.setText(tr("Identifiant : %1", tid or "—"))
        self.json.setPlainText(rules.to_json(raw))
        self._errors, self._contrast = errors, bool(found)
        self._badge()
        if DEBUG:
            print(f"aperçu : {1000 * (time.perf_counter() - t0):.0f} ms "
                  f"(depuis le réglage : {1000 * (time.perf_counter() - self._busy_since):.0f} ms)", file=sys.stderr)

    def _check_catalog(self):
        raw = self.theme()
        tid = rules.slug(raw.get("name", ""))
        self._catalog = self.catalog.check(raw, tid)
        found = list(self._catalog or [])
        if any(rules.classify(e)[0] == "name" for e in found):
            # inspect() s'arrête à un identifiant refusé : refaire le contrôle avec un identifiant
            # valable pour connaître aussi le reste (auteur, longueur du nom…)
            found += self.catalog.check(raw, "zebu-studio-essai") or []
        kinds = {rules.classify(e)[1] for e in found}
        name, author, general, seen = [], [], [], set()
        for e in found:
            if e in seen:
                continue
            seen.add(e)
            where, kind = rules.classify(e)
            if where == "contrast":
                continue
            if where == "name":
                if kind == "id" and "length" in kinds:          # nom vide ou trop court : un seul message
                    continue
                text = {"length": tr("2 à 24 caractères"), "id": tr("Le nom doit contenir au moins deux lettres ou chiffres."),
                        "reserved": tr("Ce nom donne l'identifiant d'un thème fourni avec ZEBU Screen : choisissez-en un autre.")}[kind]
                name.append(IssueLine(text, False))
            elif where == "author":
                author.append(IssueLine(tr("2 à 30 caractères"), False))
            else:
                general.append(IssueLine(e, False))
        self._fill(self.name_issues, name)
        self._fill(self.author_issues, author)
        self._fill(self.cat_general, general)
        self._badge()

    def _badge(self):
        cat = getattr(self, "_catalog", [])
        if self._errors:
            text, color = tr("Pas encore utilisable"), "err"
        elif cat is None:
            text, color = tr("Contrôle du catalogue indisponible (sous-module « themes » absent)"), "warn"
        elif cat or self._contrast:
            text, color = tr("Utilisable chez soi, pas encore publiable"), "warn"
        else:
            text, color = tr("Publiable dans le catalogue"), "ok"
        self.badge.setText(text)
        self.badge_dot.setObjectName("dot_" + color)
        self.badge_dot.style().unpolish(self.badge_dot)
        self.badge_dot.style().polish(self.badge_dot)
        self.fix_all.setVisible(self._contrast)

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
            self._status(tr("Aucune couleur lisible avec cette teinte"))
            return
        self.raw[issue.owner] = c
        if issue.owner in self.rows:
            self.rows[issue.owner].set_color(c)
        self._pending = True
        self._tick()
        self._check_catalog()

    def _fix_all(self):
        for _ in range(12):
            raw = self.theme()
            full, _, warns = rules.complete(rules.preview_raw(raw), "_")
            found, _ = rules.issues(warns, raw, full or None)
            if not found:
                break
            c = rules.fix(raw, found[0])
            if not c:
                break
            self.raw[found[0].owner] = c
        for k, row in self.rows.items():
            row.set_color(self.raw[k])
        self._pending = True
        self._tick()
        self._check_catalog()

    def _status_auto(self):
        for k in rules.STATUS:
            self.raw.pop(k, None)
        self.changed()

    # ------------------------------------------------------------------ divers
    def _toggle_json(self):
        show = not self.json.isVisible()
        self.json.setVisible(show)
        self.json_toggle.setText(("▾  " if show else "▸  ") + tr("Fichier theme.json"))

    def _status(self, text):
        self.status.setText(text)
        QTimer.singleShot(6000, lambda: self.status.text() == text and self.status.setText(""))

    def _language(self, code):
        if code == i18n.LANG:
            return
        self.settings.setValue("language", code)
        old = i18n.LANG
        i18n.use(code)                                    # pour la question elle-même
        box = QMessageBox(QMessageBox.Icon.Question, APP_NAME, tr("La langue changera au prochain démarrage du Studio."),
                          parent=self)
        now = box.addButton(tr("Relancer maintenant"), QMessageBox.ButtonRole.AcceptRole)
        box.addButton(tr("Plus tard"), QMessageBox.ButtonRole.RejectRole)
        box.exec()
        i18n.use(old)
        if box.clickedButton() is now:
            args = sys.argv[1:] if paths.FROZEN else sys.argv
            QProcess.startDetached(sys.executable, args)
            self.close()

    def _about(self):
        from zscreen import VERSION as ZV
        QMessageBox.about(self, APP_NAME, f"<b>{APP_NAME} {VERSION}</b><br><br>"
                          + tr("ZEBU Theme Studio s'appuie sur ZEBU Screen %1. Licence GPL-3.0.", ZV)
                          + "<br><br><a href='https://github.com/Luigi084/ZEBU-Theme-Studio'>github.com/Luigi084/ZEBU-Theme-Studio</a>")

    def closeEvent(self, e):
        self.preview.shutdown()
        super().closeEvent(e)

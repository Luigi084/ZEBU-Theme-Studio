"""Publication de bout en bout contre un faux GitHub (tests/fake_github.py) :

    xvfb-run -a python3 tests/test_publish.py

Connexion par code, copie du dépôt, un seul commit, proposition, mise à jour de la proposition, suivi,
modification d'un thème accepté (version +1, image retirée), propriétaire du dépôt (pas de copie), nom déjà pris.
Rien ne doit jamais être écrit sur main.
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
PORT = 18765
TMP = tempfile.mkdtemp()
os.environ.update({"ZEBU_STUDIO_CLIENT_ID": "test-client", "ZEBU_STUDIO_GITHUB_WEB": f"http://127.0.0.1:{PORT}",
                   "ZEBU_STUDIO_GITHUB_API": f"http://127.0.0.1:{PORT}", "ZEBU_STUDIO_THEMES_RAW": f"http://127.0.0.1:{PORT}/raw",
                   "XDG_CONFIG_HOME": TMP, "APPDATA": TMP, "QT_QUICK_BACKEND": "software"})

import fake_github  # noqa: E402
from PyQt6.QtCore import QSettings, QTimer  # noqa: E402
from PyQt6.QtGui import QDesktopServices  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from studio import i18n, style  # noqa: E402

fake, srv = fake_github.start(PORT, os.path.join(ROOT, "themes"))
UP = f"{fake_github.OWNER}/{fake_github.REPO}"
MAIN0 = fake.repos[UP]["heads/main"]
QDesktopServices.openUrl = staticmethod(lambda url: True)      # pas de navigateur pendant les tests

app = QApplication(sys.argv)
i18n.use(os.environ.get("LANGUE", "fr"))
style.apply(app)
from studio import publish, rules  # noqa: E402
from studio.window import MainWindow  # noqa: E402

st = QSettings(os.path.join(TMP, "s.ini"), QSettings.Format.IniFormat)
st.setValue("check_updates", False)
w = MainWindow(st)
w.session.token = ""                                            # pas de coffre ici : on part déconnecté
w.show()
bad = 0


def check(what, ok, extra=""):
    global bad
    print(("ok      " if ok else "ÉCHEC   ") + what + (f"   [{extra}]" if not ok and extra else ""), flush=True)
    bad += not ok


def theme(name, kind="honeycomb", accent="#f2a93b"):
    for k, v in (("name", name), ("author", "Luigi")):
        getattr(w, k).setText(v)
        w._set(k, v)
    for k, c in (("bg", "#1d2329"), ("text", "#eef2f4"), ("accent", accent)):
        w.rows[k].set_color(c, emit=True)
    if kind:
        w.background.set_mode("texture")
        w.background.set_kind(kind)
    else:
        w.background.set_mode("plain")


def dialog():
    d = QApplication.activeModalWidget()
    return d if isinstance(d, publish.PublishDialog) else None


def text_of(d):
    from PyQt6.QtWidgets import QLabel
    page = d.pages.currentWidget()
    return " ".join(lab.text() for lab in page.findChildren(QLabel))


def drive(clicks, then, timeout=40):
    """Ouvre « Publier », clique les boutons attendus l'un après l'autre (par leur texte), puis then(dialogue)."""
    state = {"i": 0, "t": 0}

    def tick():
        state["t"] += 1
        d = dialog()
        if d is None:
            if state["t"] > timeout * 5:
                check("la fenêtre Publier s'ouvre", False)
                app.quit()
            else:
                QTimer.singleShot(200, tick)
            return
        if state["i"] < len(clicks):
            want = clicks[state["i"]]
            if d.go.isVisible() and d.go.isEnabled() and want in d.go.text():
                if os.environ.get("SHOTS"):                       # captures des étapes, pour la documentation
                    app.processEvents()
                    d.grab().save(os.path.join(os.environ["SHOTS"], f"publier-{len(os.listdir(os.environ['SHOTS'])):02d}.png"))
                state["i"] += 1
                d.go.click()
        elif d.cancel.text() in ("Fermer", "Close"):
            if os.environ.get("SHOTS"):
                d.grab().save(os.path.join(os.environ["SHOTS"], f"publier-{len(os.listdir(os.environ['SHOTS'])):02d}.png"))
            then(d)
            d.accept()
            return
        if state["t"] > timeout * 5:
            check(f"publication arrivée au bout (bouton attendu : {clicks[state['i']] if state['i'] < len(clicks) else 'fin'})",
                  False, text_of(d))
            d.reject()
            return
        QTimer.singleShot(200, tick)
    QTimer.singleShot(200, tick)
    w._publish()


def branch_files(repo, branch):
    return fake.git.files(fake.repos[repo][f"heads/{branch}"])


steps = []


def step(f, wait=0):
    steps.append((f, wait))


def run(i=0):
    if i >= len(steps):
        check("rien n'a jamais été écrit sur main", fake.repos[UP]["heads/main"] == MAIN0
              and not any(m in ("POST", "PATCH") and "refs/heads/main" in p for m, p in fake.log))
        w.close()
        app.quit()
        return
    f, wait = steps[i]
    f()
    QTimer.singleShot(int(wait * 1000), lambda: run(i + 1))


# ---------------------------------------------------------------- 1. nouveau thème, compte « testeur »
step(lambda: theme("Essai Studio"), 5)
step(lambda: check("bouton Publier actif pour un thème publiable", w.publish_btn.isEnabled()), 0)


def first(d):
    files = branch_files(f"testeur/{fake_github.REPO}", "theme/essai-studio")
    t = json.loads(files.get("themes/essai-studio/theme.json", b"{}"))
    check("copie du dépôt faite (fork)", fake.forks_requested == 1)
    check("theme.json envoyé, version 1, motif natif", t.get("version") == 1 and t.get("pattern") == "honeycomb", str(t))
    with open(w.background.file, "rb") as fimg:
        check("background.jpg envoyé, identique à celui du Studio", files.get("themes/essai-studio/background.jpg") == fimg.read())
    check("un seul commit au-dessus de main", fake.git.commits[fake.repos[f"testeur/{fake_github.REPO}"]["heads/theme/essai-studio"]]["parents"] == [MAIN0])
    check("une proposition vers main", len(fake.pulls) == 1 and fake.pulls[0]["_head"] == "testeur:theme/essai-studio")
    check("lien de la proposition affiché", "pull/1" in text_of(d))
    check("connecté pour la suite", w.session.token == fake.token)
    # le contrôle du dépôt de thèmes, sur les fichiers réellement envoyés
    d2 = tempfile.mkdtemp()
    os.makedirs(os.path.join(d2, "essai-studio"))
    for k, v in files.items():
        if k.startswith("themes/essai-studio/"):
            with open(os.path.join(d2, "essai-studio", k.rsplit("/", 1)[1]), "wb") as fh:
                fh.write(v)
    _, errors = rules.Catalog().mod.inspect(os.path.join(d2, "essai-studio"), "essai-studio")
    check("tools/themes.py accepte ce qui a été envoyé", not errors, "; ".join(errors))


step(lambda: drive([i18n.tr("Publish"), i18n.tr("Open github.com/login/device")], first), 25)

# ---------------------------------------------------------------- 2. nouvel envoi : la proposition ouverte est mise à jour
step(lambda: theme("Essai Studio", accent="#43d9a4"), 4)


def second(d):
    t = json.loads(branch_files(f"testeur/{fake_github.REPO}", "theme/essai-studio")["themes/essai-studio/theme.json"])
    check("même proposition, mise à jour (pas de doublon)", len(fake.pulls) == 1)
    check("nouvel accent dans la branche, version toujours 1", t["accent"] == "#43d9a4" and t["version"] == 1, str(t))
    check("pas de nouvelle demande de code (déjà connecté)", fake.polls == 2)


step(lambda: drive([i18n.tr("Publish")], second), 15)

# ---------------------------------------------------------------- 3. suivi
step(lambda: (setattr(fake, "check", "failure"), w._refresh_proposals()), 3)
step(lambda: check("suivi : contrôle refusé affiché avec le motif", "À corriger" in " ".join(
    lab.text() for lab in w.follow_box.findChildren(__import__("PyQt6.QtWidgets", fromlist=["QLabel"]).QLabel)) and "contraste" in " ".join(
    lab.text() for lab in w.follow_box.findChildren(__import__("PyQt6.QtWidgets", fromlist=["QLabel"]).QLabel))), 0)
step(lambda: (setattr(fake, "check", "success"), w._refresh_proposals()), 3)
step(lambda: check("suivi : contrôle vert, en attente d'accord", publish.records()["essai-studio"]["state"] == "waiting"), 0)


def accept():
    global MAIN0
    pr = fake.pulls[0]
    pr["merged"], pr["state"] = True, "closed"
    files = branch_files(f"testeur/{fake_github.REPO}", "theme/essai-studio")         # « fusion » dans main
    merged = fake.git.commit(fake.git.tree({p: fake.git.blob(b) for p, b in files.items()}), [MAIN0], "fusion")
    fake.repos[UP]["heads/main"] = MAIN0 = merged
    idx = json.loads(fake.index)
    idx["themes"].append({"id": "essai-studio", "author": "Luigi", "version": 1, "theme": {"name": "Essai Studio"},
                          "image": None, "thumb": ""})
    fake.index = json.dumps(idx).encode()
    w._refresh_proposals()


step(accept, 3)
step(lambda: check("suivi : accepté", publish.records()["essai-studio"].get("accepted") is True), 0)

# ---------------------------------------------------------------- 4. modifier un thème accepté : version 2, image retirée
step(lambda: theme("Essai Studio", kind=None, accent="#e8473c"), 4)


def third(d):
    files = branch_files(f"testeur/{fake_github.REPO}", "theme/essai-studio")
    t = json.loads(files["themes/essai-studio/theme.json"])
    check("modification : version 2", t["version"] == 2, str(t))
    check("modification : l'image retirée du dossier", "themes/essai-studio/background.jpg" not in files)
    check("modification : nouvelle proposition", len(fake.pulls) == 2 and "(version 2)" in fake.pulls[1]["title"], fake.pulls[-1]["title"])


step(lambda: drive([i18n.tr("Publish")], third), 15)

# ---------------------------------------------------------------- 5. propriétaire du dépôt : une branche, pas de copie
FORKS = {}
step(lambda: (setattr(fake, "login", "Luigi084"), FORKS.update(n=fake.forks_requested), theme("Ardoise", kind="treadplate")), 5)


def fourth(d):
    check("propriétaire : aucune copie demandée", fake.forks_requested == FORKS["n"])
    check("propriétaire : branche theme/ardoise dans le dépôt", "heads/theme/ardoise" in fake.repos[UP])
    check("propriétaire : proposition depuis sa propre branche", fake.pulls[-1]["_head"] == "Luigi084:theme/ardoise")


step(lambda: drive([i18n.tr("Publish")], fourth), 15)

# ---------------------------------------------------------------- 6. nom déjà pris
step(lambda: theme("Aurore", kind=None), 4)
step(lambda: drive([], lambda d: check("nom déjà pris : refusé avant tout envoi", "déjà" in text_of(d) and len(fake.pulls) == 3,
                                       text_of(d))), 8)

# ---------------------------------------------------------------- 7. jeton retiré sur GitHub
step(lambda: (setattr(fake, "token", "autre"), theme("Essai Jeton", kind=None)), 4)
step(lambda: drive([i18n.tr("Publish")], lambda d: check("jeton refusé : message clair, déconnecté", "Reconnectez" in text_of(d)
                                                 and w.session.token == "", text_of(d))), 10)

QTimer.singleShot(5000, run)
app.exec()
srv.shutdown()
print("tout est bon" if not bad else f"{bad} échec(s)")
sys.exit(1 if bad else 0)

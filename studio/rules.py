"""Contrôles d'un thème. Aucune règle n'est recopiée ici :
- la lisibilité vient de zscreen.theme.complete() (ZEBU Screen) ;
- l'acceptation dans le catalogue vient de inspect() dans tools/themes.py (dépôt de thèmes).
Ce module se contente de lire leurs messages pour les placer à côté du bon réglage, et de chercher
une correction en interrogeant complete() lui-même.
"""
import colorsys
import importlib.util
import json
import os
import re
import tempfile
import unicodedata
from dataclasses import dataclass

from . import paths

paths.setup()
from zscreen.theme import complete, contrast  # noqa: E402,F401

PAIR = re.compile(r"« (\w+) » sur « (\w+) » : contraste ([\d.]+), il faut au moins ([\d.]+)")
STATUS = ("hot", "ok", "warn", "err")
# couleur réglable dont dépend une couleur déduite (sans réglage propre dans cette version)
SOURCE = {"surface": "bg", "raised": "bg", "line": "bg", "muted": "text", "onAccent": "accent"}
NAMES = {"bg": "background", "surface": "panels", "raised": "buttons", "line": "lines", "text": "text",
         "muted": "secondary text", "accent": "accent", "onAccent": "text on accent",
         "hot": "heating", "ok": "ready", "warn": "warning", "err": "error"}


def _light_status():
    """Couleurs d'état pour fond clair : celles du thème « clair » fourni avec ZEBU Screen."""
    try:
        with open(os.path.join(paths.ZEBU, "themes", "clair.json"), encoding="utf-8") as f:
            t = json.load(f)
        return {k: t[k] for k in STATUS}
    except (OSError, ValueError, KeyError):
        return {"hot": "#b34404", "ok": "#2f7a18", "warn": "#7d5600", "err": "#b3231d"}


LIGHT_STATUS = _light_status()


@dataclass
class Issue:
    a: str              # couleur jugée
    b: str              # sur cette couleur
    value: float
    minimum: float
    owner: str          # couleur à modifier pour corriger


def preview_raw(raw):
    """complete() exige un nom ; l'aperçu ne doit pas s'arrêter pour un nom encore vide."""
    out = dict(raw)
    if not str(out.get("name", "")).strip():
        out["name"] = "…"
    return out


def owner(a, b, raw):
    if a in raw or a in STATUS:
        return a
    return SOURCE.get(a, b)


def issues(warns, raw, theme=None):
    """Avertissements de complete() → (contrastes, autres messages). theme : le thème complet, pour
    donner le contraste exact (le message l'arrondit : 2,996 s'y lit « 3.0 » alors qu'il faut 3)."""
    found, other = [], []
    for w in warns:
        m = PAIR.search(w)
        if m:
            a, b = m[1], m[2]
            value = contrast(theme[a], theme[b]) if theme and a in theme and b in theme else float(m[3])
            found.append(Issue(a, b, value, float(m[4]), owner(a, b, raw)))
        else:
            other.append(w)
    return found, other


def _pairs(warns):
    return {(m[1], m[2]) for m in map(PAIR.search, warns) if m}


def _hls(c):
    return colorsys.rgb_to_hls(*(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)))


def _hex(h, l, s):
    return "#" + "".join(f"{round(x * 255):02x}" for x in colorsys.hls_to_rgb(h, l, s))


def fix(raw, issue):
    """Couleur la plus proche (même teinte, autre clarté) qui fait disparaître l'avertissement,
    sans en créer de nouveau si possible. None si aucune ne convient."""
    key, target = issue.owner, (issue.a, issue.b)
    base = preview_raw(raw)
    t, errors, warns = complete(base, "_")
    if errors:
        return None
    before = _pairs(warns) - {target}
    tries = []
    if key in STATUS and key not in raw and not t["dark"]:
        tries.append(LIGHT_STATUS[key])                 # proposées d'office sur fond clair
    h, l, s = _hls(raw.get(key) or t[key])
    steps = 400
    for i in range(1, steps + 1):
        for sign in (-1, 1):
            x = l + sign * i / steps
            if 0 <= x <= 1:
                tries.append(_hex(h, x, s))
    loose = None
    for c in tries:
        _, e, w = complete(dict(base, **{key: c}), "_")
        if e:
            continue
        p = _pairs(w)
        if target in p:
            continue
        if p <= before:
            return c
        loose = loose or c
    return loose


TEXTS = ("text", "muted")         # contrôles qui portent sur le texte


def _text_ok(warns):
    return not any(a in TEXTS for a, _ in _pairs(warns))


def fix_bg(raw):
    """Fond le plus proche (même teinte, autre clarté) sur lequel le texte et le texte secondaire se lisent,
    sans toucher à la couleur du texte. None si le texte se lit déjà, ou si aucun fond ne convient."""
    base = preview_raw(raw)
    t, errors, warns = complete(base, "_")
    if errors or _text_ok(warns):
        return None
    h, l, s = _hls(raw["bg"])
    steps = 400
    for i in range(1, steps + 1):
        for sign in (-1, 1):
            x = l + sign * i / steps
            if 0 <= x <= 1:
                c = _hex(h, x, s)
                _, e, w = complete(dict(base, bg=c), "_")
                if not e and _text_ok(w):
                    return c
    return None


def dead_zone(raw):
    """Vrai si aucun texte, ni blanc ni noir, ne peut se lire sur ce fond (gris moyens)."""
    base = preview_raw(raw)
    for text in ("#ffffff", "#000000"):
        _, e, w = complete(dict(base, text=text), "_")
        if not e and ("text", "bg") not in _pairs(w):
            return False
    return True


# ---------------------------------------------------------------- identifiant

def slug(name):
    s = str(name).lower().replace("œ", "oe").replace("æ", "ae").replace("ß", "ss")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:40].rstrip("-")


# ---------------------------------------------------------------- catalogue

class Catalog:
    """inspect() du dépôt de thèmes, sur une copie temporaire du dossier du thème."""

    def __init__(self):
        self.mod, self.error = None, ""
        path = os.path.join(paths.THEMES_REPO, "tools", "themes.py")
        if not os.path.isfile(path):
            self.error = "absent"
            return
        try:
            spec = importlib.util.spec_from_file_location("zebu_themes_tool", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self.mod = mod
        except (Exception, SystemExit) as e:          # le fichier fait sys.exit() s'il ne trouve pas ZEBU Screen
            self.error = str(e)

    def check(self, raw, tid, files=()):
        """Erreurs du catalogue (liste vide : publiable). files : [(nom, chemin)] à copier à côté de theme.json."""
        if not self.mod:
            return None
        with tempfile.TemporaryDirectory(prefix="zebu-studio-") as d:
            folder = os.path.join(d, tid or "_")
            os.mkdir(folder)
            with open(os.path.join(folder, "theme.json"), "w", encoding="utf-8", newline="\n") as f:
                f.write(to_json(raw))
            for name, src in files:
                with open(src, "rb") as a, open(os.path.join(folder, name), "wb") as b:
                    b.write(a.read())
            _, errors = self.mod.inspect(folder, tid)
        return errors


def classify(error):
    """Message de inspect() → (réglage concerné, nature)."""
    if PAIR.search(error):
        return "contrast", ""
    if "« name »" in error:
        return "name", "length"
    if "nom de dossier" in error:
        return "name", "id"
    if "fourni avec ZEBU Screen" in error:
        return "name", "reserved"
    if "« author »" in error:
        return "author", "length"
    return "", ""


# ---------------------------------------------------------------- fichier

ORDER = ("name", "author", "version", "bg", "surface", "raised", "line", "text", "muted", "accent", "onAccent",
         "hot", "ok", "warn", "err", "radius", "relief", "background", "pattern", "pattern_relief", "pattern_scale",
         "background_image")


def to_json(raw):
    """theme.json comme dans le dépôt : indentation 2, accents gardés, ordre stable, fin de ligne."""
    known = [k for k in ORDER if k in raw]
    rest = [k for k in raw if k not in ORDER]
    return json.dumps({k: raw[k] for k in known + rest}, ensure_ascii=False, indent=2) + "\n"

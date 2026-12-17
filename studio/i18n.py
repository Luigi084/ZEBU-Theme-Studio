"""Traductions, comme dans ZEBU Screen : studio/lang/xx.json, clés en anglais.
Un texte absent s'affiche en anglais. Ajouter une langue : copier fr.json, traduire, changer « _name »."""
import json
import os

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lang")
LANG = "en"
_words = {}


def _load():
    out = {}
    for fn in sorted(os.listdir(DIR)) if os.path.isdir(DIR) else ():
        if fn.endswith(".json"):
            try:
                with open(os.path.join(DIR, fn), encoding="utf-8") as f:
                    out[fn[:-5]] = json.load(f)
            except (OSError, ValueError) as e:
                print(f"{fn}: {e}")
    return out


_all = _load()


def available():
    """[(code, nom)] triés par nom."""
    return sorted(((k, v.get("_name", k)) for k, v in _all.items()), key=lambda x: x[1].lower())


def system():
    from PyQt6.QtCore import QLocale
    code = QLocale.system().name()[:2].lower()
    return code if code in _all else "en"


def use(lang):
    global LANG, _words
    LANG = lang if lang in _all else "en"
    _words = _all.get(LANG, {})


def tr(text, *args):
    out = _words.get(text) or text
    for i, a in enumerate(args, 1):
        out = out.replace(f"%{i}", str(a))
    return out


def number(x, digits=1):
    s = f"{x:.{digits}f}"
    return s if LANG == "en" else s.replace(".", ",")

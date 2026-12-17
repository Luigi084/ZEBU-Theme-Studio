"""Où sont ZEBU Screen (sous-module zebu/) et le dépôt de thèmes (sous-module themes/)."""
import os
import sys

FROZEN = getattr(sys, "frozen", False)                 # exe PyInstaller
ROOT = getattr(sys, "_MEIPASS", "") if FROZEN else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZEBU = os.path.join(ROOT, "zebu")
THEMES_REPO = os.path.join(ROOT, "themes")


def missing():
    """Message d'erreur si un sous-module manque, sinon chaîne vide."""
    if not os.path.isfile(os.path.join(ZEBU, "zscreen", "theme.py")):
        return ("ZEBU Screen est introuvable dans le dossier « zebu ».\n"
                "Dans le dossier du Studio :  git submodule update --init")
    with open(os.path.join(ZEBU, "zscreen", "app.py"), encoding="utf-8") as f:
        if "def showTheme" not in f.read():
            return "ZEBU Screen 1.9.0 ou plus est nécessaire dans le dossier « zebu » (git -C zebu checkout v1.9.0)."
    return ""


def setup():
    """À appeler avant tout import de zscreen ou de tools/themes.py."""
    if ZEBU not in sys.path:
        sys.path.insert(0, ZEBU)
    os.environ["ZEBU_SCREEN"] = ZEBU                     # lu par tools/themes.py au moment de l'import


def sim_command(port, state):
    """Commande qui lance la fausse imprimante. Dans l'exe, sys.executable est le Studio lui-même."""
    head = [sys.executable] if FROZEN else [sys.executable, os.path.join(ROOT, "zebu_theme_studio.py")]
    return head + ["--sim", "--port", str(port), "--state", state]


def config_dir():
    """Dossier des réglages et du travail du Studio."""
    if os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "zebu-theme-studio")

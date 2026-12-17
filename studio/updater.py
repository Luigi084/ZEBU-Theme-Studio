"""Mise à jour depuis les versions (releases) GitHub du Studio.

Chaque version publiée porte : l'installeur Windows (…-setup.exe), les paquets .deb et .rpm, et SHA256SUMS.
Le paquet installé dépose à côté de l'exécutable un fichier « package-format » (exe, deb ou rpm) : c'est
ce qui dit quel fichier télécharger. Sans lui (lancé depuis les sources), on signale seulement la nouvelle version.
Tout fichier téléchargé est vérifié avec SHA256SUMS avant d'être lancé.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request

from PyQt6.QtCore import QObject, pyqtSignal

from . import VERSION, paths

REPO = "Luigi084/ZEBU-Theme-Studio"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGE = f"https://github.com/{REPO}/releases/latest"
AGENT = f"ZEBU-Theme-Studio/{VERSION}"


def parse(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3]) or (0,)


def package_format():
    if not paths.FROZEN:
        return ""
    try:
        with open(os.path.join(os.path.dirname(sys.executable), "package-format"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def _get(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout)


class Updater(QObject):
    found = pyqtSignal(dict)            # {"version", "notes", "asset", "url", "size", "sums"} ; asset vide : rien à installer
    none = pyqtSignal()                 # déjà à jour
    failed = pyqtSignal(str)
    progress = pyqtSignal(int, int)     # octets reçus, total
    downloaded = pyqtSignal(str)        # chemin du fichier vérifié

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cancel = False

    # ------------------------------------------------------------------ vérifier
    def check(self):
        threading.Thread(target=self._check, daemon=True).start()

    def _check(self):
        try:
            with _get(API) as r:
                rel = json.load(r)
        except Exception as e:                       # hors ligne, GitHub indisponible, aucune version publiée
            self.failed.emit(str(e))
            return
        tag = rel.get("tag_name", "")
        if parse(tag) <= parse(VERSION):
            self.none.emit()
            return
        fmt = package_format()
        suffix = {"exe": "-setup.exe", "deb": ".deb", "rpm": ".rpm"}.get(fmt, "\0")
        assets = rel.get("assets", [])
        asset = next((a for a in assets if a["name"].endswith(suffix)), None)
        sums = next((a for a in assets if a["name"] == "SHA256SUMS"), None)
        info = {"version": tag.lstrip("v"), "notes": rel.get("body") or "", "page": rel.get("html_url") or PAGE,
                "asset": "", "url": "", "size": 0, "sums": ""}
        if asset and sums:
            info.update(asset=asset["name"], url=asset["browser_download_url"], size=asset.get("size", 0),
                        sums=sums["browser_download_url"])
        self.found.emit(info)

    # ------------------------------------------------------------------ télécharger
    def download(self, info):
        self.cancel = False
        threading.Thread(target=self._download, args=(info,), daemon=True).start()

    def _download(self, info):
        try:
            with _get(info["sums"]) as r:
                sums = r.read().decode("utf-8", "replace")
            want = next((ln.split()[0].lower() for ln in sums.splitlines()
                         if ln.split() and ln.split()[-1].lstrip("*") == info["asset"]), "")
            if not re.fullmatch(r"[0-9a-f]{64}", want):
                raise ValueError("SHA256SUMS : " + info["asset"] + " ?")
            folder = tempfile.mkdtemp(prefix="zebu-studio-maj-")
            path = os.path.join(folder, info["asset"])
            h, done = hashlib.sha256(), 0
            with _get(info["url"], timeout=30) as r, open(path, "wb") as f:
                total = int(r.headers.get("Content-Length") or info["size"] or 0)
                while True:
                    if self.cancel:
                        raise InterruptedError()
                    chunk = r.read(256 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
                    h.update(chunk)
                    done += len(chunk)
                    self.progress.emit(done, total)
            if h.hexdigest() != want:
                os.remove(path)
                raise ValueError("sha256")
            self.downloaded.emit(path)
        except InterruptedError:
            self.failed.emit("")
        except Exception as e:
            self.failed.emit(str(e))


def install_command(path):
    """Commande qui installe le fichier téléchargé, ou [] si on ne sait pas le faire ici."""
    if path.endswith(".exe"):
        return [path, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/update=1"]
    root = ["pkexec"] if shutil.which("pkexec") else []
    if not root:
        return []
    if path.endswith(".deb"):
        return root + ["apt-get", "install", "-y", path] if shutil.which("apt-get") else root + ["dpkg", "-i", path]
    if path.endswith(".rpm"):
        for tool in (["dnf", "install", "-y"], ["zypper", "--non-interactive", "install"], ["rpm", "-U"]):
            if shutil.which(tool[0]):
                return root + tool + [path]
    return []


def manual_command(path):
    if path.endswith(".deb"):
        return f"sudo apt install {path}"
    if path.endswith(".rpm"):
        return f"sudo dnf install {path}"
    return path


def run_linux_install(cmd):
    """Installe (pkexec demande le mot de passe dans sa propre fenêtre). Renvoie (réussi, message)."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)
    return r.returncode == 0, (r.stderr or r.stdout).strip()[-400:]

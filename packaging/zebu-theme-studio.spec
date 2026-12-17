# PyInstaller : pyinstaller packaging/zebu-theme-studio.spec   (depuis la racine du dépôt)
#
# ZEBU Screen (zebu/) et tools/themes.py (themes/) sont copiés tels quels et importés depuis le disque,
# comme dans les sources : le Studio garde ainsi exactement le code du sous-module. Leurs dépendances
# (modules Python) sont relevées ici en lisant leurs « import », pour que PyInstaller les embarque.
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
ZEBU = os.path.join(ROOT, "zebu")
SKIP_DIRS = {".git", ".github", "tests", "docs", "__pycache__", "scripts"}


def tree(src, dest, keep=lambda f: True):
    out = []
    for d, dirs, files in os.walk(src):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        for f in files:
            if keep(f) and not f.endswith(".pyc"):
                out.append((os.path.join(d, f), os.path.join(dest, os.path.relpath(d, src))))
    return out


def imports(*files):
    """Modules importés par ces fichiers, sous-modules compris (« from PIL import Image » → PIL.Image)."""
    import importlib.util
    found = set()
    for p in files:
        with open(p, encoding="utf-8") as f:
            for line in f:
                m = re.match(r"\s*(?:from\s+([A-Za-z_][\w.]*)\s+import\s+\(?([\w ,]+)|import\s+([A-Za-z_][\w.]*))", line)
                if not m:
                    continue
                mod = m.group(1) or m.group(3)
                if mod.startswith(("zscreen", "sim_camera", "PyQt5")):
                    continue
                found.add(mod)
                for name in (m.group(2) or "").replace(" ", "").split(","):
                    try:
                        if name and importlib.util.find_spec(f"{mod}.{name}"):
                            found.add(f"{mod}.{name}")
                    except (ImportError, ValueError):
                        pass
    return sorted(found)


code = [os.path.join(ZEBU, "zscreen", f) for f in os.listdir(os.path.join(ZEBU, "zscreen")) if f.endswith(".py")]
code += [os.path.join(ZEBU, "tools", f) for f in ("sim_moonraker.py", "sim_camera.py")]
code += [os.path.join(ROOT, "themes", "tools", "themes.py")]
hidden = imports(*code)                     # PyQt5 écarté : ZEBU Screen essaie PyQt6 puis PyQt5
hidden += ["PyQt6.QtQml", "PyQt6.QtQuick", "PyQt6.QtNetwork"]
# coffre du système pour le jeton GitHub : keyring trouve ses moteurs par ses métadonnées
from PyInstaller.utils.hooks import collect_submodules, copy_metadata  # noqa: E402
hidden += collect_submodules("keyring.backends")

datas = tree(ZEBU, "zebu")
datas += [(os.path.join(ROOT, "themes", "tools", "themes.py"), "themes/tools")]
datas += tree(os.path.join(ROOT, "studio", "lang"), "studio/lang")
datas += [(os.path.join(ROOT, "studio", "icon.png"), "studio")]
datas += copy_metadata("keyring")

a = Analysis([os.path.join(ROOT, "zebu_theme_studio.py")], pathex=[ROOT], hiddenimports=hidden, datas=datas,
             excludes=["PyQt5", "tkinter", "cryptography", "PyQt6.QtWebEngineCore", "PyQt6.QtWebEngineWidgets", "PyQt6.Qt3DCore",
                       "PyQt6.QtMultimedia", "PyQt6.QtBluetooth", "PyQt6.QtPdf", "PyQt6.QtSql", "PyQt6.QtTest"])
# Le QML de ZEBU Screen n'importe que QtQuick : tout le reste de Qt (3D, multimédia, contrôles…) est retiré.
SEP = r"[/\\\\]"
DROP = re.compile(r"Qt6?(Quick3D|Multimedia|SpatialAudio|Positioning|Location|Pdf|Sensors|TextToSpeech|RemoteObjects"
                  r"|WebChannel|WebSockets|WebEngine|WebView|Charts|Graphs|DataVisualization|VirtualKeyboard|Designer"
                  r"|Help|Bluetooth|Nfc|SerialPort|SerialBus|Scxml|StateMachine|Test|QuickTest|Sql|Lottie"
                  r"|ShaderTools|QuickControls2|QuickDialogs2|QuickTemplates2|QuickLayouts|QuickEffects|QuickParticles"
                  r"|QuickTimeline|QuickVectorImage|Labs)"
                  r"|qml" + SEP + r"QtQuick" + SEP + r"(Controls|Dialogs|Effects|Layouts|Particles|Timeline|VectorImage"
                  r"|Templates|tooling|NativeStyle|LocalStorage|Pdf|VirtualKeyboard|Scene2D|Scene3D)"
                  r"|qml" + SEP + r"(QtQuick3D|QtMultimedia|QtPositioning|QtLocation|QtSensors|QtTextToSpeech|QtRemoteObjects"
                  r"|QtWebChannel|QtWebSockets|QtTest|Qt5Compat|QtCharts|QtGraphs|QtDataVisualization|Qt3D|QtScxml"
                  r"|QtWebView|QtWebEngine|QtLabs)"
                  r"|plugins" + SEP + r"(sqldrivers|multimedia|position|sensors|texttospeech|webview|designer|qmltooling"
                  r"|canbus|geoservices|printsupport)"
                  r"|lib(FLAC|avcodec|avformat|avutil|swresample|swscale|opus|vorbis|ogg|mp3lame)"
                  # thème GTK de Qt sous Linux : il embarquerait GTK entier ; le Studio a son propre style
                  r"|platformthemes" + SEP + r"libqgtk3|lib(gtk-3|gdk-3|gdk_pixbuf|atk-|atk-bridge|atspi|pango|cairo|epoxy"
                  r"|gio-2|gmodule|gobject|fribidi|thai|datrie|harfbuzz|pixman|graphite2|rsvg|croco|gcrypt|gpg-error|lz4|systemd)")
a.binaries = [b for b in a.binaries if not DROP.search(b[0])]
a.datas = [d for d in a.datas if not DROP.search(d[0])]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="zebu-theme-studio" if sys.platform != "win32" else "ZEBU Theme Studio",
          console=False, icon=os.path.join(SPECPATH, "icon.ico"), upx=False, strip=sys.platform != "win32")
coll = COLLECT(exe, a.binaries, a.datas, name="zebu-theme-studio", upx=False, strip=sys.platform != "win32")

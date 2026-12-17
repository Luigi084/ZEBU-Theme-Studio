# ZEBU Theme Studio

**[Français](#français) · [English](#english)**

---

## Français

Créer, essayer et publier des thèmes pour [ZEBU Screen](https://github.com/Luigi084/ZEBU-Screen), sans écrire de JSON.

L'aperçu est **le vrai ZEBU Screen**, intégré à la fenêtre et relié à une fausse imprimante : ce que vous voyez
est exactement ce que l'imprimante affichera. Les règles de lisibilité viennent de ZEBU Screen lui-même et celles
du catalogue du dépôt [ZEBU-Screen-themes](https://github.com/Luigi084/ZEBU-Screen-themes) : un thème déclaré
« publiable » par le Studio est accepté par le catalogue.

![Fenêtre principale](docs/screenshots/fr-main.png)

Chaque problème de lisibilité s'affiche sous la couleur à modifier, avec un bouton **Corriger** qui garde la teinte
et ajuste seulement la clarté :

![Contrôles](docs/screenshots/fr-checks.png)

![Après « Tout corriger »](docs/screenshots/fr-fixed.png)

### Installer

Sur la page [Versions](https://github.com/Luigi084/ZEBU-Theme-Studio/releases/latest) :

| Système | Fichier | |
|---|---|---|
| Windows 10 / 11 | `ZEBU-Theme-Studio-…-setup.exe` | double-clic ; pas besoin d'être administrateur |
| Debian, Ubuntu, Mint… | `zebu-theme-studio_…_amd64.deb` | `sudo apt install ./zebu-theme-studio_*_amd64.deb` |
| Fedora, openSUSE… | `zebu-theme-studio-…x86_64.rpm` | `sudo dnf install ./zebu-theme-studio-*.x86_64.rpm` |

Le Studio vérifie au démarrage s'il existe une nouvelle version et propose de l'installer (le fichier est vérifié
avec `SHA256SUMS` avant d'être lancé). Réglage dans **Aide**.

Windows peut afficher « Windows a protégé votre ordinateur » : l'installeur n'est pas signé. Cliquer sur
**Informations complémentaires**, puis **Exécuter quand même**.

### Langues

Français, English, Deutsch, Español, Italiano, Português (menu **Langue**). Les traductions sont dans
`packaging/translations.py`, d'où `python packaging/translations.py` fabrique `studio/lang/*.json`.

### Depuis les sources

Python 3.11 ou plus.

```
git clone --recurse-submodules https://github.com/Luigi084/ZEBU-Theme-Studio.git
cd ZEBU-Theme-Studio
python -m pip install -r requirements.txt
python zebu_theme_studio.py
```

Sous-modules : `zebu/` (ZEBU Screen, fixé sur une version) et `themes/` (le dépôt de thèmes).

### Publier une version (mainteneur)

1. Changer `VERSION` dans `studio/__init__.py`, committer.
2. `git tag v0.2.0` puis `git push origin v0.2.0`.

GitHub Actions fabrique l'installeur Windows, le `.deb`, le `.rpm` et `SHA256SUMS`, puis crée la version.
Les captures du README se refont avec `python tools/screenshots.py fr en`.

### Avancement

- [x] Fenêtre, aperçu intégré, trois couleurs, pipette, contrôles et corrections
- [x] Installeurs Windows, `.deb`, `.rpm` et mise à jour automatique
- [x] Six langues
- [ ] Toutes les clés et « Auto », annuler / rétablir, enregistrer / ouvrir
- [ ] Image et motifs de fond
- [ ] Catalogue, publication, export, installation sur l'imprimante

---

## English

Create, try and publish themes for [ZEBU Screen](https://github.com/Luigi084/ZEBU-Screen) without writing JSON.

The preview is **the real ZEBU Screen**, embedded in the window and connected to a simulated printer: what you see
is exactly what the printer will show. Readability rules come from ZEBU Screen itself and catalog rules from
[ZEBU-Screen-themes](https://github.com/Luigi084/ZEBU-Screen-themes): a theme the Studio calls “ready for the
catalog” is accepted by the catalog.

![Main window](docs/screenshots/en-main.png)

Each readability problem shows under the color to change, with a **Fix** button that keeps the hue and only
adjusts the lightness:

![Checks](docs/screenshots/en-checks.png)

![After “Fix everything”](docs/screenshots/en-fixed.png)

### Install

From the [Releases](https://github.com/Luigi084/ZEBU-Theme-Studio/releases/latest) page:

| System | File | |
|---|---|---|
| Windows 10 / 11 | `ZEBU-Theme-Studio-…-setup.exe` | double-click; no administrator rights needed |
| Debian, Ubuntu, Mint… | `zebu-theme-studio_…_amd64.deb` | `sudo apt install ./zebu-theme-studio_*_amd64.deb` |
| Fedora, openSUSE… | `zebu-theme-studio-…x86_64.rpm` | `sudo dnf install ./zebu-theme-studio-*.x86_64.rpm` |

At startup the Studio checks for a new version and offers to install it (the file is checked against
`SHA256SUMS` before it runs). Setting in **Help**.

Windows may show “Windows protected your PC”: the installer is not signed. Click **More info**, then **Run anyway**.

### Languages

Français, English, Deutsch, Español, Italiano, Português (**Language** menu). Translations live in
`packaging/translations.py`; `python packaging/translations.py` writes `studio/lang/*.json`.

### From source

Python 3.11 or later.

```
git clone --recurse-submodules https://github.com/Luigi084/ZEBU-Theme-Studio.git
cd ZEBU-Theme-Studio
python -m pip install -r requirements.txt
python zebu_theme_studio.py
```

## Licence / License

GPL-3.0, comme ZEBU Screen qu'il intègre / like ZEBU Screen, which it embeds.

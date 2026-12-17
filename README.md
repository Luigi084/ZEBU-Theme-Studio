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

### Fonds : uni, carbone, textures en relief, image

Sept textures en relief, dans la couleur de fond du thème : dégradé, alu brossé, tôle antidérapante, bois, béton,
nid d'abeille, carbone tressé. Curseurs relief, taille, luminosité, flou, et bouton **Corriger** quand le texte
se lit mal sur le fond. On peut aussi prendre sa propre image : le Studio la redimensionne, la convertit et la
compresse sous la limite du catalogue.

Le dégradé, la tôle, le nid d'abeille et le carbone tressé sont **dessinés par ZEBU Screen lui-même** à partir de
la version 1.11 (clé `pattern`) : nets à toutes les tailles d'écran. Le Studio y joint la même image, dessinée par
le même code, pour les versions plus anciennes. Les autres textures sont enregistrées en image (`background.jpg`).

![Nid d'abeille](docs/screenshots/fr-honeycomb.png)

![Tôle antidérapante](docs/screenshots/fr-treadplate.png)

![Bois](docs/screenshots/fr-wood.png)

### Publier dans le catalogue

Bouton **Publier…** (section Catalogue), actif quand le thème est publiable. Le Studio vérifie le catalogue (nom ou
identifiant déjà pris, nouvelle version d'un thème déjà publié), montre exactement ce qui part, puis :

1. connexion à GitHub par un code à taper sur `github.com/login/device` (pas de mot de passe dans le Studio ; droit
   demandé : `public_repo` ; le jeton est rangé dans le coffre de Windows ou de KDE/GNOME) ;
2. copie du dépôt de thèmes sur votre compte, branche `theme/<identifiant>`, un seul commit avec `theme.json` et l'image ;
3. proposition (*pull request*) au dépôt [ZEBU-Screen-themes](https://github.com/Luigi084/ZEBU-Screen-themes).

La section **Mes propositions** suit chacune : contrôle en cours, à corriger (avec le motif), en attente d'accord,
acceptée. Renvoyer un thème met à jour sa proposition ouverte ; modifier un thème accepté le propose en version
suivante. Rien n'est jamais écrit directement dans le catalogue. Déconnexion : **Fichier > Se déconnecter de GitHub**.

![Publier](docs/screenshots/fr-publish.png)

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

Sous-modules : `zebu/` (ZEBU Screen 1.11.0 ou plus, fixé sur une version) et `themes/` (le dépôt de thèmes).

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
- [x] Textures et motifs de fond (natifs dans ZEBU Screen 1.11), image personnelle
- [x] Publication dans le catalogue, avec suivi des propositions
- [ ] Catalogue en ligne, export, installation sur l'imprimante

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

### Backgrounds: plain, carbon, textures with relief, picture

Seven textures with relief, in the theme's background color: gradient, brushed aluminium, anti-slip plate, wood,
concrete, honeycomb, carbon weave. Sliders for relief, size, brightness and blur, and a **Fix** button when text is
hard to read on the background. You can also use your own picture: the Studio resizes, converts and compresses it
under the catalog limit.

Gradient, anti-slip plate, honeycomb and carbon weave are **drawn by ZEBU Screen itself** from version 1.11 on
(`pattern` key): sharp on every screen size. The Studio adds the same picture, drawn by the same code, for older
versions. The other textures are saved as a picture (`background.jpg`).

![Honeycomb](docs/screenshots/en-honeycomb.png)

![Anti-slip plate](docs/screenshots/en-treadplate.png)

![Wood](docs/screenshots/en-wood.png)

### Publish to the catalog

**Publish…** button (Catalog section), enabled when the theme is ready. The Studio checks the catalog (name or
identifier already taken, new version of a published theme), shows exactly what will be sent, then:

1. signs in to GitHub with a code typed on `github.com/login/device` (no password in the Studio; permission asked:
   `public_repo`; the token is kept in the Windows or KDE/GNOME keyring);
2. copies the themes repository to your account, branch `theme/<identifier>`, one commit with `theme.json` and the picture;
3. opens a pull request to [ZEBU-Screen-themes](https://github.com/Luigi084/ZEBU-Screen-themes).

**My proposals** follows each one: check running, to be fixed (with the reason), waiting for approval, accepted.
Sending a theme again updates its open proposal; changing an accepted theme proposes the next version. Nothing is
ever written directly to the catalog. Sign out: **File > Sign out of GitHub**.

![Publish](docs/screenshots/en-publish.png)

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

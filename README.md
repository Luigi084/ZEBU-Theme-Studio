# ZEBU Theme Studio

Créer, essayer et publier des thèmes pour [ZEBU Screen](https://github.com/Luigi084/ZEBU-Screen), sans écrire de JSON.

L'aperçu est le vrai ZEBU Screen, intégré à la fenêtre et relié à une fausse imprimante. Les contrôles de
lisibilité viennent de ZEBU Screen (`zscreen/theme.py`) et ceux du catalogue du dépôt
[ZEBU-Screen-themes](https://github.com/Luigi084/ZEBU-Screen-themes) (`tools/themes.py`) : le Studio ne recopie
aucune règle.

## État : étape 1

- Fenêtre, aperçu intégré (page, taille, état de la fausse imprimante).
- Nom, auteur, les trois couleurs principales : sélecteur, champ `#rrggbb`, pipette.
- Contrôles à côté du réglage concerné, bouton **Corriger** (même teinte, clarté la plus proche),
  **Tout corriger**, verdict du catalogue.

À venir : toutes les clés et « Auto », annuler / rétablir, enregistrer / ouvrir, image de fond, catalogue,
publication, export, installation sur l'imprimante, exe Windows.

## Lancer depuis les sources

Python 3.11 ou plus.

```
git clone --recurse-submodules https://github.com/Luigi084/ZEBU-Theme-Studio.git
cd ZEBU-Theme-Studio
python -m pip install -r requirements.txt
python zebu_theme_studio.py
```

Les sous-modules : `zebu/` (ZEBU Screen, fixé sur une version) et `themes/` (le dépôt de thèmes).

## Licence

GPL-3.0, comme ZEBU Screen qu'il intègre.

---

# ZEBU Theme Studio (English)

Create, try and publish themes for ZEBU Screen without writing JSON. The preview is the real ZEBU Screen,
connected to a simulated printer. Run from source as shown above. GPL-3.0.

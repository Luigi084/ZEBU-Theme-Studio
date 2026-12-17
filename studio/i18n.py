"""Français / anglais. Le texte français sert de clé ; l'anglais est dans EN."""
LANG = "fr"

EN = {
    # fenêtre
    "Fichier": "File",
    "Quitter": "Quit",
    "Langue": "Language",
    "Aide": "Help",
    "À propos": "About",
    "La langue changera au prochain démarrage du Studio.": "The language will change the next time the Studio starts.",
    "Relancer maintenant": "Restart now",
    "Plus tard": "Later",
    # réglages
    "Thème": "Theme",
    "Nom": "Name",
    "Auteur": "Author",
    "Nom du thème, tel qu'il apparaîtra sur l'écran": "Theme name, as shown on the screen",
    "Votre nom ou pseudo": "Your name or nickname",
    "Identifiant : %1": "Identifier: %1",
    "Couleurs": "Colors",
    "Fond": "Background",
    "Fond de l'écran": "Screen background",
    "Texte": "Text",
    "Textes et chiffres": "Text and figures",
    "Accent": "Accent",
    "Bouton principal, choix actif, progression": "Main button, active choice, progress",
    "Choisir la couleur": "Pick the color",
    "Pipette : prendre une couleur à l'écran": "Eyedropper: pick a color on the screen",
    "Corriger": "Fix",
    "Tout corriger": "Fix everything",
    "Catalogue": "Catalog",
    "Publiable dans le catalogue": "Ready for the catalog",
    "Utilisable chez soi, pas encore publiable": "Usable at home, not yet publishable",
    "Pas encore utilisable": "Not usable yet",
    "Contrôle du catalogue indisponible (sous-module « themes » absent)": "Catalog check unavailable (“themes” submodule missing)",
    "Couleurs d'état": "Status colors",
    "Remettre en automatique": "Back to automatic",
    "Auto": "Auto",
    "Fichier theme.json": "theme.json file",
    "Seules les valeurs réglées sont écrites.": "Only the values you set are written.",
    "Clic : prendre la couleur — Échap : annuler": "Click: pick the color — Esc: cancel",
    "%1 sur %2 : contraste %3, il faut %4": "%1 on %2: contrast %3, needs %4",
    "Aucune couleur lisible avec cette teinte": "No readable color with this hue",
    "« %1 » : 2 à 24 caractères": "“%1”: 2 to 24 characters",
    "2 à 30 caractères": "2 to 30 characters",
    "2 à 24 caractères": "2 to 24 characters",
    "Ce nom donne l'identifiant d'un thème fourni avec ZEBU Screen : choisissez-en un autre.":
        "This name gives the identifier of a theme shipped with ZEBU Screen: pick another one.",
    "Le nom doit contenir au moins deux lettres ou chiffres.": "The name needs at least two letters or digits.",
    # aperçu
    "Page": "Page",
    "Taille": "Size",
    "État": "State",
    "Prête": "Ready",
    "Impression": "Printing",
    "Pause": "Paused",
    "Arrêt d'urgence": "Emergency stop",
    "Démarrage de la fausse imprimante…": "Starting the simulated printer…",
    "La fausse imprimante n'a pas démarré : %1": "The simulated printer did not start: %1",
    "Aperçu": "Preview",
    "portrait": "portrait",
    # couleurs, pour les messages de contraste
    "fond": "background",
    "panneaux": "panels",
    "boutons": "buttons",
    "traits": "lines",
    "texte": "text",
    "texte secondaire": "secondary text",
    "accent": "accent",
    "texte sur accent": "text on accent",
    "chauffe": "heating",
    "prêt": "ready",
    "attention": "warning",
    "erreur": "error",
    # erreurs
    "Sous-module manquant": "Missing submodule",
    "ZEBU Theme Studio s'appuie sur ZEBU Screen %1. Licence GPL-3.0.":
        "ZEBU Theme Studio is built on ZEBU Screen %1. GPL-3.0 license.",
}


def use(lang):
    global LANG
    LANG = "en" if lang == "en" else "fr"


def tr(text, *args):
    out = EN.get(text, text) if LANG == "en" else text
    for i, a in enumerate(args, 1):
        out = out.replace(f"%{i}", str(a))
    return out


def number(x, digits=1):
    s = f"{x:.{digits}f}"
    return s.replace(".", ",") if LANG == "fr" else s

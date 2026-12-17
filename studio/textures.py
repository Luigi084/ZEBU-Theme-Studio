"""Textures de fond générées : un relief (carte de hauteur) éclairé, dans la couleur de fond du thème.

Le résultat est une image ordinaire (background.jpg) : ZEBU Screen et le catalogue n'ont rien à connaître
de plus. Deux temps, pour que les réglages de lisibilité soient instantanés :
- base(kind, bg, relief, scale) : la texture elle-même (le plus long, ~0,1 à 0,3 s) ;
- finish(base, light, blur)     : luminosité et flou, appliqués à la base.
Tout est déterministe (graine fixe) : la même texture redonne exactement le même fichier.
"""
import io
import math

import numpy as np
from PIL import Image, ImageFilter

SIZE = 1280                       # carré : recadré au centre sur l'écran, en paysage comme en portrait
MAX_BYTES = 1000 * 1024           # le catalogue accepte 1 Mo au plus
KINDS = ["gradient", "brushed", "treadplate", "wood", "concrete", "honeycomb", "carbon3d"]
LABELS = {"gradient": "Gradient", "brushed": "Brushed aluminium", "treadplate": "Anti-slip plate",
          "wood": "Wood", "concrete": "Concrete", "honeycomb": "Honeycomb", "carbon3d": "Carbon weave"}
DEFAULTS = {"relief": 0.5, "scale": 1.0, "light": 0.0, "blur": 0.0}


# ---------------------------------------------------------------- outils

def _rgb(c):
    return np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float32)


def _noise(n, cells, rng, aspect=(1, 1)):
    """Bruit lisse n×n : une grille aléatoire de cells cases agrandie (bicubique). Valeurs autour de 0."""
    h, w = max(2, int(cells * aspect[0])), max(2, int(cells * aspect[1]))
    small = rng.random((h, w)).astype(np.float32)
    img = Image.fromarray(small, mode="F").resize((n, n), Image.BICUBIC)
    return np.asarray(img, dtype=np.float32) - 0.5


def _fbm(n, cells, rng, octaves=5, aspect=(1, 1)):
    out, amp, total = np.zeros((n, n), np.float32), 1.0, 0.0
    for _ in range(octaves):
        out += amp * _noise(n, cells, rng, aspect)
        total += amp
        amp *= 0.5
        cells *= 2
    return out / total


def _box(a, r, axis):
    if r < 1:
        return a
    pad = [(0, 0), (0, 0)]
    pad[axis] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad, mode="wrap"), axis=axis, dtype=np.float64)
    hi = np.take(c, range(2 * r + 1, c.shape[axis]), axis=axis)
    lo = np.take(c, range(0, c.shape[axis] - 2 * r - 1), axis=axis)
    return ((hi - lo) / (2 * r + 1)).astype(np.float32)


def _blur(a, sigma):
    """Flou gaussien approché (trois flous en boîte), le motif se raccorde sur les bords."""
    r = max(1, int(round(sigma * 1.0)))
    for _ in range(3):
        a = _box(_box(a, r, 0), r, 1)
    return a


def _shade(h, strength):
    """Éclairage d'une carte de hauteur (lumière en haut à gauche). 0 = plat, positif = éclairé."""
    gy, gx = np.gradient(h)
    nx, ny = -gx * strength, -gy * strength
    norm = np.sqrt(nx * nx + ny * ny + 1.0)
    lx, ly, lz = -0.55, -0.55, 0.63                    # direction de la lumière, normalisée
    lam = (nx * lx + ny * ly + lz) / norm
    return lam - lz                                     # 0 sur une surface plane


def _paint(bg, value):
    """value : écart de clarté (-1 … 1) autour de la couleur de fond. On éclaircit vers le blanc
    et on assombrit vers le noir, ce qui garde la teinte."""
    c = _rgb(bg)
    v = np.clip(value, -1, 1)[..., None]
    up = c + (255.0 - c) * v
    down = c * (1.0 + v)
    return np.where(v > 0, up, down)


# ---------------------------------------------------------------- textures

def _gradient(n, rng, relief, scale):
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n
    t = (x * 0.35 + y) / 1.35                            # légèrement en diagonale
    v = (0.5 - t) * (0.10 + 0.40 * relief)
    v += _noise(n, n // 2, rng) * 0.012                 # grain fin : évite les bandes en JPEG
    return v


def _brushed(n, rng, relief, scale):
    """Stries très fines et serrées, plus un reflet diagonal large."""
    fine = _noise(n, n / scale, rng, aspect=(1, 6 / n)) * 1.0           # une strie par ligne de pixels
    mid = _noise(n, n / 4 / scale, rng, aspect=(1, 10 / n * 4)) * 0.7
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n
    sheen = np.exp(-((x * 0.6 + y - 0.55) ** 2) / 0.05) * 0.5 - 0.15
    return (fine * 0.16 + mid * 0.10 + sheen * 0.16) * (0.3 + 1.4 * relief)


def _treadplate(n, rng, relief, scale):
    p = 64 * scale * n / SIZE                            # pas du motif, en pixels
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    ci, cj = np.floor(x / p), np.floor(y / p)
    u, v = (x / p - ci - 0.5), (y / p - cj - 0.5)
    ang = np.where((ci + cj) % 2 == 0, math.pi / 4, -math.pi / 4)      # larmes alternées
    ca, sa = np.cos(ang), np.sin(ang)
    a, b = u * ca + v * sa, -u * sa + v * ca
    h = np.clip(1 - (a / 0.36) ** 2 - (b / 0.10) ** 2, 0, 1) ** 0.6
    h = _blur(h.astype(np.float32), 1.2 * n / SIZE)
    base = _noise(n, 300, rng, aspect=(1, 0.03)) * 0.05                # tôle légèrement brossée
    return _shade(h * 6.0 * SIZE / n, 1.0) * (0.35 + 1.0 * relief) + base


def _wood(n, rng, relief, scale):
    """Parquet : planches décalées, veinage fin qui ondule doucement, joints sombres."""
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n
    plank = 0.125 * scale
    row = np.floor(y / plank)
    offs = (rng.random(64) * 50).astype(np.float32)
    warp = _fbm(n, 3, rng, 3, aspect=(1, 0.5)) * 1.2
    knots = _fbm(n, 10, rng, 3) * 0.6
    phase = (y / plank) * 18 + warp * 8 + knots * 3 + offs[row.astype(int) % 64]
    grain = np.sin(phase * math.pi) ** 2 * np.sign(np.sin(phase * math.pi))
    fine = _noise(n, n / 2, rng, aspect=(1, 6 / n * 2))
    v = grain * 0.07 + fine * 0.10
    edge = np.minimum((y / plank) % 1.0, 1 - (y / plank) % 1.0) * plank * n
    v -= np.exp(-(edge / 1.4) ** 2) * 0.35
    jx = (x * 2.2 + row * 0.413) % 1.0
    v -= np.exp(-((np.minimum(jx, 1 - jx) * n / 2.2) / 1.4) ** 2) * 0.30
    tone = (rng.random(64).astype(np.float32) - 0.5)[row.astype(int) % 64] * 0.10    # planches de teintes voisines
    return (v + tone) * (0.4 + 1.2 * relief)


def _concrete(n, rng, relief, scale):
    """Béton : nuages discrets, grain serré, petites bulles."""
    clouds = _fbm(n, 6 / scale, rng, 4) * 0.35
    grit = _noise(n, n / 2.5 / scale, rng) * 0.9 + _noise(n, n / 6 / scale, rng) * 0.5
    pores = (rng.random((n, n)) > 0.9985).astype(np.float32)
    pores = _blur(pores, 1.5 * scale * n / SIZE) * 12
    h = grit * 0.5 + clouds - pores
    v = _shade(h * 4, 1.0) * 0.6 + clouds * 0.5 + grit * 0.08 - pores * 0.4
    return v * (0.3 + 1.0 * relief)


def _honeycomb(n, rng, relief, scale):
    """Nid d'abeille : alvéoles hexagonales en relief, bords biseautés."""
    r = 40 * scale * n / SIZE                            # rayon (centre → sommet)
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    w, hh = math.sqrt(3) * r, 1.5 * r
    best = np.full((n, n), 1e9, np.float32)
    dx_b = np.zeros((n, n), np.float32)
    dy_b = np.zeros((n, n), np.float32)
    for oy, ox in ((0, 0), (hh, w / 2)):
        cy = np.round((y - oy) / (2 * hh)) * 2 * hh + oy
        cx = np.round((x - ox) / w) * w + ox
        d = np.hypot(x - cx, y - cy)
        m = d < best
        best = np.where(m, d, best)
        dx_b = np.where(m, x - cx, dx_b)
        dy_b = np.where(m, y - cy, dy_b)
    ax, ay = np.abs(dx_b), np.abs(dy_b)
    hexd = np.maximum(ax, 0.5 * ax + 0.8660254 * ay) / (0.8660254 * r)   # 1 sur le bord de l'alvéole
    h = np.clip((0.90 - hexd) / 0.16, 0, 1)
    h = h * h * (3 - 2 * h)
    return _shade(h * 8.0 * SIZE / n, 1.0) * (0.3 + 1.0 * relief) - (1 - h) * 0.12 + _noise(n, 200, rng) * 0.02


def _carbon3d(n, rng, relief, scale):
    p = 16 * scale * n / SIZE                            # largeur d'une mèche
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    i, j = np.floor(x / p), np.floor(y / p)
    u, v = x / p - i, y / p - j
    horiz = ((i + j) % 4) < 2                            # sergé 2/2, comme le carbone de ZEBU Screen
    along = np.where(horiz, u, v)
    across = np.where(horiz, v, u)
    h = np.sin(across * math.pi) * 0.8 + np.sin(along * math.pi) * 0.2
    fibers = np.where(horiz, _noise(n, 500, rng, aspect=(1, 0.05)), _noise(n, 500, rng, aspect=(0.05, 1)))
    lit = _shade(h * 3.0 * SIZE / n, 1.0)
    tone = np.where(horiz, 0.05, -0.08)
    return (lit * 0.6 + tone + fibers * 0.15) * (0.4 + 1.2 * relief)


MAKERS = {"gradient": _gradient, "brushed": _brushed, "treadplate": _treadplate, "wood": _wood,
          "concrete": _concrete, "honeycomb": _honeycomb, "carbon3d": _carbon3d}


# ---------------------------------------------------------------- assemblage

def base(kind, bg, relief=0.5, scale=1.0, n=SIZE):
    """Texture (image PIL RGB, n×n) dans la couleur de fond."""
    rng = np.random.default_rng(1234 + KINDS.index(kind))
    v = MAKERS[kind](n, rng, float(relief), float(scale))
    arr = np.clip(_paint(bg, v), 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB")


def fit_image(path):
    """Image de l'utilisateur → RGB, côtés ramenés entre 480 et 1920 pixels, transparence posée sur du noir."""
    im = Image.open(path)
    im.load()
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        flat = Image.new("RGB", im.size, (0, 0, 0))
        flat.paste(im, mask=im.split()[-1])
        im = flat
    im = im.convert("RGB")
    k = min(1.0, 1920 / max(im.size))
    if min(im.size) * k < 480:
        k = 480 / min(im.size)
    if k != 1.0:
        im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    if max(im.size) > 1920:                              # image très allongée : recadrer au centre
        w, h = min(im.width, 1920), min(im.height, 1920)
        l, t = (im.width - w) // 2, (im.height - h) // 2
        im = im.crop((l, t, l + w, t + h))
    return im


def finish(im, light=0.0, blur=0.0):
    """light : -1 (plus sombre) … +1 (plus clair) ; blur : 0 … 1."""
    if blur > 0:
        im = im.filter(ImageFilter.GaussianBlur(blur * 12))
    if light:
        a = np.asarray(im, dtype=np.float32)
        a = a + (255 - a) * light if light > 0 else a * (1 + light)
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")
    return im


def encode(im):
    """JPEG de moins de 1 Mo : la qualité baisse jusqu'à ce que ça tienne."""
    for q in (90, 86, 82, 78, 74, 70, 65, 60, 55, 50):
        b = io.BytesIO()
        im.save(b, "JPEG", quality=q, optimize=True, progressive=True)
        if b.tell() <= MAX_BYTES:
            return b.getvalue()
    raise ValueError("image trop lourde")

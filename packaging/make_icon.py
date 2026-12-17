"""Fabrique l'icône du Studio (PNG et ICO) : python packaging/make_icon.py"""
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
S = 1024
im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
d.rounded_rectangle((40, 40, S - 40, S - 40), 210, fill="#1c2024")
d.rounded_rectangle((40, 40, S - 40, S - 40), 210, outline="#33393f", width=14)
# trois nuanciers en éventail : fond, texte, accent
for i, (col, ang) in enumerate((("#ff8b3d", 18), ("#4fb3e8", 0), ("#43d9a4", -18))):
    card = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    c = ImageDraw.Draw(card)
    c.rounded_rectangle((372, 170, 652, 830), 46, fill=col)
    c.rounded_rectangle((372, 690, 652, 830), 46, fill="#f2f4f3")
    c.rectangle((372, 690, 652, 740), fill="#f2f4f3")
    c.ellipse((486, 735, 538, 787), fill="#1c2024")
    card = card.rotate(ang, resample=Image.BICUBIC, center=(512, 760))
    im.alpha_composite(card)
big = im.resize((512, 512), Image.LANCZOS)
big.resize((256, 256), Image.LANCZOS).save(os.path.join(HERE, "icon.png"))
big.save(os.path.join(HERE, "icon-512.png"))
im.resize((256, 256), Image.LANCZOS).save(os.path.join(HERE, "icon.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

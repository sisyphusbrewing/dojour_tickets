"""James Stanley at Zanies Chicago (Tue Jan 5 2027, 7 PM, 21+) ad images for the Sisyphus Comedy page, 4:5 and 1:1.

Usage: python3 ads/make_james_stanley_zanies_ads.py <out_dir>
James asked for this one himself (email to Sam, Dec 27 2026); Sam OKed $100 on Dec 28.
It is another club's show, so there is no Sisyphus logo and no Sisyphus blue: cream, charcoal
and a brick red band. The face sits in the vertical middle so no Meta crop cuts it off.
Photo: press photo from jamesstanleycomedy.com (ads/james-stanley/source-press-photo.jpg).
Show facts are from chicago.zanies.com (doors 6, show 7, 21 and up, 1548 N Wells St).
"""
import os
import sys
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "..", "posters", "fonts")
F = lambda name, size: ImageFont.truetype(f"{FONTS}/{name}.ttf", size)
CREAM, DARK, RED, SOFT = (244, 236, 222), (34, 32, 31), (176, 52, 38), (120, 112, 104)
photo = Image.open(os.path.join(HERE, "james-stanley", "source-press-photo.jpg")).convert("RGB")


def spaced(d, cx, y, text, font, fill, sp):
    """Draw one centered line with a little space between the letters."""
    ws = [d.textlength(c, font=font) for c in text]
    x = cx - (sum(ws) + sp * (len(text) - 1)) / 2
    for c, w in zip(text, ws):
        d.text((x, y), c, font=font, fill=fill)
        x += w + sp


def fit(d, text, name, size, sp, max_w):
    """Largest font size up to `size` that keeps the line inside max_w."""
    while size > 20:
        f = F(name, size)
        if sum(d.textlength(c, font=f) for c in text) + sp * (len(text) - 1) <= max_w:
            return f
        size -= 2
    return F(name, size)


def make(w, h, kicker):
    tall = h > w
    img = Image.new("RGB", (w, h), CREAM)
    d = ImageDraw.Draw(img)
    top = 270 if tall else 200          # cream header: city and date
    ph = 640 if tall else 560           # photo strip, face in the middle of the picture
    spaced(d, w / 2, 46 if tall else 34, "ONE NIGHT IN CHICAGO", F("JosefinSans-Bold", 46 if tall else 38), RED, 8)
    big = "TUE JAN 5 · 7 PM"
    spaced(d, w / 2, 120 if tall else 92, big, fit(d, big, "JosefinSans-Bold", 112 if tall else 84, 8, w - 110), DARK, 8)
    p = photo.resize((w, w), Image.LANCZOS)
    y0 = int(w * 0.385 - ph * 0.50)
    img.paste(p.crop((0, y0, w, y0 + ph)), (0, top))
    # tilted brick band with the name, overlapping the bottom of the photo
    by, bh, tilt = top + ph - 70, 170 if tall else 140, 26
    d.polygon([(0, by + tilt), (w, by), (w, by + bh), (0, by + bh + tilt)], fill=RED)
    d.polygon([(0, by + bh + tilt), (w, by + bh), (w, h), (0, h)], fill=CREAM)
    name = "JAMES STANLEY"
    spaced(d, w / 2, by + (38 if tall else 30), name, fit(d, name, "JosefinSans-Bold", 110 if tall else 92, 10, w - 90), CREAM, 10)
    y = by + bh + tilt + (26 if tall else 14)
    spaced(d, w / 2, y, "ZANIES COMEDY CLUB", F("JosefinSans-Bold", 60 if tall else 50), DARK, 7)
    y += 80 if tall else 62
    spaced(d, w / 2, y, "1548 N WELLS ST · DOORS 6 · 21+", F("JosefinSans-SemiBold", 36 if tall else 32), SOFT, 4)
    y += 70 if tall else 56
    spaced(d, w / 2, y, kicker, F("JosefinSans-Bold", 46 if tall else 36), RED, 6)
    return img


if __name__ == "__main__":
    out = sys.argv[1]
    K = "ON LOAN FROM MINNESOTA"
    make(1080, 1350, K).save(f"{out}/james-stanley-zanies-4x5.jpg", quality=92)
    make(1080, 1080, K).save(f"{out}/james-stanley-zanies-1x1.jpg", quality=92)

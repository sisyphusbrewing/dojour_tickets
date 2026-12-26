"""Nathan Lund's listing photo was taken at another club, with that club's neon
sign over his shoulder. This paints the sign out with curtain from beside it, so
the ad shows only him. Usage: python3 clean_photo.py listing-photo.jpg photo-clean.jpg"""
import sys
from PIL import Image, ImageFilter, ImageDraw

src, out = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB")
# The sign sits in this box (x 570-860, y 470-640). Curtain just below and to
# the right of it (no person in it) is flipped upward to cover it.
x0, y0, x1, y1 = 536, 440, 886, 650
h = y1 - y0
patch = im.crop((x0 + 154, y1 + 4, x1 + 154, y1 + 4 + h)).transpose(Image.FLIP_TOP_BOTTOM)
patch = patch.filter(ImageFilter.GaussianBlur(1.2))
mask = Image.new("L", (x1 - x0, h), 0)
ImageDraw.Draw(mask).rectangle((22, 22, x1 - x0 - 22, h - 4), fill=255)
mask = mask.filter(ImageFilter.GaussianBlur(14))
# keep his cap: nothing left of x=580 below y=622
ImageDraw.Draw(mask).rectangle((0, 622 - y0, 44, h), fill=0)
im.paste(patch, (x0, y0), mask)
im.save(out, quality=95)

"""Fix Shaunak's own flyer for our ads: Saturday is 12/19 (his said 12/18), and
"tickets in my bio" becomes the show time, since the ad runs from our account."""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
src, out = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB"); a = np.asarray(im).astype(float)
y0, y1, x0, x1 = 702, 850, 130, 950
top, bot = a[y0-6:y0].mean(0), a[y1:y1+6].mean(0)
for y in range(y0, y1):
    t = (y - y0) / (y1 - y0)
    a[y, x0:x1] = (top * (1 - t) + bot * t)[x0:x1]
im2 = Image.fromarray(a.astype("uint8"))
# soften the patch edges
patch = im2.crop((x0-20, y0-10, x1+20, y1+10)).filter(ImageFilter.GaussianBlur(5))
mask = Image.new("L", patch.size, 0); ImageDraw.Draw(mask).rectangle((12, 4, patch.width-12, patch.height-4), fill=255)
im2.paste(patch, (x0-20, y0-10), mask.filter(ImageFilter.GaussianBlur(6)))
def line(text, cy, size, stretch=1.18):
    f = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Black.otf", size)
    w = int(ImageDraw.Draw(im2).textlength(text, font=f)) + 40
    layer = Image.new("RGBA", (w, size + 50), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
    d.text((20, 14), text, font=f, fill=(0, 0, 0, 255), stroke_width=6, stroke_fill=(0, 0, 0, 255))
    layer = layer.filter(ImageFilter.GaussianBlur(3)); d = ImageDraw.Draw(layer)
    d.text((20, 10), text, font=f, fill=(255, 255, 255, 255))
    layer = layer.resize((int(w * stretch), layer.height), Image.LANCZOS)
    im2.paste(layer, ((1080 - layer.width) // 2, cy - layer.height // 2), layer)
line("FRIDAY 12/18 & SATURDAY 12/19", 742, 50)
line("8 PM BOTH NIGHTS", 808, 50)
im2.save(out, quality=93)

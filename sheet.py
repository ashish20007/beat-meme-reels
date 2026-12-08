"""sheet.py DIR OUT.jpg — numbered 6-col contact sheet of DIR's images (number = sorted index)."""
import sys, os
from PIL import Image, ImageDraw, ImageFont
d, out = sys.argv[1], sys.argv[2]
fs = sorted(f for f in os.listdir(d) if f.lower().endswith(('.jpg', '.png', '.webp')))
T, C = 200, 6
R = (len(fs) + C - 1) // C
sheet = Image.new('RGB', (T * C, T * R), 'black')
try:
    font = ImageFont.truetype('arialbd.ttf', 22)
except OSError:
    font = ImageFont.load_default(22)
for i, f in enumerate(fs):
    im = Image.open(os.path.join(d, f)).convert('RGB')
    s = min(im.size); im = im.crop(((im.width - s) // 2, (im.height - s) // 2, (im.width + s) // 2, (im.height + s) // 2)).resize((T, T))
    x, y = (i % C) * T, (i // C) * T
    sheet.paste(im, (x, y))
    ImageDraw.Draw(sheet).text((x + 5, y + 3), str(i), fill='yellow', font=font, stroke_width=2, stroke_fill='black')
sheet.save(out, quality=85)

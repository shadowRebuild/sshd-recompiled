import sys, glob, os
from PIL import Image, ImageDraw
# usage : python planche.py <dossier de captures> <motif glob> <sortie.png>
d, pat, out = sys.argv[1], sys.argv[2], sys.argv[3]
files = sorted(glob.glob(os.path.join(d, pat)))
W, H, cols = 384, 216, 4
rows = (len(files) + cols - 1) // cols
sheet = Image.new("RGB", (cols * W, rows * (H + 18)), (24, 24, 24))
dr = ImageDraw.Draw(sheet)
for i, f in enumerate(files):
    x, y = (i % cols) * W, (i // cols) * (H + 18)
    sheet.paste(Image.open(f).convert("RGB").resize((W, H)), (x, y + 18))
    dr.text((x + 4, y + 3), os.path.basename(f), fill=(230, 230, 230))
sheet.save(out)
print(out, len(files), "captures")

import sys, glob, os
from PIL import Image, ImageStat
d = sys.argv[1]
chars = " .:-=+*#%@"
for f in sorted(glob.glob(os.path.join(d, "**", "*.png"), recursive=True)):
    im = Image.open(f).convert("RGB")
    st = ImageStat.Stat(im)
    m = [round(x) for x in st.mean]
    sd = [round(x) for x in st.stddev]
    print(os.path.relpath(f, d), im.size, "moy", m, "ecart", sd)
    g = im.convert("L").resize((24, 8))
    for y in range(8):
        print("   |" + "".join(chars[min(9, g.getpixel((x, y)) * 10 // 256)] for x in range(24)) + "|")

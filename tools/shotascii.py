import sys
from PIL import Image
c = " .:-=+*#%@"
for f in sys.argv[1:]:
    im = Image.open(f).convert("L").resize((110, 40))
    print("=== " + f)
    for y in range(40):
        print("".join(c[min(9, im.getpixel((x, y)) * 10 // 256)] for x in range(110)))

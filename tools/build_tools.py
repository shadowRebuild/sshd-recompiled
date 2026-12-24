import re, sys
src, dst = sys.argv[1], sys.argv[2]
s = open(src, encoding="utf-8").read()
s = re.sub(r"(?m)^~+", lambda m: "    " * len(m.group()), s)
open(dst, "w", encoding="utf-8").write(s)

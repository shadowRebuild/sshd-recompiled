p = r"analysis\tools\patch_movie_vtables.src"
s = open(p, encoding="utf-8").read()
n = s.count("\\n~wr64")
s = s.replace("\\n~wr64", "\\n" + " " * 4 + "wr64")
open(p, "w", encoding="utf-8").write(s)
print("remplacements", n)

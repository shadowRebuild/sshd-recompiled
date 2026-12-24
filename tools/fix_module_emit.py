p = r"<RECOMPIA>\recomp\nxrecomp\module_emit.py"
s = open(p, encoding="utf-8").read()
old = "[(a, 'h_%s' % n) for a, n in env.overrides.items()]"
new = "[(a, 'h_%s' % n) for a, n in env.overrides.items() if env.base <= a < env.text_hi]   # sshd: seulement les overrides de ce module"
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new)
old2 = "if a not in env.overrides]"
assert s.count(old2) == 1, s.count(old2)
open(p, "w", encoding="utf-8").write(s)
print("module_emit.py corrige")

p = r"<WORK>\sshd-recomp\src\sshd_main.cpp"
s = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
decl = "const nxrt::play::GameDefaults* sshd_play_defaults();   // sshd_controls.cpp : touches clavier et souris par defaut" + nl
assert s.count(decl) == 1
s = s.replace(decl + nl, "", 1) if s.count(decl + nl) == 1 else s.replace(decl, "", 1)
a = "namespace {"
i = s.find(a)
assert i > 0
s = s[:i] + decl + nl + s[i:]
open(p, "w", encoding="utf-8", newline="").write(s)
print("ok", s.count("sshd_play_defaults"))

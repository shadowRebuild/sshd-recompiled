p = r"<WORK>\sshd-recomp\src\sshd_controls.cpp"
s = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
if "label_abxy" not in s:
    s = s.replace("[meta]" + nl + "defaults_rev = 1", "[meta]" + nl + "defaults_rev = 2", 1)
    a = "[display]" + nl + "fps_limit = 60" + nl
    assert s.count(a) == 1
    s = s.replace(a, a + nl
        + "[pad]" + nl
        + "label_abxy = 1" + nl + nl
 + "[padmap]" + nl
 + "touchpad = MINUS" + nl)
    b = " g.defaults_rev = 1;"
    assert s.count(b) == 1
    s = s.replace(b, "        g.defaults_rev = 2;" + nl + "        g.changes = kChanges;" + nl
    + "        g.change_count = sizeof kChanges / sizeof kChanges[0];")
    c = "const nxrt::play::GameDefaults* sshd_play_defaults() {"
    assert s.count(c) == 1
    s = s.replace(c, "// Revision 2 : manettes PS4 / Xbox lues par l'etiquette (Xbox A = A, Croix = A, Rond = B, Carre = X, Triangle = Y) ;" + nl
    + "// un controls.ini encore sur l'ancienne valeur d'usine (0) passe a 1, un choix du joueur reste." + nl
    + "constexpr nxrt::play::GameDefaultChange kChanges[] = {" + nl
    + "    {2, \"pad\", \"label_abxy\", \"0\", \"1\"}," + nl
    + "};" + nl + nl + c)
    s = s.replace("// Les manettes gardent la disposition de la console.",
     "// Manettes PS4 / Xbox (revision 2) : boutons A B X Y lus par l'etiquette (Croix = A, Rond = B, Carre = X, Triangle = Y) ;" + nl
     + "// L1/LB = L, R1/RB = R, L2/LT = ZL, R2/RT = ZR, Options/Menu = +, Share/Vue = -, pave tactile PS4 = - (carte), L3/R3 = clic des sticks.", 1)
    open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")

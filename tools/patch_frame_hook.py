p = r"<WORK>\sshd-recomp\src\sshd_controls.cpp"
s = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
if "sshd_game_play" not in s:
    s = s.replace('#include "play_types.h"', '#include "play_game.h"' + nl + '#include "play_types.h"', 1)
    s += (nl + "// Mode play du runtime : la fonction du jeu appelee une fois par image (point d'accroche du clavier, de la souris et du limiteur)." + nl
          + "// main 0x7100ed5708 : mise a jour des manettes (appelle nn::hid::GetNpadState), appelee par vtable. Valeur a confirmer a l'execution." + nl
   + "const nxrt::play::GamePlay* sshd_game_play() {" + nl
   + "    static const nxrt::play::GamePlay p = [] {" + nl
          + "        nxrt::play::GamePlay g;" + nl
          + "        g.frame_update = 0xed5708;" + nl
          + "        return g;" + nl
   + "    }();" + nl
          + "    return &p;" + nl
   + "}" + nl)
    open(p, "w", encoding="utf-8", newline="").write(s)
p = r"<WORK>\sshd-recomp\src\sshd_main.cpp"
s = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
if "sshd_game_play" not in s:
    a = "const nxrt::play::GameDefaults* sshd_play_defaults();"
    assert s.count(a) == 1
    s = s.replace(a, "const nxrt::play::GamePlay* sshd_game_play();    // sshd_controls.cpp : point d'accroche par image du mode play" + nl + a)
    b = "    g.play_defaults = sshd_play_defaults();"
    assert s.count(b) == 1
    s = s.replace(b, b + nl + "    g.play = sshd_game_play();")
    open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")

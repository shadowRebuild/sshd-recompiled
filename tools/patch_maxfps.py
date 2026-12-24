p = r"<WORK>\sshd-recomp\src\sshd_controls.cpp"
s = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
if "sshd_install" not in s:
    s = s.replace('#include "play_game.h"', '#include "nxrt/frame_limiter.h"' + nl + '#include "nxrt/log.h"' + nl + '#include "nxrt/play.h"' + nl + '#include "play_game.h"', 1)
    a = "const nxrt::play::GamePlay* sshd_game_play() {"
    assert s.count(a) == 1
    s = s.replace(a,
 "// Le jeu avance d'un pas fixe par image (calibre pour 60 images/s comme sur la Switch) : au-dela de 60, tout va plus vite" + nl
 + "// (165 images/s = 2,75 fois trop vite). Plafond du jeu a 60, quel que soit [display] fps_limit." + nl
        + "constexpr double kSshdMaxFps = 60.0;" + nl
 + "void sshd_install(uint64_t, nxrt::play::GameHost*, const nxrt::play::Settings&) {" + nl
        + "    if (nxrt::FrameLimiter* lim = nxrt::play::limiter()) {" + nl
        + "        lim->set_max_fps(kSshdMaxFps);" + nl
        + " NXLOG_I(\"sshd\", \"frame rate: game ceiling %.0f fps (the game's step is fixed per frame; a higher cap would speed it up)\", kSshdMaxFps);" + nl
        + "    }" + nl
 + "}" + nl + nl + a)
    b = " g.frame_update = 0xed5708;"
    assert s.count(b) == 1
    s = s.replace(b, b + nl + " g.install = &sshd_install;")
    open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")

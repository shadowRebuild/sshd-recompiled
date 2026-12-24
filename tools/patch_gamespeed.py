import sys
R = "<WORK>/sshd-recomp/src/sshd_controls.cpp"
I = " " * 4
raw = open(R, "rb").read().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if "game_speed" in s:
    print("already")
    sys.exit(0)
a1 = "#include \"nxrt/frame_limiter.h\"\n"
b1 = "#include \"nxrt/config.h\"\n#include \"nxrt/frame_limiter.h\"\n#include \"nxrt/hooks.h\"\n"
a2 = "constexpr double kSshdMaxFps = 60.0;\n"
b2 = (a2
    + "\n// Vitesse du jeu : [sshd] game_speed (1 = vitesse de la Switch, 2 = pas de 1,0 a 60 images/s). Le jeu calcule chaque image son pas\n"
    + "// de logique (main 0x710104a4e8..4f8 : 0,5 en mode 60, 1,0 en mode 30) et le range par main 0x710104a4fc (str s0, [x8, #0xd38]) :\n"
    + "// le site inline de cette instruction (recomp/games/sshd/sites_main.txt) multiplie s0 juste avant.\n"
    + "float g_game_speed = 1.0f;\n"
    + "void sshd_speed_hook(::Ctx* c, uint64_t, void*) { c->v[0].f[0] *= g_game_speed; }\n")
a3 = I + "if (nxrt::FrameLimiter* lim = nxrt::play::limiter()) {\n"
b3 = (I + "{\n"
    + I*2 + "double sp = nxrt::config_get_double(\"sshd\", \"game_speed\", 1.0);\n"
    + I*2 + "if (!(sp >= 0.25 && sp <= 4.0)) sp = 1.0;\n"
    + I*2 + "g_game_speed = static_cast<float>(sp);\n"
    + I*2 + "if (sp != 1.0) nxrt::hook_add_inline(0x710104a4fcull, &sshd_speed_hook);\n"
    + I*2 + "NXLOG_I(\"sshd\", \"game speed %.2fx ([sshd] game_speed; 1 = the Switch's speed)\", sp);\n"
    + I + "}\n"
    + a3)
for a, b in ((a1, b1), (a2, b2), (a3, b3)):
    if s.count(a) != 1:
        print("ANCHOR", s.count(a), repr(a[:50]))
        sys.exit(1)
    s = s.replace(a, b)
if crlf:
    s = s.replace("\n", "\r\n")
open(R, "wb").write(s.encode("utf-8"))
print("ok")

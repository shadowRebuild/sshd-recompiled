p = r"<WORK>\sshd-recomp\src\sshd_main.cpp"
raw = open(p, "rb").read()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
old = "int main(int argc, char** argv) {\n    nxrt::game::set_current(&g_info);    // avant tout ce qui lit l'identit"
new = ("int main(int argc, char** argv) {\n"
"    // Le pilote DirectInput de SDL bloque SDL_Init sur certaines machines (enumeration des peripheriques HID sans fin) : les manettes\n"
"    // passent par HIDAPI (PS4/PS5/Switch), RawInput et WGI (XInput). Il reste activable : SDL_JOYSTICK_DIRECTINPUT=1 dans l'environnement.\n"
"    if (!std::getenv(\"SDL_JOYSTICK_DIRECTINPUT\")) _putenv_s(\"SDL_JOYSTICK_DIRECTINPUT\", \"0\");\n"
"    nxrt::game::set_current(&g_info);    // avant tout ce qui lit l'identit")
done = "SDL_JOYSTICK_DIRECTINPUT" in s
assert done or s.count(old) == 1, s.count(old)
s = s if done else s.replace(old, new)
open(p, "wb").write((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("deja fait" if done else "sshd_main.cpp : DirectInput desactive par defaut")

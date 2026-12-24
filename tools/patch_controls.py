p = r"<WORK>\sshd-recomp\CMakeLists.txt"
s = open(p, encoding="utf-8").read()
a = "add_executable(sshd src/sshd_main.cpp)"
if "sshd_controls.cpp" not in s:
    assert s.count(a) == 1
    s = s.replace(a, "add_executable(sshd src/sshd_main.cpp src/sshd_controls.cpp)\n"
    "# sshd_controls.cpp lit play_types.h (touches par defaut du runtime)\n"
           "set_source_files_properties(src/sshd_controls.cpp PROPERTIES INCLUDE_DIRECTORIES "
           "\"${RECOMPIA_DIR}/runtime/include;${RECOMPIA_DIR}/runtime/src/gfx;${RECOMPIA_DIR}/runtime/src/gfx/play\")")
    open(p, "w", encoding="utf-8").write(s)
p = r"<WORK>\sshd-recomp\src\sshd_main.cpp"
s = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
if "sshd_play_defaults" not in s:
    a = "nxrt::game::Info make_info() {"
    assert s.count(a) == 1
    s = s.replace(a, "const nxrt::play::GameDefaults* sshd_play_defaults();   // sshd_controls.cpp : touches clavier et souris par defaut" + nl + nl + a)
    b = "    g.title_defaults = sshd_title_defaults;"
    assert s.count(b) == 1
    s = s.replace(b, b + nl + "    g.play_defaults = sshd_play_defaults();")
    open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")

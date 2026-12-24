p = r"<RECOMPIA>\runtime\src\gfx\play\play_frame.cpp"
s = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
a = "    if (!st.started || !st.overlay || !st.overlay->keyboard_open()) return;"
if "sshd: frame hook on another thread" not in s:
    assert s.count(a) == 1
    new = ("    if (!st.started) return;" + nl
    + "    if (!st.overlay || !st.overlay->keyboard_open()) {" + nl
    + " // sshd: frame hook on another thread than the window's (the game's frame loop is not on its main thread). update_hook" + nl
           + "        // drains the input queue on any thread, but only the window's thread may pump SDL: it does it here while it is blocked." + nl
    + "        if (st.thread_mismatch.load(std::memory_order_relaxed) && t - g_last_pump_ms.load(std::memory_order_relaxed) >= 8) {" + nl
           + "     g_last_pump_ms.store(t, std::memory_order_relaxed);" + nl
    + "     platform::pump_events();" + nl
           + "        }" + nl
    + " return;" + nl
    + "    }")
    s = s.replace(a, new)
    open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")

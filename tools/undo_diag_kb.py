for p in (r"<RECOMPIA>\runtime\src\gfx\play\play_input_source.h", r"<RECOMPIA>\runtime\src\gfx\play\play_events.cpp"):
    s = open(p, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    lines = s.split(nl)
    out = [l for l in lines if "sshd diag" not in l]
    if p.endswith(".h"):
        for i in range(len(out) - 1):
            if out[i] == '#include "nxrt/input_source.h"' and out[i + 1] == '#include "nxrt/log.h"':
                del out[i + 1]
                break
    open(p, "w", encoding="utf-8", newline="").write(nl.join(out))
    print(p, len(lines) - len(out), "ligne(s) retiree(s)")

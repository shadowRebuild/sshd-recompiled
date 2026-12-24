import re
p = r"<RECOMPIA>\runtime\src\gfx\play\play_input_source.h"
s = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
if "sshd diag kb" not in s:
    s = s.replace('#include "nxrt/input_source.h"', '#include "nxrt/input_source.h"' + nl + '#include "nxrt/log.h"', 1)
    a = "        const EngineOut kb = engine_->output(FrameLimiter::now_ns());"
    assert s.count(a) == 1
    s = s.replace(a, a + nl + "        { static uint64_t last = 0; if (kb.buttons != last) { last = kb.buttons; NXLOG_I(\"play\", \"sshd diag kb: engine buttons 0x%llx\", static_cast<unsigned long long>(kb.buttons)); } }")
    open(p, "w", encoding="utf-8", newline="").write(s)
p = r"<RECOMPIA>\runtime\src\gfx\play\play_events.cpp"
s = open(p, encoding="utf-8", newline="").read()
if "sshd diag key" not in s:
    a = "            if (!(e.flags & input::kFlagRepeat)) mm::pointer().on_other_input();"
    assert s.count(a) == 1
    s = s.replace(a, a + nl + "     if (!(e.flags & input::kFlagRepeat)) NXLOG_I(kTag, \"sshd diag key: scancode %d down, menu_blocked %d\", static_cast<int>(e.u.key.scancode), menu_blocked ? 1 : 0);")
    open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")

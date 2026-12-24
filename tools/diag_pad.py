p = r"<RECOMPIA>\runtime\src\gfx\play\play_input_source.h"
s = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
if "sshd diag pad" not in s:
    a = "        n.right = combine(pf.right, kb.rx, kb.ry);"
    assert s.count(a) == 1
    s = s.replace(a, a + nl + " { static uint64_t lb = ~0ull; static int lc = 0; const bool off = std::abs(pf.left.x) > 3000 || std::abs(pf.left.y) > 3000 || std::abs(pf.right.x) > 3000 || std::abs(pf.right.y) > 3000;"
    + " if ((pf.buttons != lb || off) && lc < 40) { lb = pf.buttons; lc++; NXLOG_I(\"play\", \"sshd diag pad: buttons 0x%llx left %d,%d right %d,%d\", static_cast<unsigned long long>(pf.buttons), pf.left.x, pf.left.y, pf.right.x, pf.right.y); } }")
    open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")

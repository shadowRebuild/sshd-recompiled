import sys
R = "<RECOMPIA>/runtime/src/gfx/play/play_frame.cpp"
I = " " * 4
raw = open(R, "rb").read().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if "speed-diag step" in s:
    print("already")
    sys.exit(0)
a2 = I*2 + "d_hooks++;\n"
b2 = (a2
    + I*2 + "// speed-diag step: the game's logic step scale (main 0x710181bd38: 0.5 at 60 fps, 1.0 at 30 fps) and its 10-frame cost sum\n"
    + I*2 + "static double d_step_sum = 0; static uint64_t d_step_full = 0, d_cost_sum = 0;\n"
    + I*2 + "{\n"
    + I*3 + "const float stp = *reinterpret_cast<volatile const float*>(static_cast<uintptr_t>(0x710181bd38ull));\n"
    + I*3 + "d_step_sum += stp;\n"
    + I*3 + "if (stp > 0.75f) d_step_full++;\n"
    + I*3 + "d_cost_sum += *reinterpret_cast<volatile const uint32_t*>(static_cast<uintptr_t>(0x710181bd30ull));\n"
    + I*2 + "}\n")
a3 = I*3 + "for (int k = 0; k < 8; ++k) d_cnt[k] = 0;\n"
b3 = (I*3 + "if (d_hooks) NXLOG_I(kTag, \"speed-diag step: mean step %.3f, step 1.0 in %.1f%% of the calls, mean 10-frame cost %.2f, interval var %u\", d_step_sum / d_hooks, 100.0 * d_step_full / d_hooks, static_cast<double>(d_cost_sum) / d_hooks, *reinterpret_cast<volatile const uint32_t*>(static_cast<uintptr_t>(0x710169ab78ull)));\n"
    + I*3 + "d_step_sum = 0; d_step_full = 0; d_cost_sum = 0;\n"
    + a3)
for a, b in ((a2, b2), (a3, b3)):
    if s.count(a) != 1:
        print("ANCHOR", s.count(a), repr(a[:50]))
        sys.exit(1)
    s = s.replace(a, b)
if crlf:
    s = s.replace("\n", "\r\n")
open(R, "wb").write(s.encode("utf-8"))
print("ok")

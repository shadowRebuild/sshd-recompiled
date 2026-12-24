# Present interval pacing: the Switch shows a presented frame for at least `interval` vsyncs, and the game's per-frame step assumes it
# (Skyward Sword HD asks interval 2, 30 fps, in many scenes). The runtime stored the interval but never paced by it: twice the speed.
import sys
R = "<RECOMPIA>/runtime/src/gfx/nvn/api_device.cpp"
I = " " * 4
raw = open(R, "rb").read().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if "present-pacing" in s:
    print("already patched")
    sys.exit(0)

inc_old = "#include \"nxrt/early_wake.h\"\n"
inc_new = "#include \"nxrt/config.h\"\n#include \"nxrt/early_wake.h\"\n#include \"nxrt/frame_limiter.h\"\n"

old = I + "api_stats::frame();\n" + I + "::nxrt::diagspeed::guest_presents.fetch_add(1, std::memory_order_relaxed);   // speed-diag\n"
new = old + (
    I + "{   // present-pacing: the next present comes no sooner than `interval` refreshes (16.667 ms each) after this one, as on the Switch.\n"
    + I*2 + "// [gfx] present_interval_pacing = 1 (default) | 0. A frame more than one refresh late restarts the grid instead of bursting.\n"
    + I*2 + "static const bool on = config_get_bool(\"gfx\", \"present_interval_pacing\", true);\n"
    + I*2 + "static std::mutex pace_mu;\n"
    + I*2 + "static uint64_t next_ns = 0;\n"
    + I*2 + "if (on) {\n"
    + I*3 + "constexpr uint64_t kRefresh = 16666667ull;\n"
    + I*3 + "int iv = 1;\n"
    + I*3 + "{\n"
    + I*4 + "std::lock_guard<std::mutex> lk(w->lock);\n"
    + I*4 + "iv = w->present_interval;\n"
    + I*3 + "}\n"
    + I*3 + "if (iv < 1) iv = 1;\n"
    + I*3 + "if (iv > 4) iv = 4;\n"
    + I*3 + "std::lock_guard<std::mutex> pl(pace_mu);\n"
    + I*3 + "uint64_t now = ::nxrt::FrameLimiter::now_ns();\n"
    + I*3 + "if (next_ns && now < next_ns) {\n"
    + I*4 + "::nxrt::FrameLimiter::sleep_until(next_ns);\n"
    + I*4 + "now = ::nxrt::FrameLimiter::now_ns();\n"
    + I*3 + "}\n"
    + I*3 + "const uint64_t base = (next_ns && now < next_ns + kRefresh) ? next_ns : now;\n"
    + I*3 + "next_ns = base + kRefresh * static_cast<uint64_t>(iv);\n"
    + I*2 + "}\n"
    + I + "}\n")

for a, b in ((inc_old, inc_new), (old, new)):
    if s.count(a) != 1:
        print("ANCHOR", s.count(a), repr(a[:60]))
        sys.exit(1)
    s = s.replace(a, b)
if "#include <mutex>" not in s:
    s = s.replace("#include <atomic>\n#include <cstring>\n", "#include <atomic>\n#include <cstring>\n#include <mutex>\n", 1)
if crlf:
    s = s.replace("\n", "\r\n")
open(R, "wb").write(s.encode("utf-8"))
print("ok")

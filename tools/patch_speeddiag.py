# Speed diagnostics: frame-hook calls, game presents, vsync ticks per second, and the present interval the game asks for.
import sys
R = "<RECOMPIA>/runtime/src/"
I = " " * 4

def patch(rel, pairs):
    p = R + rel
    raw = open(p, "rb").read().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if "speed-diag" in s and "speeddiag-guard" in new:
            continue
        n = s.count(old)
        if n != 1:
            print("ANCHOR", rel, n, repr(old[:60]))
            sys.exit(1)
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    open(p, "wb").write(s.encode("utf-8"))
    print("ok", rel)

DECL = "#include <atomic>\n#include <cstdint>\nnamespace nxrt::diagspeed { extern std::atomic<uint64_t> vsync_ticks, guest_presents, interval_now; }  // speed-diag\n"

patch("services/vi_display.cpp", [
    ("namespace nxrt::services::vinv {\n", "namespace nxrt::diagspeed { std::atomic<uint64_t> vsync_ticks{0}, guest_presents{0}, interval_now{1}; }  // speed-diag\n\nnamespace nxrt::services::vinv {\n"),
    ("~~s.vsync.signal();\n".replace("~", I), (I*2) + "s.vsync.signal();\n" + (I*2) + "::nxrt::diagspeed::vsync_ticks.fetch_add(1, std::memory_order_relaxed);   // speed-diag\n"),
])

patch("gfx/nvn/api_device.cpp", [
    ("namespace nxrt::nvn {\nnamespace {\n", DECL + "\nnamespace nxrt::nvn {\nnamespace {\n"),
    (I + "api_stats::frame();\n" + I + "be::gpu::present(w, index);\n", I + "api_stats::frame();\n" + I + "::nxrt::diagspeed::guest_presents.fetch_add(1, std::memory_order_relaxed);   // speed-diag\n" + I + "be::gpu::present(w, index);\n"),
    (I + "w->present_interval = interval;\n", I + "w->present_interval = interval;\n" + I + "if (::nxrt::diagspeed::interval_now.exchange(static_cast<uint64_t>(interval)) != static_cast<uint64_t>(interval)) NXLOG_I(kTag, \"speed-diag: the game sets the present interval to %d\", interval);\n"),
    ("w->present_interval = info.present_interval;\n", "w->present_interval = info.present_interval;\n" + I + "::nxrt::diagspeed::interval_now.store(static_cast<uint64_t>(info.present_interval));\n" + I + "NXLOG_I(kTag, \"speed-diag: window built with present interval %d\", info.present_interval);\n"),
])

BLOCK = (I + "{   // speed-diag: per 10 s, frame hooks, game presents and vsync ticks per second\n"
    + I*2 + "static uint64_t d_hooks = 0, d_t0 = 0, d_v0 = 0, d_p0 = 0;\n"
    + I*2 + "d_hooks++;\n"
    + I*2 + "const uint64_t dv = ::nxrt::diagspeed::vsync_ticks.load(), dp = ::nxrt::diagspeed::guest_presents.load();\n"
    + I*2 + "if (!d_t0) { d_t0 = now; d_v0 = dv; d_p0 = dp; d_hooks = 0; }\n"
    + I*2 + "else if (now - d_t0 >= 10000000000ull) {\n"
    + I*3 + "const double sec = static_cast<double>(now - d_t0) / 1e9;\n"
    + I*3 + "NXLOG_I(kTag, \"speed-diag: %.1f s: frame hooks %.1f/s, game presents %.1f/s, vsync ticks %.1f/s, hooks per present %.2f, present interval %llu\", sec, d_hooks / sec, (dp - d_p0) / sec, (dv - d_v0) / sec, dp > d_p0 ? static_cast<double>(d_hooks) / static_cast<double>(dp - d_p0) : 0.0, static_cast<unsigned long long>(::nxrt::diagspeed::interval_now.load()));\n"
    + I*3 + "d_hooks = 0; d_t0 = now; d_v0 = dv; d_p0 = dp;\n"
    + I*2 + "}\n"
    + I + "}\n")

patch("gfx/play/play_frame.cpp", [
    ("namespace nxrt::play {\nusing namespace detail;\n", DECL + "\nnamespace nxrt::play {\nusing namespace detail;\n"),
    (I + "st.update_seq++;\n", I + "st.update_seq++;\n" + BLOCK),
])

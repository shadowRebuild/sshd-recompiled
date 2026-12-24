import sys
R = "<RECOMPIA>/runtime/src/gfx/play/play_frame.cpp"
I = " " * 4
raw = open(R, "rb").read().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
if "speed-diag callers" in s:
    print("already")
    sys.exit(0)
a1 = "int update_hook(::Ctx*, uint64_t, void*) {\n"
b1 = "int update_hook(::Ctx* dctx, uint64_t, void*) {\n"
a2 = I*2 + "d_hooks++;\n"
b2 = (a2
    + I*2 + "// speed-diag callers: (return address, object) pairs and their call counts in the window\n"
    + I*2 + "static uint64_t d_lr[8] = {}, d_obj[8] = {}, d_cnt[8] = {};\n"
    + I*2 + "if (dctx) {\n"
    + I*3 + "const uint64_t lr = dctx->x[30], ob = dctx->x[0];\n"
    + I*3 + "for (int k = 0; k < 8; ++k) {\n"
    + I*4 + "if (d_cnt[k] && d_lr[k] == lr && d_obj[k] == ob) { d_cnt[k]++; break; }\n"
    + I*4 + "if (!d_cnt[k]) { d_lr[k] = lr; d_obj[k] = ob; d_cnt[k] = 1; break; }\n"
    + I*3 + "}\n"
    + I*2 + "}\n")
a3 = I*3 + "d_hooks = 0; d_t0 = now; d_v0 = dv; d_p0 = dp;\n"
b3 = (I*3 + "for (int k = 0; k < 8; ++k) if (d_cnt[k]) NXLOG_I(kTag, \"speed-diag callers: lr %llx x0 %llx: %.1f/s\", static_cast<unsigned long long>(d_lr[k]), static_cast<unsigned long long>(d_obj[k]), d_cnt[k] / sec);\n"
    + I*3 + "for (int k = 0; k < 8; ++k) d_cnt[k] = 0;\n"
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

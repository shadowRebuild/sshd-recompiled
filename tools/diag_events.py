p = r"<RECOMPIA>\runtime\src\media\movie_mf.cpp"
raw = open(p, "rb").read()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
old = "if (ev) gcall(c, fn, ev, 0, 0, 0, 0);\n}"
new = ("if (!ev) return;\n"
"    static std::atomic<int> dumps{0};   // sshd : diagnostic (evenement + attente multiple du jeu, objet = evenement d'erreur, attente a +0x1a0)\n"
"    if (dumps++ < 12) {\n"
"        const uint64_t obj = rd64(d->events + 0x18), mw = obj + 0x1a0;\n"
"        NXLOG_I(\"movie\", \"event %d of %s at %llx: %016llx %016llx %016llx %016llx %016llx | multiwait %llx: %016llx %016llx %016llx %016llx %016llx %016llx\", which, d->is_video ? \"video\" : \"audio\",\n"
"         static_cast<unsigned long long>(ev), (unsigned long long)rd64(ev), (unsigned long long)rd64(ev + 8), (unsigned long long)rd64(ev + 16), (unsigned long long)rd64(ev + 24), (unsigned long long)rd64(ev + 32),\n"
"         static_cast<unsigned long long>(mw), (unsigned long long)rd64(mw), (unsigned long long)rd64(mw + 8), (unsigned long long)rd64(mw + 16), (unsigned long long)rd64(mw + 24), (unsigned long long)rd64(mw + 32), (unsigned long long)rd64(mw + 40));\n"
"    }\n"
"    gcall(c, fn, ev, 0, 0, 0, 0);\n}")
done = "event %d of %s at" in s
assert done or s.count(old) == 1, s.count(old)
s = s if done else s.replace(old, new)
open(p, "wb").write((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("deja fait" if done else "diagnostic ajoute")

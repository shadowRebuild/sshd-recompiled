p = r"<RECOMPIA>\runtime\src\media\movie_mf.cpp"
raw = open(p, "rb").read()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
old = "const uint64_t base = rd64(b + B_BASE), cap = rd64(b + B_CAP);\n    const size_t n = base ? copy_out("
new = ("const uint64_t base = rd64(b + B_BASE), cap = rd64(b + B_CAP);\n"
"    if (d->copied < 3) NXLOG_I(\"movie\", \"GetOutputBuffer(%s) buffer object %llx: %016llx %016llx %016llx %016llx %016llx %016llx -> base %llx cap %llx\", d->is_video ? \"video\" : \"audio\",   // sshd : diagnostic\n"
"        (unsigned long long)b, (unsigned long long)rd64(b), (unsigned long long)rd64(b + 8), (unsigned long long)rd64(b + 16), (unsigned long long)rd64(b + 24), (unsigned long long)rd64(b + 32), (unsigned long long)rd64(b + 40),\n"
"        (unsigned long long)base, (unsigned long long)cap);\n"
"    const size_t n = base ? copy_out(")
done = "GetOutputBuffer(%s) buffer object" in s
assert done or s.count(old) == 1, s.count(old)
s = s if done else s.replace(old, new)
open(p, "wb").write((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("deja fait" if done else "diagnostic ajoute")

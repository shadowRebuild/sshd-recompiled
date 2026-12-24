p = r"<RECOMPIA>\runtime\src\kernel\kernel_sync.cpp"
raw = open(p, "rb").read()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
old = "auto t = handle_as<KThread>(thread_handle);\n    if (!t) return kInvalidHandle;\n    KLock k;\n    t->cancel_sync = true;"
new = "auto t = handle_as<KThread>(thread_handle);\n    if (!t) { NXLOG_W(\"kernel\", \"CancelSynchronization: handle 0x%x is not a thread\", thread_handle); return kInvalidHandle; }   // sshd : diagnostic\n    KLock k;\n    t->cancel_sync = true;"
done = "is not a thread" in s
assert done or s.count(old) == 1, s.count(old)
s = s if done else s.replace(old, new)
open(p, "wb").write((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("deja fait" if done else "diagnostic ajoute")

import sys
p = r"<RECOMPIA>\recomp\nxrecomp\jumptables.py"
s = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"
a1 = "for k in range(1, 6):"
a2 = "bm = f.insns.get(a + 4 * k, ('', ''))[0]"
if "_FLAG_SETTERS" in s:
    print("deja applique"); sys.exit(0)
assert s.count(a1) == 1 and s.count(a2) == 1
s = s.replace(a1, "for k in range(1, max(6, (before - a) // 4 + 1)):   # sshd: the b.hi may come after unrelated stores")
chk = (nl + " " * 16 + "if k >= 6 and (bm in _FLAG_SETTERS or bm in ('b', 'br', 'blr', 'bl', 'ret')):" + nl
+ " " * 20 + "return None     # the flags were set again, or the flow left: not this cmp's branch")
s = s.replace(a2, a2 + chk)
a3 = "def _imm(s):"
assert s.count(a3) == 1
s = s.replace(a3, "_FLAG_SETTERS = {'cmp', 'cmn', 'tst', 'ccmp', 'ccmn', 'fcmp', 'fcmpe', 'fccmp', 'fccmpe', 'adds', 'subs', 'ands', 'bics',"
       + nl + " " * 16 + "'negs', 'adcs', 'sbcs', 'ngcs', 'msr'}" + nl + nl + nl + a3)
open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")

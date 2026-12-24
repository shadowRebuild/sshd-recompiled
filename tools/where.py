# Resout des adresses absolues (modules de sshd aux bases du runtime) en symbole + decalage, et desassemble autour.
# usage : python where.py <adresse hex> [...]   -d <octets avant> : desassemble de (adresse - n) a adresse + 8
import sys
sys.path.insert(0, r"<DUMP>\analysis\tools")
from analyze_exefs import load_nso, parse_symbols
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

EX = r"<DUMP>\exefs"
BASES = {"main": 0x7100000000, "sdk": 0x7500000000, "subsdk0": 0x7600000000, "subsdk1": 0x7680000000, "rtld": 0x7700000000}
cache = {}

def module_of(a):
    best = None
    for m, b in BASES.items():
        if a >= b and (best is None or b > BASES[best]):
            best = m
    return best

def load(m):
    if m not in cache:
        n = load_nso(EX + "\\" + m)
        syms = []
        try:
            for s in parse_symbols(n):
                if s["value"] and s["shndx"]:
                    syms.append((s["value"], s["size"], s["name"]))
        except Exception:
            pass
        syms.sort()
        cache[m] = (n, syms)
    return cache[m]

def name_of(a):
    m = module_of(a)
    if not m:
        return "?"
    n, syms = load(m)
    off = a - BASES[m]
    best = None
    for v, sz, nm in syms:
        if v <= off:
            best = (v, sz, nm)
        else:
            break
    if not best:
        return "%s+0x%x" % (m, off)
    return "%s!%s+0x%x" % (m, best[2], off - best[0])

before = 0
args = sys.argv[1:]
if args and args[0] == "-d":
    before = int(args[1], 0)
    args = args[2:]
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.skipdata = True
for x in args:
    a = int(x, 16)
    print("%x  %s" % (a, name_of(a)))
    if before:
        m = module_of(a)
        n, _ = load(m)
        off = a - BASES[m]
        for i in md.disasm(bytes(n["img"][off - before: off + 8]), a - before):
            print("   %x: %s %s" % (i.address, i.mnemonic, i.op_str))

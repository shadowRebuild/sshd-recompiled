# Appels de main vers des fonctions importees : python callers.py <sous-chaine du symbole> [...]
import sys, struct
sys.path.insert(0, r"<DUMP>\analysis\tools")
import analyze_exefs as A
n = A.load_nso(r"<DUMP>\exefs\main")
img = n["img"]
mod0 = A.parse_mod0(img)
dyn = A.parse_dynamic(img, mod0["dynamic"])
ro = n["segs"]["ro"]["mem_off"]
so = ro + n["dynsym"][0]
so_str = ro + n["dynstr"][0]
allsyms = []
for i in range(n["dynsym"][1] // 24):
    ni = struct.unpack_from("<I", img, so + 24 * i)[0]
    allsyms.append(A.read_cstr(img, so_str + ni))
jm, sz = dyn[23][0], dyn[2][0]
slot2sym = {}
for k in range(sz // 24):
    off, info, add = struct.unpack_from("<QQq", img, jm + 24 * k)
    slot2sym[off] = allsyms[info >> 32]
text = n["segs"]["text"]
t0, t1 = text["mem_off"], text["mem_off"] + text["size"]
words = struct.unpack_from("<%dI" % ((t1 - t0) // 4), img, t0)
# stubs : adrp x16 ; ldr x17,[x16,#o] ; add x16 ; br x17
stubs = {}
for k in range(len(words) - 3):
    w0, w1, w3 = words[k], words[k + 1], words[k + 3]
    if (w0 & 0x9f00001f) == 0x90000010 and w3 == 0xd61f0220:
        a = t0 + 4 * k
        immlo = (w0 >> 29) & 3
        immhi = (w0 >> 5) & 0x7ffff
        page = ((a & ~0xfff) + (((immhi << 2) | immlo) << 12)) & 0xffffffffffff
        o = ((w1 >> 10) & 0xfff) * 8
        nm = slot2sym.get(page + o)
        if nm:
            stubs[a] = nm
want = {a: nm for a, nm in stubs.items() if any(s in nm for s in sys.argv[1:])}
for a, nm in sorted(want.items()):
    print("stub %x %s" % (0x7100000000 + a, nm))
for k, w in enumerate(words):
    if (w & 0xfc000000) == 0x94000000:
        imm = w & 0x3ffffff
        if imm & 0x2000000:
            imm -= 0x4000000
        tgt = t0 + 4 * k + imm * 4
        if tgt in want:
            print("  bl depuis %x -> %s" % (0x7100000000 + t0 + 4 * k, want[tgt]))

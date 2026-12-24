# Trouve les instructions de main qui lisent/ecrivent une adresse (adrp + ldr/str/add avec decalage), par plages.
# usage : python scanref.py <adresse hex debut> [adresse hex fin]
import sys
sys.path.insert(0, r"<DUMP>\analysis\tools")
import analyze_exefs as A
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
from capstone.arm64 import ARM64_OP_REG, ARM64_OP_IMM, ARM64_OP_MEM

lo = int(sys.argv[1], 16)
hi = int(sys.argv[2], 16) if len(sys.argv) > 2 else lo + 4
BASE = 0x7100000000
n = A.load_nso(r"<DUMP>\exefs\main")
img = n["img"]
t = n["segs"]["text"]
t0, t1 = t["mem_off"], t["mem_off"] + t["size"]
md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = True
md.skipdata = True
pages = {}
hits = 0
for ins in md.disasm(bytes(img[t0:t1]), BASE + t0):
    if ins.mnemonic == "adrp":
        ops = ins.operands
        pages[ops[0].reg] = (ops[1].imm, ins.address)
        continue
    if ins.mnemonic in ("b", "bl", "ret", "br", "blr"):
        continue
    try:
        ops = ins.operands
    except Exception:
        continue
    for op in ops:
        if op.type == ARM64_OP_MEM and op.mem.base in pages:
            pg, at = pages[op.mem.base]
            if ins.address - at < 0x200:
                a = pg + op.mem.disp
                if lo <= a < hi:
                    print("%x: %s %s   -> %x" % (ins.address, ins.mnemonic, ins.op_str, a))
                    hits += 1
    if ins.mnemonic == "add" and len(ins.operands) == 3 and ins.operands[1].type == ARM64_OP_REG and ins.operands[1].reg in pages and ins.operands[2].type == ARM64_OP_IMM:
        pg, at = pages[ins.operands[1].reg]
        a = pg + ins.operands[2].imm
        if lo <= a < hi and ins.address - at < 0x200:
            print("%x: %s %s   -> %x (adresse)" % (ins.address, ins.mnemonic, ins.op_str, a))
            hits += 1
print("references:", hits)

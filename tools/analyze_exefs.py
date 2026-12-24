#!/usr/bin/env python3
# Analyse en lecture seule d'un ExeFS Switch (NSO), de main.npdm et du romfs.
# Ne modifie aucun fichier d'origine. Sortie : analysis/out/report.json
# Option --dump : écrit les images décompressées dans analysis/out/images/ (usage personnel, ne jamais publier).
# NB : ce fichier source utilise "~" = 4 espaces d'indentation ; build_tools.py le convertit en .py
import array, hashlib, json, os, re, struct, sys
from collections import Counter, defaultdict
import lz4.block

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EXEFS = os.path.join(ROOT, "exefs")
ROMFS = os.path.join(ROOT, "romfs")
OUT = os.path.join(ROOT, "analysis", "out")
MODULES = ["rtld", "main", "subsdk0", "subsdk1", "sdk"]
DT = {1: "NEEDED", 2: "PLTRELSZ", 3: "PLTGOT", 4: "HASH", 5: "STRTAB", 6: "SYMTAB", 7: "RELA",
8: "RELASZ", 10: "STRSZ", 12: "INIT", 13: "FINI", 23: "JMPREL", 25: "INIT_ARRAY", 26: "FINI_ARRAY",
27: "INIT_ARRAYSZ", 28: "FINI_ARRAYSZ", 0x6FFFFEF5: "GNU_HASH", 0x6FFFFFF9: "RELACOUNT"}

def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]

def s32(b, o):
    return struct.unpack_from("<i", b, o)[0]

def u64(b, o):
    return struct.unpack_from("<Q", b, o)[0]

def load_nso(path):
    raw = open(path, "rb").read()
    if raw[:4] != b"NSO0":
        raise ValueError(path + ": magic invalide")
    flags = u32(raw, 0x0C)
    segs = {}
    for i, (name, hoff) in enumerate((("text", 0x10), ("ro", 0x20), ("data", 0x30))):
        foff, moff, size = struct.unpack_from("<III", raw, hoff)
        csize = u32(raw, 0x60 + 4 * i)
        expected = raw[0xA0 + 0x20 * i: 0xC0 + 0x20 * i]
        compressed = bool(flags & (1 << i))
        hash_flag = bool(flags & (1 << (i + 3)))
        blob = raw[foff: foff + csize]
        data = lz4.block.decompress(blob, uncompressed_size=size) if compressed else blob
        if len(data) != size:
            raise ValueError("%s:%s taille %d != %d" % (path, name, len(data), size))
        ok = hashlib.sha256(data).digest() == expected
        segs[name] = {"file_off": foff, "mem_off": moff, "size": size, "comp_size": csize,
"compressed": compressed, "hash_flag": hash_flag, "sha256_ok": ok if hash_flag else None, "data": data}
    img = bytearray(segs["data"]["mem_off"] + segs["data"]["size"])
    for s in segs.values():
        img[s["mem_off"]: s["mem_off"] + s["size"]] = s["data"]
    return {"flags": flags, "segs": segs, "bss": u32(raw, 0x3C), "build_id": raw[0x40:0x60].hex(),
"dynstr": struct.unpack_from("<II", raw, 0x90), "dynsym": struct.unpack_from("<II", raw, 0x98),
"img": bytes(img), "file_size": len(raw)}

def parse_mod0(img):
    mod0 = u32(img, 4)
    if img[mod0: mod0 + 4] != b"MOD0":
        return None
    f = [s32(img, mod0 + 4 + 4 * k) for k in range(6)]
    return {"mod0": mod0, "dynamic": mod0 + f[0], "bss_start": mod0 + f[1], "bss_end": mod0 + f[2],
"eh_hdr_start": mod0 + f[3], "eh_hdr_end": mod0 + f[4], "module_object": mod0 + f[5]}

def parse_dynamic(img, off):
    tags = defaultdict(list)
    while off + 16 <= len(img):
        tag, val = struct.unpack_from("<qQ", img, off)
        off += 16
        if tag == 0:
            break
        tags[tag].append(val)
    return tags

def read_cstr(img, off):
    return img[off:img.find(b"\0", off)].decode("utf-8", "replace")

def parse_symbols(nso):
    img = nso["img"]
    base = nso["segs"]["ro"]["mem_off"]
    str_off, sym_off = base + nso["dynstr"][0], base + nso["dynsym"][0]
    syms = []
    for i in range(nso["dynsym"][1] // 24):
        ni, info, other, shndx, value, size = struct.unpack_from("<IBBHQQ", img, sym_off + 24 * i)
        if ni == 0 and value == 0:
            continue
        syms.append({"name": read_cstr(img, str_off + ni), "bind": info >> 4, "type": info & 0xF,
"shndx": shndx, "value": value, "size": size})
    return syms

def parse_eh_frame_hdr(img, start):
    if start <= 0 or start + 12 > len(img) or img[start] != 1:
        return []
    ptr_enc, cnt_enc, tbl_enc = img[start + 1], img[start + 2], img[start + 3]
    p = start + 4
    if ptr_enc & 0x0F in (0x03, 0x0B):
        p += 4
    elif ptr_enc & 0x0F in (0x04, 0x0C):
        p += 8
    else:
        return []
    if cnt_enc & 0x0F == 0x03:
        n = u32(img, p)
        p += 4
    elif cnt_enc & 0x0F == 0x04:
        n = u64(img, p)
        p += 8
    else:
        return []
    if tbl_enc != 0x3B:
        return []
    return [start + s32(img, p + 8 * i) for i in range(n)]

# Classification par masques de bits (approximative, suffisante pour des statistiques)
PATTERNS = [
("blr", 0xFFFFFC1F, 0xD63F0000), ("br", 0xFFFFFC1F, 0xD61F0000), ("ret", 0xFFFFFC1F, 0xD65F0000),
("svc", 0xFFE0001F, 0xD4000001), ("exclusive_ldst", 0x3F000000, 0x08000000),
("mrs_tpidrro_el0", 0xFFFFFFE0, 0xD53BD060), ("mrs_cntpct", 0xFFFFFFE0, 0xD53BE020),
("mrs_cntvct", 0xFFFFFFE0, 0xD53BE040), ("mrs_cntfrq", 0xFFFFFFE0, 0xD53BE000),
("msr_fpcr", 0xFFFFFFE0, 0xD51B4400), ("mrs_fpcr", 0xFFFFFFE0, 0xD53B4400),
("barrier", 0xFFFFF09F, 0xD503309F), ("hint", 0xFFFFF01F, 0xD503201F)]

def insn_stats(text):
    words = array.array("I")
    words.frombytes(text[: len(text) - len(text) % 4])
    c, svc_ids, bl_targets = Counter(), Counter(), set()
    for idx, w in enumerate(words):
        top6 = w & 0xFC000000
        if top6 == 0x94000000:
            c["bl"] += 1
            imm = w & 0x03FFFFFF
            if imm & 0x02000000:
                imm -= 0x04000000
            bl_targets.add((idx + imm) * 4)
            continue
        if top6 == 0x14000000:
            c["b"] += 1
            continue
        for name, mask, val in PATTERNS:
            if w & mask == val:
                c[name] += 1
                if name == "svc":
                    svc_ids[(w >> 5) & 0xFFFF] += 1
                break
        else:
            if (w >> 25) & 7 == 7:
                c["simd_fp"] += 1
    c["total_words"] = len(words)
    return c, bl_targets, svc_ids

def parse_npdm(path):
    if not os.path.exists(path):
        return None
    b = open(path, "rb").read()
    if b[:4] != b"META":
        return {"error": "magic META absent"}
    res = {"name": b[0x20:0x30].split(b"\0")[0].decode("ascii", "replace"), "is_64bit": bool(b[0x0C] & 1),
"main_thread_priority": b[0x0E], "main_thread_core": b[0x0F], "main_thread_stack": u32(b, 0x1C)}
    aci = b[u32(b, 0x70): u32(b, 0x70) + u32(b, 0x74)]
    if aci[:4] != b"ACI0":
        res["error"] = "ACI0 absent"
        return res
    res["program_id"] = "%016X" % u64(aci, 0x10)
    sac = aci[u32(aci, 0x28): u32(aci, 0x28) + u32(aci, 0x2C)]
    kac = aci[u32(aci, 0x30): u32(aci, 0x30) + u32(aci, 0x34)]
    services, hosts, p = [], [], 0
    while p < len(sac):
        ln = (sac[p] & 7) + 1
        (hosts if sac[p] & 0x80 else services).append(sac[p + 1: p + 1 + ln].decode("ascii", "replace"))
        p += 1 + ln
    res["services_client"], res["services_host"] = services, hosts
    svcs = set()
    for i in range(0, len(kac) - 3, 4):
        cap = u32(kac, i)
        if cap & 0x1F == 0x0F:
            for bit in range(24):
                if (cap >> 5) & (1 << bit):
                    svcs.add(((cap >> 29) & 7) * 24 + bit)
    res["svc_allowed"] = sorted(svcs)
    return res

def romfs_inventory(path):
    if not os.path.isdir(path):
        return None
    n_ext, n_top, s_ext, s_top = Counter(), Counter(), Counter(), Counter()
    tf = ts = 0
    for dirpath, _, files in os.walk(path):
        rel = os.path.relpath(dirpath, path)
        top = rel.split(os.sep)[0] if rel != "." else "(racine)"
        for f in files:
            sz = os.path.getsize(os.path.join(dirpath, f))
            ext = os.path.splitext(f)[1].lower() or "(sans)"
            n_ext[ext] += 1
            s_ext[ext] += sz
            n_top[top] += 1
            s_top[top] += sz
            tf += 1
            ts += sz
    return {"files": tf, "bytes": ts, "by_ext": {k: [n_ext[k], s_ext[k]] for k, _ in s_ext.most_common(40)},
"by_top": {k: [n_top[k], s_top[k]] for k, _ in s_top.most_common(40)}}

def ns_prefix(name):
    if name.startswith("_ZN"):
        parts, p = [], 3
        while p < len(name) and len(parts) < 2:
            if name[p] in "KVrRO":
                p += 1
                continue
            m = re.match(r"\d+", name[p:])
            if not m:
                break
            n = int(m.group())
            p += len(m.group())
            parts.append(name[p: p + n])
            p += n
        return "::".join(parts) if parts else "_ZN?"
    if name.startswith("_Z"):
        return "(C++ global)"
    m = re.match(r"[a-z]+|[A-Za-z]+?(?=[A-Z_])", name)
    return (m.group() if m else name[:6]) + "*"

MARKERS = [b"SDK MW+", b"NintendoSdk", b"clang version", b"nvn", b"NVN", b"NintendoWare", b"nw::",
b"sead::", b"agl::", b"Havok", b"CRIWARE", b"Wwise", b"FMOD", b"Bink", b"PhysX", b"zlib", b"THP",
b"opus", b"Opus", b"libjpeg", b"libpng", b"amiibo", b"nfp", b"Wii", b"Motion", b"Gyro", b"vibration"]

def scan_strings(ro):
    found = {mk.decode(): ro.count(mk) for mk in MARKERS if ro.count(mk)}
    mw = sorted(set(m.decode("ascii", "replace") for m in re.findall(rb"SDK MW\+[ -~]{2,80}", ro)))
    srcs = re.findall(rb"[A-Za-z0-9_./\\:-]{3,160}\.(?:cpp|cc|c|hpp|h)(?![A-Za-z0-9_])", ro)
    dirs = Counter()
    for s in srcs:
        parts = [x for x in s.decode("ascii", "replace").replace("\\", "/").split("/") if x and ":" not in x]
        dirs["/".join(parts[-3:-1]) if len(parts) >= 3 else (parts[0] if parts else "?")] += 1
    return {"markers": found, "sdk_mw": mw[:40], "source_path_count": len(srcs), "source_dirs_top": dirs.most_common(40)}

def main():
    dump = "--dump" in sys.argv
    os.makedirs(OUT, exist_ok=True)
    report, exports, all_syms = {"modules": {}}, {}, {}
    for name in MODULES:
        path = os.path.join(EXEFS, name)
        if not os.path.exists(path):
            continue
        nso = load_nso(path)
        img = nso["img"]
        mod0 = parse_mod0(img)
        dyn = parse_dynamic(img, mod0["dynamic"]) if mod0 else {}
        syms = parse_symbols(nso)
        all_syms[name] = syms
        defined = [s for s in syms if s["shndx"] != 0]
        undefined = [s for s in syms if s["shndx"] == 0]
        for s in defined:
            exports.setdefault(s["name"], name)
        text_end = nso["segs"]["text"]["size"]
        eh = set(a for a in (parse_eh_frame_hdr(img, mod0["eh_hdr_start"]) if mod0 else []) if 0 <= a < text_end)
        stats, bl_targets, svc_ids = insn_stats(nso["segs"]["text"]["data"])
        bl_in = set(t for t in bl_targets if 0 <= t < text_end)
        named = set(s["value"] for s in defined if s["type"] == 2 and s["value"] < text_end)
        union = eh | bl_in | named
        relocs = {DT[t]: dyn[t][0] // 24 for t in (8, 2) if t in dyn}
        if 0x6FFFFFF9 in dyn:
            relocs["RELACOUNT(relative)"] = dyn[0x6FFFFFF9][0]
        str_base = nso["segs"]["ro"]["mem_off"] + nso["dynstr"][0]
        report["modules"][name] = {"file_size": nso["file_size"], "build_id": nso["build_id"], "flags": nso["flags"],
"bss": nso["bss"], "segments": {k: {kk: vv for kk, vv in v.items() if kk != "data"} for k, v in nso["segs"].items()},
"mod0": mod0, "dynamic_tags": {DT.get(k, hex(k)): (len(v) if k == 1 else v[0]) for k, v in dyn.items()},
"needed": [read_cstr(img, str_base + v) for v in dyn.get(1, [])], "relocations": relocs,
"symbols_total": len(syms), "symbols_defined": len(defined), "symbols_undefined": len(undefined),
"functions_named": len(named), "functions_eh_frame": len(eh), "functions_bl_targets": len(bl_in),
"functions_union": len(union), "insn": dict(stats), "svc_ids": {str(k): v for k, v in sorted(svc_ids.items())},
"import_namespaces": Counter(ns_prefix(s["name"]) for s in undefined).most_common(40),
"export_namespaces": Counter(ns_prefix(s["name"]) for s in defined).most_common(25),
"strings": scan_strings(nso["segs"]["ro"]["data"])}
        if dump:
            d = os.path.join(OUT, "images")
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, name + ".bin"), "wb") as fh:
                fh.write(img)
        hok = all(s["sha256_ok"] in (True, None) for s in nso["segs"].values())
        print("[ok] %s: text=%d o, hash=%s, fonctions eh=%d bl=%d nommees=%d union=%d, imports=%d exports=%d" % (
name, text_end, "OK" if hok else "ECHEC", len(eh), len(bl_in), len(named), len(union), len(undefined), len(defined)))
    resolution = {}
    for name, syms in all_syms.items():
        res, unres = Counter(), []
        for s in syms:
            if s["shndx"] != 0:
                continue
            prov = exports.get(s["name"])
            if prov:
                res[prov] += 1
            else:
                res["(non resolu)"] += 1
                if s["bind"] != 2:
                    unres.append(s["name"])
        resolution[name] = {"from": dict(res), "unresolved_strong_count": len(unres), "unresolved_strong_sample": unres[:60]}
    report["import_resolution"] = resolution
    report["npdm"] = parse_npdm(os.path.join(EXEFS, "main.npdm"))
    report["romfs"] = romfs_inventory(ROMFS)
    with open(os.path.join(OUT, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    print("[ok] analysis/out/report.json ecrit")

if __name__ == "__main__":
    main()

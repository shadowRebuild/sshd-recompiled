# Phase 2 (lecture seule) : shaders, imports de main, noms NVN.
# Sorties : analysis/out/shaders.txt, analysis/out/imports_main.tsv, analysis/out/nvn_names.txt
import gzip, json, os, re, struct, subprocess, sys
from collections import Counter
sys.path.insert(0, os.path.dirname(__file__))
from analyze_exefs import load_nso, parse_symbols, ROOT, OUT

def demangle(names):
    try:
        p = subprocess.run(["llvm-cxxfilt"], input="\n".join(names), capture_output=True, text=True)
        if p.returncode == 0:
            return p.stdout.splitlines()
    except OSError:
        pass
    return names

def u8_arc(buf):
    # Archive U8 (format Wii/Nintendo) : magic 0x55AA382D
    if buf[:4] != b"\x55\xAA\x38\x2D":
        return None
    root, hsize, data_off = struct.unpack_from(">III", buf, 4)
    n = struct.unpack_from(">I", buf, root + 8)[0]
    strtab = root + n * 12
    out, stack = [], []
    for i in range(1, n):
        o = root + i * 12
        t = buf[o]
        name_off = struct.unpack_from(">I", buf, o)[0] & 0xFFFFFF
        a, b = struct.unpack_from(">II", buf, o + 4)
        e = buf.find(b"\0", strtab + name_off)
        name = buf[strtab + name_off: e].decode("ascii", "replace")
        while stack and stack[-1][1] <= i:
            stack.pop()
        path = "/".join([s[0] for s in stack] + [name])
        if t == 1:
            stack.append((name, b))
        else:
            out.append((path, a, b))
    return out

def shaders():
    lines = []
    sd = os.path.join(ROOT, "romfs", "Shaders")
    for dp, _, fs in os.walk(sd):
        for f in fs:
            p = os.path.join(dp, f)
            lines.append("FICHIER %s %d" % (os.path.relpath(p, ROOT), os.path.getsize(p)))
    raw = gzip.open(os.path.join(sd, "Shaders.arc.gz")).read()
    lines.append("Shaders.arc.gz decompresse : %d octets, magic=%s" % (len(raw), raw[:4].hex()))
    entries = u8_arc(raw)
    kinds = Counter()
    if entries is None:
        lines.append("Format U8 non reconnu")
        glsl = raw.count(b"#version") + raw.count(b"void main")
        lines.append("Occurrences '#version'/'void main' : %d" % glsl)
    else:
        lines.append("Archive U8 : %d fichiers" % len(entries))
        for path, off, size in entries:
            d = raw[off: off + size]
            ext = os.path.splitext(path)[1].lower()
            is_text = b"void main" in d or b"#version" in d
            kinds[(ext, "GLSL texte" if is_text else "binaire")] += 1
        for path, off, size in entries[:60]:
            d = raw[off: off + size]
            lines.append("  %-60s %8d %s" % (path, size, "GLSL" if (b"void main" in d or b"#version" in d) else d[:8].hex()))
        lines.append("Repartition : " + json.dumps({"%s|%s" % k: v for k, v in kinds.items()}))
    for f in ("Dummy.vert", "Dummy.frag"):
        p = os.path.join(sd, f)
        if os.path.exists(p):
            t = open(p, "rb").read(200)
            lines.append("%s debut : %r" % (f, t[:120]))
    return lines

def main():
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "shaders.txt"), "w", encoding="utf-8") as fh:
        try:
            fh.write("\n".join(shaders()))
        except Exception as e:
            fh.write("ERREUR %r" % e)
    mods = {n: load_nso(os.path.join(ROOT, "exefs", n)) for n in ("main", "sdk", "subsdk0", "subsdk1")}
    syms = {n: parse_symbols(v) for n, v in mods.items()}
    prov = {}
    for n in ("sdk", "subsdk0", "subsdk1"):
        for s in syms[n]:
            if s["shndx"] != 0:
                prov.setdefault(s["name"], n)
    imps = [s for s in syms["main"] if s["shndx"] == 0]
    names = [s["name"] for s in imps]
    dem = demangle(names)
    rows = []
    for s, d in zip(imps, dem):
        rows.append((prov.get(s["name"], "?"), "FUNC" if s["type"] == 2 else ("OBJ" if s["type"] == 1 else str(s["type"])),
"WEAK" if s["bind"] == 2 else "GLOBAL", s["name"], d))
    rows.sort()
    with open(os.path.join(OUT, "imports_main.tsv"), "w", encoding="utf-8") as fh:
        fh.write("fournisseur\ttype\tlien\tsymbole\tdemangle\n")
        for r in rows:
            fh.write("\t".join(r) + "\n")
    ro = mods["main"]["segs"]["ro"]["data"]
    nvn = sorted(set(m.decode() for m in re.findall(rb"(?<![A-Za-z0-9_])nvn[A-Z][A-Za-z0-9]+(?=\x00)", ro)))
    groups = Counter(re.match(r"nvn([A-Z][a-z]+(?:[A-Z][a-z]+)?)", n).group(1) for n in nvn if re.match(r"nvn([A-Z][a-z]+(?:[A-Z][a-z]+)?)", n))
    with open(os.path.join(OUT, "nvn_names.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(nvn))
    print("imports main :", len(rows), Counter(r[0] for r in rows), Counter(r[1] for r in rows))
    print("demangle :", "oui" if dem != names else "non (llvm-cxxfilt absent)")
    print("noms NVN uniques :", len(nvn))
    print("groupes NVN :", groups.most_common(30))
    print(open(os.path.join(OUT, "shaders.txt"), encoding="utf-8").read()[:3500])

if __name__ == "__main__":
    main()

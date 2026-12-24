# Patch 5 : format de sortie video 3 (ABGR8) -> conversion NV12 -> RGBA et ecriture dans la texture NVN passee par le jeu.
import sys
MF = r"<RECOMPIA>\runtime\src\media\movie_mf.cpp"
TX = r"<RECOMPIA>\runtime\src\gfx\nvn\api_texture.cpp"

def load(p):
    raw = open(p, "rb").read()
    return raw.decode("utf-8").replace("\r\n", "\n"), b"\r\n" in raw

def save(p, s, crlf):
    open(p, "wb").write((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))

def rep(s, old, new):
    n = s.count(old)
    if n != 1:
        print("ancre trouvee %d fois : %r" % (n, old[:80]))
        sys.exit(1)
    return s.replace(old, new)

t, crlf = load(TX)
if "movie_write_rgba" not in t:
    t = rep(t, "}  // namespace nxrt::nvn", """// sshd : le decodeur video du runtime (movie_mf.cpp, format de sortie 3 = ABGR8) ecrit une image RGBA8 w x h dans la texture que le jeu
// lui passe comme "donnees" de son movie::Buffer, comme le ferait le decodeur materiel de la console.
bool movie_write_rgba(uint64_t texture, int w, int h, const void* rgba) {
    if (!texture || !rgba || w <= 0 || h <= 0) return false;
    NVNcopyRegion r{};
    r.width = w;
    r.height = h;
    r.depth = 1;
    nvnTextureWriteTexels(reinterpret_cast<const NVNtexture*>(texture), nullptr, &r, rgba);
    return true;
}

}  // namespace nxrt::nvn""")
    save(TX, t, crlf)
    print("api_texture.cpp : movie_write_rgba ajoute")

s, crlf = load(MF)
if "write_abgr_texture" not in s:
    s = rep(s, "namespace nxrt::media {\nHRESULT webm_create_source_reader",
                "namespace nxrt::nvn { bool movie_write_rgba(uint64_t texture, int w, int h, const void* rgba); }   // sshd : api_texture.cpp\nnamespace nxrt::media {\nHRESULT webm_create_source_reader")
    s = rep(s, "// Copies the decoded sample of an output slot", """// sshd : format de sortie 3 (ABGR8). Le movie::Buffer du jeu porte un NVNtexture* comme donnees (capacite w*h*4, 7100fa6ef0) :
// l'image NV12 est convertie en RGBA8 (matrice et plage de l'espace de couleur du film, virgule fixe /1024) puis ecrite dans la texture.
size_t write_abgr_texture(const Dec* d, const BYTE* data, LONG pitch, int padded, uint64_t tex, size_t cap) {
    const int w = d->w, h = d->h;
    const size_t need = static_cast<size_t>(w) * static_cast<size_t>(h) * 4;
    if (w <= 0 || h <= 0 || cap < need || pitch <= 0) return 0;
    thread_local std::vector<uint8_t> rgba;
    rgba.resize(need);
    const bool full = d->colorspace == 1 || d->colorspace == 3, bt601 = d->colorspace == 0 || d->colorspace == 1;
    const int ky = full ? 1024 : 1192, yoff = full ? 0 : 16;
    const int krv = bt601 ? (full ? 1436 : 1634) : (full ? 1613 : 1836);
    const int kgu = bt601 ? (full ? 352 : 401) : (full ? 192 : 218);
    const int kgv = bt601 ? (full ? 731 : 833) : (full ? 479 : 546);
    const int kbu = bt601 ? (full ? 1815 : 2066) : (full ? 1900 : 2163);
    auto clamp8 = [](int v) { return static_cast<uint8_t>(v < 0 ? 0 : v > 255 ? 255 : v); };
    const BYTE* uvp = data + static_cast<size_t>(pitch) * static_cast<size_t>(padded);
    for (int y = 0; y < h; y++) {
        const BYTE* yr = data + static_cast<size_t>(y) * static_cast<size_t>(pitch);
        const BYTE* uvr = uvp + static_cast<size_t>(y / 2) * static_cast<size_t>(pitch);
        uint8_t* o = rgba.data() + static_cast<size_t>(y) * static_cast<size_t>(w) * 4;
        for (int x = 0; x < w; x++) {
            const int Y = (yr[x] - yoff) * ky + 512;
            const int U = uvr[x & ~1] - 128, V = uvr[(x & ~1) + 1] - 128;
            o[4 * x + 0] = clamp8((Y + krv * V) >> 10);
            o[4 * x + 1] = clamp8((Y - kgu * U - kgv * V) >> 10);
            o[4 * x + 2] = clamp8((Y + kbu * U) >> 10);
            o[4 * x + 3] = 255;
        }
    }
    return ::nxrt::nvn::movie_write_rgba(tex, w, h, rgba.data()) ? need : 0;
}

// Copies the decoded sample of an output slot""")
    s = rep(s, " " * 8 + "if (cap < need) {\n", " " * 8 + "if (d->fmt == 3) {   // sshd : ABGR8 dans la texture NVN du jeu\n" + " " * 12 + "written = write_abgr_texture(d, data, pitch, padded, reinterpret_cast<uint64_t>(dst), cap);\n" + " " * 8 + "} else if (cap < need) {\n")
    # les diagnostics ne s'affichent plus qu'avec [media] movie_log
    s = rep(s, "if (dumps++ < 400) {", "if (g_log && dumps++ < 12) {")
    s = rep(s, 'if (d->copied < 3) NXLOG_I("movie", "GetOutputBuffer(%s)', 'if (g_log && d->copied < 3) NXLOG_I("movie", "GetOutputBuffer(%s)')
    # la sortie video n'avertit plus pour le format 3, qui est maintenant produit
    s = rep(s, "if (d->is_video && d->fmt != 4) NXLOG_W(", "if (d->is_video && d->fmt != 4 && d->fmt != 3) NXLOG_W(")
    save(MF, s, crlf)
    print("movie_mf.cpp : format 3 (ABGR8 -> texture NVN) ajoute")

# Patch 2 movie_mf.cpp : Extractor::SetDataSource(const char* path) lit le film dans la RomFS (sshd appelle cette variante).
import sys
p = r"<RECOMPIA>\runtime\src\media\movie_mf.cpp"
raw = open(p, "rb").read()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
if "SetDataSource(path): '%s'" in s:
    print("deja applique")
    sys.exit(0)

def rep(old, new):
    global s
    n = s.count(old)
    if n != 1:
        print("ancre trouvee %d fois : %r" % (n, old[:80]))
        sys.exit(1)
    s = s.replace(old, new)

rep('#include "nxrt/movie.h"\n', '#include "nxrt/movie.h"\n#include "nxrt/services_api.h"   // sshd : romfs_game_* pour SetDataSource(path)\n')

rep("void ext_set_source_path(::Ctx* c) {         // SetDataSource(const char* path) : sshd passe par un ClientStreamReader",
        "void ext_set_source_path(::Ctx* c) {  // SetDataSource(const char* path) : \"monture:/dossier/film.webm\", lu dans la RomFS du jeu (sans mods)")

rep('''NXLOG_W("movie", "Extractor::SetDataSource(path) is not supported (only the ClientStreamReader variant)");
    RET(ST_UNSUPPORTED);
}
void ext_set_source_mem''', '''Ext* e = ext_of(A0);
    const char* path = reinterpret_cast<const char*>(A1);
    if (!e || !path) { RET(ST_INVALID); return; }
    e->name = path;
    std::string rel = path;
    const size_t colon = rel.find(':');
    if (colon != std::string::npos) rel = rel.substr(colon + 1);
    while (!rel.empty() && rel[0] == '/') rel.erase(0, 1);
    const int64_t size = ::nxrt::services::fsapi::romfs_game_file_size(rel);
    if (size <= 0 || size > (int64_t{2} << 30)) {
        NXLOG_W("movie", "SetDataSource(path): '%s' not found in the RomFS (size %lld)", path, static_cast<long long>(size));
        RET(ST_FAILED);
        return;
    }
    std::unique_ptr<unsigned char[]> data(new (std::nothrow) unsigned char[static_cast<size_t>(size)]);
    if (!data) { RET(ST_FAILED); return; }
    const int64_t got = ::nxrt::services::fsapi::romfs_game_read(rel, 0, data.get(), static_cast<uint64_t>(size));
    NXLOG_I("movie", "SetDataSource(path): '%s', %lld of %lld bytes read from the RomFS", path, static_cast<long long>(got), static_cast<long long>(size));
    if (got != size) { RET(ST_FAILED); return; }
    if (!ext_open(e, data.get(), static_cast<size_t>(size))) { RET(ST_FAILED); return; }
    ext_start_worker(e);
    RET(ST_OK);
}
void ext_set_source_mem''')

out = s.replace("\n", "\r\n") if crlf else s
open(p, "wb").write(out.encode("utf-8"))
print("patch 2 applique (crlf=%s)" % crlf)

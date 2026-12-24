# Patch 3 : branche webm_reader.cpp dans movie_mf.cpp (ext_open) et ajoute libvorbis/libogg a media_deps.cmake.
import sys
MF = r"<RECOMPIA>\runtime\src\media\movie_mf.cpp"
CM = r"<RECOMPIA>\runtime\cmake\media_deps.cmake"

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

s, crlf = load(MF)
if "webm_create_source_reader" not in s:
    s = rep(s, "namespace nxrt::media {\nnamespace {\n",
            "namespace nxrt::media {\nHRESULT webm_create_source_reader(const uint8_t* data, size_t size, IMFSourceReader** out);   // sshd : webm_reader.cpp\nnamespace {\n")
    s = rep(s, "    ComPtr<IStream> st;\n",
            """~// sshd : WebM / Matroska (VP9, Vorbis) -> lecteur de webm_reader.cpp (libvpx, libvorbis) ; Media Foundation sinon
    bool own_reader = false;
    if (e->container == 2 || e->container == 3) {
        own_reader = SUCCEEDED(webm_create_source_reader(data, size, &e->rd));
        if (!own_reader) NXLOG_W("movie", "the webm reader refused the file: Media Foundation reads it");
    }
    if (!own_reader) {
    ComPtr<IStream> st;
""")
    s = rep(s, 'if (FAILED(hr)) { NXLOG_W("movie", "MFCreateSourceReaderFromByteStream 0x%08lx", static_cast<unsigned long>(hr)); return false; }\n',
            'if (FAILED(hr)) { NXLOG_W("movie", "MFCreateSourceReaderFromByteStream 0x%08lx", static_cast<unsigned long>(hr)); return false; }\n    }   // sshd : fin du chemin Media Foundation\n')
    save(MF, s, crlf)
    print("movie_mf.cpp : lecteur webm branche")
else:
    print("movie_mf.cpp : deja fait")

c, crlf = load(CM)
if "NXRT_HAVE_VORBIS" not in c:
    c = c.rstrip("\n") + """

# sshd : libvorbis + libogg (BSD-3-Clause), meme installation vcpkg (vcpkg install libvorbis:x64-windows-static), pour l'audio
# Vorbis des films WebM (src/media/webm_reader.cpp, qui decode aussi VP9 avec la libvpx ci-dessus).
find_path(NXRT_VORBIS_INCLUDE vorbis/codec.h PATHS ${_nxrt_vpx_inc} NO_DEFAULT_PATH)
find_library(NXRT_VORBIS_LIB NAMES vorbis PATHS ${_nxrt_vpx_lib} NO_DEFAULT_PATH)
find_library(NXRT_OGG_LIB NAMES ogg PATHS ${_nxrt_vpx_lib} NO_DEFAULT_PATH)
if(NXRT_VORBIS_INCLUDE AND NXRT_VORBIS_LIB AND NXRT_OGG_LIB)
    message(STATUS "nxrt: libvorbis ${NXRT_VORBIS_LIB}, libogg ${NXRT_OGG_LIB} (Vorbis audio of WebM movies)")
    target_include_directories(nxrt SYSTEM PRIVATE "${NXRT_VORBIS_INCLUDE}")
    target_link_libraries(nxrt PUBLIC "${NXRT_VORBIS_LIB}" "${NXRT_OGG_LIB}")
    target_compile_definitions(nxrt PRIVATE NXRT_HAVE_VORBIS=1)
else()
    message(STATUS "nxrt: libvorbis / libogg not found: no Vorbis audio in WebM movies")
    target_compile_definitions(nxrt PRIVATE NXRT_HAVE_VORBIS=0)
endif()
"""
    save(CM, c, crlf)
    print("media_deps.cmake : libvorbis/libogg ajoutes")
else:
    print("media_deps.cmake : deja fait")

# Patch movie_mf.cpp (Recompia) : objets movie::Extractor / movie::Decoder avec vtable invitee (sshd appelle par la vtable).
import sys
p = r"<RECOMPIA>\runtime\src\media\movie_mf.cpp"
raw = open(p, "rb").read()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
if "ext_dtor_delete" in s:
    print("deja applique")
    sys.exit(0)

def rep(old, new):
    global s
    n = s.count(old)
    if n != 1:
        print("ancre trouvee %d fois : %r" % (n, old[:80]))
        sys.exit(1)
    s = s.replace(old, new)

rep("constexpr uint64_t kObjMarker = 0x4e58524d4f564945ull;", "[[maybe_unused]] constexpr uint64_t kObjMarker = 0x4e58524d4f564945ull;")

rep("""// dont chaque entree est le thunk HLE de la methode. Le marqueur passe a +8 et l'objet hote a +0x10 : un objet movie:: SDK 11.4
// est assez grand (le jeu reserve 0x10 octets par objet embarque avant le sien, ec78bc : alloc 0x10).
""", """// dont chaque entree est le thunk HLE de la methode, et l'objet hote a +8. L'objet invite ne fait que 0x10 octets (ec78bc :
// alloc 0x10, align 4) : pas de place pour le marqueur "NXRMOVIE", c'est donc l'adresse de la vtable qui identifie un objet de
// l'hote. Le pointeur de vtable vise l'entree 2 (apres offset_to_top et typeinfo), comme en ABI Itanium.
""")

rep("Ext* ext_of(uint64_t guest) { return guest && rd64(guest) == kObjMarker ? reinterpret_cast<Ext*>(rd64(guest + 8)) : nullptr; }",
        "Ext* ext_of(uint64_t guest) { return guest && rd64(guest) == reinterpret_cast<uint64_t>(&g_ext_vtable[2]) ? reinterpret_cast<Ext*>(rd64(guest + 8)) : nullptr; }")
rep("Dec* dec_of(uint64_t guest) { return guest && rd64(guest) == kObjMarker ? reinterpret_cast<Dec*>(rd64(guest + 8)) : nullptr; }",
        "Dec* dec_of(uint64_t guest) { return guest && rd64(guest) == reinterpret_cast<uint64_t>(&g_dec_vtable[2]) ? reinterpret_cast<Dec*>(rd64(guest + 8)) : nullptr; }")

rep("wr64(A0, kObjMarker);\n    wr64(A0 + 8, reinterpret_cast<uint64_t>(e));",
        "wr64(A0, reinterpret_cast<uint64_t>(&g_ext_vtable[2]));\n    wr64(A0 + 8, reinterpret_cast<uint64_t>(e));")
rep("wr64(A0, kObjMarker);\n    wr64(A0 + 8, reinterpret_cast<uint64_t>(d));",
        "wr64(A0, reinterpret_cast<uint64_t>(&g_dec_vtable[2]));\n    wr64(A0 + 8, reinterpret_cast<uint64_t>(d));")

NEW_HANDLERS = """// ---- sshd : methodes atteintes seulement par la vtable invitee ----------------------------------------------------------------
// D0 : l'objet de 0x10 octets vient de l'allocateur du jeu, il n'est pas rendu ici (0x10 octets perdus par objet detruit).
void ext_dtor_delete(::Ctx* c) { ext_dtor(c); }
void ext_set_source_path(::Ctx* c) {         // SetDataSource(const char* path) : sshd passe par un ClientStreamReader
    NXLOG_W("movie", "Extractor::SetDataSource(path) is not supported (only the ClientStreamReader variant)");
    RET(ST_UNSUPPORTED);
}
void ext_set_source_mem(::Ctx* c) {          // SetDataSource(const void* data, int size)
    NXLOG_W("movie", "Extractor::SetDataSource(memory) is not supported (only the ClientStreamReader variant)");
    RET(ST_UNSUPPORTED);
}
void ext_unselect(::Ctx* c) {         // UnselectTrack(int)
    Ext* e = ext_of(A0);
    if (!e) { RET(ST_INVALID); return; }
    RET(ext_select_locked(e, static_cast<int>(A1), false));
}
void ext_sample_meta(::Ctx* c) {      // GetSampleMetaData(MediaData*) : aucune metadonnee par echantillon
    Ext* e = ext_of(A0);
    MD* m = md_of(A1);
    if (!e || !m) { RET(ST_INVALID); return; }
    m->e.clear();
    RET(ST_OK);
}
void ext_buffered_range(::Ctx* c) {   // GetBufferedRange(int64* start, int64* end) : fichier local, tout est disponible
    Ext* e = ext_of(A0);
    if (!e) { RET(ST_INVALID); return; }
    if (A1) wr64(A1, 0);
    if (A2) wr64(A2, static_cast<uint64_t>(e->duration_us));
    RET(ST_OK);
}
void dec_dtor_delete(::Ctx* c) { dec_dtor(c); }   // D0 : meme remarque que pour l'extracteur
void dec_reset(::Ctx* c) { dec_stop(c); }   // Reset : comme Stop, le jeu refait Configure/Start
void dec_flush(::Ctx* c) {     // Flush : vide les files ; si le decodeur tourne, toutes les entrees sont reproposees
    Dec* d = dec_of(A0);
    if (!d) { RET(ST_INVALID); return; }
    std::lock_guard<std::mutex> lk(d->m);
    dec_release_all(d);
    if (d->started) {
        for (int i = 0; i < d->nin; i++) { d->in_state[i] = IN_OFFERED; d->in_list[i] = i; }
        d->in_n = d->nin;
    }
    RET(ST_OK);
}
void dec_last_error(::Ctx* c) { RET(ST_OK); }
void dec_get_output_nofmt(::Ctx* c) {        // GetOutputBuffer(int, Buffer*) : x3 n'est pas un argument, il ne doit pas etre lu
    c->x[3] = 0;
    dec_get_output(c);
}
void dec_out_format(::Ctx* c) {       // GetOutputBufferFormat(int index, MediaData*)
    Dec* d = dec_of(A0);
    MD* m = md_of(A2);
    if (!d || !m) { RET(ST_INVALID); return; }
    fill_format(d, m);
    RET(ST_OK);
}

"""
rep("void movie_set_allocator(::Ctx* c)", NEW_HANDLERS + "void movie_set_allocator(::Ctx* c)")

INSTALL = """
        // sshd : vtables invitees, dans l'ordre de _ZTVN5movie9ExtractorE / _ZTVN5movie7DecoderE (subsdk1, analysis vt4.py)
        const Import kExtSlots[] = {
            {"_ZN5movie9ExtractorD2Ev", ext_dtor},
            {"_ZN5movie9ExtractorD0Ev", ext_dtor_delete},
            {"_ZN5movie9Extractor13SetDataSourceEPKc", ext_set_source_path},
            {"_ZN5movie9Extractor13SetDataSourceEPKvi", ext_set_source_mem},
            {"_ZN5movie9Extractor13GetTrackCountEPi", ext_track_count},
            {"_ZN5movie9Extractor21GetTrackConfigurationEiPNS_9MediaDataE", ext_track_config},
            {"_ZN5movie9Extractor11SelectTrackEi", ext_select},
            {"_ZN5movie9Extractor13UnselectTrackEi", ext_unselect},
            {"_ZN5movie9Extractor6SeekToEl", ext_seek},
            {"_ZN5movie9Extractor29GetTrackIndexForAvailableDataEPm", ext_track_for_data},
            {"_ZN5movie9Extractor4ReadEPNS_6BufferE", ext_read},
            {"_ZN5movie9Extractor7AdvanceEv", ext_advance},
            {"_ZN5movie9Extractor13GetSampleTimeEPl", ext_sample_time},
            {"_ZN5movie9Extractor17GetSampleMetaDataEPNS_9MediaDataE", ext_sample_meta},
            {"_ZN5movie9Extractor16GetBufferedRangeEPlS1_", ext_buffered_range},
            {"_ZN5movie9Extractor13SetDataSourceEPNS_18ClientStreamReaderEPKc", ext_set_source},
        };
        const Import kDecSlots[] = {
            {"_ZN5movie7DecoderD2Ev", dec_dtor},
            {"_ZN5movie7DecoderD0Ev", dec_dtor_delete},
            {"_ZN5movie7Decoder9ConfigureEPNS_9MediaDataE", dec_configure},
            {"_ZN5movie7Decoder20RegisterClientEventsEPNS_13DecoderEventsE", dec_register_events},
            {"_ZN5movie7Decoder15GetOutputFormatEPNS_9MediaDataE", dec_get_format},
            {"_ZN5movie7Decoder5StartEv", dec_start},
            {"_ZN5movie7Decoder4StopEv", dec_stop},
            {"_ZN5movie7Decoder5ResetEv", dec_reset},
            {"_ZN5movie7Decoder5FlushEv", dec_flush},
            {"_ZN5movie7Decoder23AcquireInputBufferIndexEPiS1_", dec_acquire_input},
            {"_ZN5movie7Decoder14GetInputBufferEiPNS_6BufferE", dec_get_input},
            {"_ZN5movie7Decoder24SendInputBufferForDecodeEiiilj", dec_send_input},
            {"_ZN5movie7Decoder24AcquireOutputBufferIndexEPiPlPjS1_", dec_acquire_output},
            {"_ZN5movie7Decoder15GetOutputBufferEiPNS_6BufferE", dec_get_output_nofmt},
            {"_ZN5movie7Decoder19GetOutputBufferSizeEPiS1_", dec_output_size},
            {"_ZN5movie7Decoder24ReleaseOutputBufferIndexEi", dec_release_output},
            {"_ZN5movie7Decoder12GetLastErrorEv", dec_last_error},
            {"_ZN5movie7Decoder15GetOutputBufferEiPNS_6BufferEPNS_9MediaDataE", dec_get_output},
            {"_ZN5movie7Decoder21GetOutputBufferFormatEiPNS_9MediaDataE", dec_out_format},
        };
        static_assert(sizeof(kExtSlots) / sizeof(kExtSlots[0]) == 16, "Extractor vtable: 16 methods");
        static_assert(sizeof(kDecSlots) / sizeof(kDecSlots[0]) == 19, "Decoder vtable: 19 methods");
        for (size_t k = 0; k < 16; k++) g_ext_vtable[2 + k] = hle_register(kExtSlots[k].name, kExtSlots[k].fn);
        for (size_t k = 0; k < 19; k++) g_dec_vtable[2 + k] = hle_register(kDecSlots[k].name, kDecSlots[k].fn);
        g_vtables = true;
        NXLOG_I("movie", "guest vtables ready: Extractor 16 methods, Decoder 19 methods");"""
rep('NXLOG_I("movie", "movie:: on Media Foundation: %zu imports routed to the host", kImportCount);',
        'NXLOG_I("movie", "movie:: on Media Foundation: %zu imports routed to the host", kImportCount);' + INSTALL)

out = s.replace("\n", "\r\n") if crlf else s
open(p, "wb").write(out.encode("utf-8"))
print("patch applique (crlf=%s)" % crlf)

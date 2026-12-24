# Patch 4 movie_mf.cpp : evenements client des decodeurs (movie::DecoderEvents), que sshd attend au lieu d'interroger.
# DecoderEvents = 4 pointeurs nn::os::EventType : +0 entree disponible, +8 sortie disponible, +0x10 format, +0x18 erreur
# (smo-recomp runtime/services/nnmovie_mf.c, GPL-3.0). L'evenement d'erreur n'est jamais signale ici.
import sys
p = r"<RECOMPIA>\runtime\src\media\movie_mf.cpp"
raw = open(p, "rb").read()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
if "dec_notify" in s:
    print("deja applique")
    sys.exit(0)

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        print("ancre trouvee %d fois (attendu %d) : %r" % (n, count, old[:80]))
        sys.exit(1)
    s = s.replace(old, new)

# le decodeur retient si l'evenement de format est parti
rep("bool warned_small = false, warned_token = false;", "bool warned_small = false, warned_token = false;\n    bool fmt_signalled = false;   // sshd : evenement de format (DecoderEvents + 0x10) deja signale")

# plus d'avertissement : les evenements sont maintenant signales
rep('if (A1 && (rd64(A1) || rd64(A1 + 8))) NXLOG_W("movie", "Decoder client events with real event objects are not signalled (the game polls)");',
        'if (A1) NXLOG_I("movie", "Decoder(%s) client events: input %llx output %llx format %llx error %llx", d->is_video ? "video" : "audio",\n     static_cast<unsigned long long>(rd64(A1)), static_cast<unsigned long long>(rd64(A1 + 8)), static_cast<unsigned long long>(rd64(A1 + 0x10)),\n     static_cast<unsigned long long>(rd64(A1 + 0x18)));')

WRAP = """// ---- sshd : evenements client (DecoderEvents) ------------------------------------------------------------------------------
// Apres chaque appel qui peut rendre des tampons disponibles, le jeu est reveille par ses evenements nn::os (SignalEvent du SDK,
// appele sur le thread du jeu) : entree (+0) quand des index d'entree sont offerts, sortie (+8) quand des images sont pretes,
// format (+0x10) une fois au premier demarrage. Signaler un evenement deja signale ne fait rien de plus.
void dec_event(::Ctx* c, Dec* d, int which) {
    static const uint64_t fn = module_find_symbol("_ZN2nn2os11SignalEventEPNS0_9EventTypeE");
    if (!fn || !d->events) return;
    const uint64_t ev = rd64(d->events + 8 * static_cast<uint64_t>(which));
    if (ev) gcall(c, fn, ev, 0, 0, 0, 0);
}
void dec_notify(::Ctx* c, uint64_t obj) {
    Dec* d = dec_of(obj);
    if (!d) return;
    bool in = false, out = false, fmt = false;
    {
        std::lock_guard<std::mutex> lk(d->m);
        in = d->started && d->in_n > 0;
        out = d->out_n > 0;
        if (d->started && !d->fmt_signalled) { d->fmt_signalled = true; fmt = true; }
    }
    if (fmt) dec_event(c, d, 2);
    if (out) dec_event(c, d, 1);
    if (in) dec_event(c, d, 0);
}
#define SSHD_DEC_EV(name) \\
    void name##_ev(::Ctx* c) { const uint64_t obj = A0; name(c); const uint64_t r = c->x[0]; dec_notify(c, obj); c->x[0] = r; }
SSHD_DEC_EV(dec_start)
SSHD_DEC_EV(dec_send_input)
SSHD_DEC_EV(dec_release_output)
SSHD_DEC_EV(dec_flush)
SSHD_DEC_EV(dec_acquire_output)
#undef SSHD_DEC_EV

"""
rep("void movie_set_allocator(::Ctx* c)", WRAP + "void movie_set_allocator(::Ctx* c)")

# les tables (imports et vtable) pointent vers les enveloppes
rep(", dec_start},", ", dec_start_ev},", 2)
rep(", dec_send_input},", ", dec_send_input_ev},", 2)
rep(", dec_release_output},", ", dec_release_output_ev},", 2)
rep(", dec_acquire_output},", ", dec_acquire_output_ev},", 2)
rep(", dec_flush},", ", dec_flush_ev},", 1)

out = s.replace("\n", "\r\n") if crlf else s
open(p, "wb").write(out.encode("utf-8"))
print("patch 4 applique (crlf=%s)" % crlf)

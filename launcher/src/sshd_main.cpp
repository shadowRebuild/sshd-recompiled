// SPDX-License-Identifier: GPL-3.0-or-later
// sshd.exe : lanceur natif Windows de la recompilation statique de The Legend of Zelda: Skyward Sword HD
// (Switch 1, 01002DA013484000, v1.0.1). Séquence de démarrage reprise de Recompia game-build/src/pkp_main.cpp (GPL-3.0-or-later),
// réduite à l'essentiel et sans aucun élément propre à l'autre jeu.
//
// Ce que fait ce fichier (ce que le noyau et le loader Horizon font avant la première instruction invitée) :
//   1. enregistrer l'identité du jeu (nxrt::game::Info) ;
//   2. démarrer le runtime nxrt (espace d'adressage, services, journal) ;
//   3. optionnel : fenêtre + Vulkan + back end NVN ([boot] gfx = window | headless | null) ;
//   4. mapper les 5 NSO de l'ExeFS à leurs bases, enregistrer les fonctions traduites, lier ;
//   5. adopter le thread hôte comme thread principal invité et entrer dans rtld à l'offset 0.
//
// Aucun code ni donnée du jeu n'est dans ce fichier. Le jeu est lu depuis le dump de l'utilisateur.
//
//   sshd [--exefs DIR] [--romfs DIR] [--ini FILE] [--log FILE] [--gfx window|headless|null] [--max-seconds N]

#include <windows.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>

#include "nxrt/config.h"
#include "nxrt/dispatch.h"
#include "nxrt/game.h"
#include "nxrt/gfx.h"
#include "nxrt/kernel.h"
#include "nxrt/log.h"
#include "nxrt/memory.h"
#include "nxrt/module.h"
#include "nxrt/nvn.h"
#include "nxrt/nvn_backend.h"
#include "nxrt/nxmodule.h"
#include "nxrt/platform.h"
#include "nxrt/play.h"
#include "nxrt/runtime.h"
#include "nxrt/services.h"

extern "C" {
extern const NxModule nxmod_main;    extern const uint32_t nxmod_main_abi;
extern const NxModule nxmod_sdk;     extern const uint32_t nxmod_sdk_abi;
extern const NxModule nxmod_subsdk0; extern const uint32_t nxmod_subsdk0_abi;
extern const NxModule nxmod_subsdk1; extern const uint32_t nxmod_subsdk1_abi;
extern const NxModule nxmod_rtld;    extern const uint32_t nxmod_rtld_abi;
}

const nxrt::play::GamePlay* sshd_game_play();    // sshd_controls.cpp : point d'accroche par image du mode play
const nxrt::play::GameDefaults* sshd_play_defaults();   // sshd_controls.cpp : touches clavier et souris par defaut

namespace {

struct GameModule {
    const char* file;
    const NxModule* nx;
    const uint32_t* abi;
    uint64_t base;      // doit être égal à nx->base : les adresses sont figées dans le code généré
};

// Ordre de chargement = celui de la console : le module d'entrée (rtld) d'abord.
const GameModule kModules[] = {
    {"rtld",    &nxmod_rtld,    &nxmod_rtld_abi,    0x7700000000ull},
    {"main",    &nxmod_main,    &nxmod_main_abi,    0x7100000000ull},
    {"subsdk0", &nxmod_subsdk0, &nxmod_subsdk0_abi, 0x7600000000ull},
    {"subsdk1", &nxmod_subsdk1, &nxmod_subsdk1_abi, 0x7680000000ull},
    {"sdk",     &nxmod_sdk,     &nxmod_sdk_abi,     0x7500000000ull},
};

// Faits du titre tirés de control.nacp et main.npdm du dump (lus par analysis/tools, valeurs reportées ici, aucune donnée du jeu) :
// UserAccountSaveDataSize 1 Mio, journal 1 Mio, pas de sauvegarde device/cache, SaveDataOwnerId = program id,
// SupportedLanguageFlag 0x7bff, pile principale 1 Mio, priorité 44, cœur 0.
void sshd_title_defaults(nxrt::services::TitleProfile& p) {
    p.program_id = 0x01002DA013484000ull;
    p.name = "The Legend of Zelda: Skyward Sword HD";
    p.display_version = "1.0.1";
    p.supported_languages = 0x7bff;
    p.save_data_owner_id = 0x01002DA013484000ull;
    p.account_save_size = 0x100000;
    p.account_save_journal = 0x100000;
    p.main_thread_stack = 0x100000;
    p.main_thread_priority = 44;
    p.main_thread_core = 0;
}

nxrt::game::Info make_info() {
    nxrt::game::Info g;
    g.id = "sshd";
    g.title = "The Legend of Zelda: Skyward Sword HD";
    g.product = "SSHD Recomp";
    g.short_title = "SSHD Recomp";
    g.program_id = 0x01002DA013484000ull;
    g.version = "1.0.1";
    g.main_base = 0x7100000000ull;
    g.main_build = "5441af3c89f97e1d";      // build id de main (début, hexadécimal minuscule)
    g.main_build_name = "1.0.1";
    g.platform = nxrt::game::Platform::Switch1;
    g.exe_name = "sshd.exe";
    g.game_ini = "sshd.ini";
    g.save_folder = "SSHDRecomp";
    g.romfs_min_files = 876;          // mesuré : 876 fichiers, 7 552 053 688 octets (RAPPORT_PHASE1.md)
    g.romfs_min_bytes = 7552053688ull;
    g.languages = 0x7bff;
    g.title_defaults = sshd_title_defaults;
    g.play_defaults = sshd_play_defaults();
    g.play = sshd_game_play();
    return g;
}
nxrt::game::Info g_info = make_info();

std::unique_ptr<nxrt::gfx::Device> g_dev;
std::unique_ptr<nxrt::gfx::Renderer> g_ren;

[[noreturn]] void die(const char* fmt, const char* a = "", const char* b = "") {
    NXLOG_E("boot", fmt, a, b);
    nxrt::log_flush();
    std::fprintf(stderr, "sshd: ");
    std::fprintf(stderr, fmt, a, b);
    std::fprintf(stderr, "\n");
    std::exit(1);
}

std::string join(const std::string& dir, const char* f) {
    if (dir.empty()) return f;
    const char last = dir.back();
    return (last == '/' || last == '\\') ? dir + f : dir + "/" + f;
}

DWORD WINAPI deadline_thread(void* p) {
    Sleep(static_cast<DWORD>(reinterpret_cast<uintptr_t>(p)));
    NXLOG_I("boot", "--max-seconds atteint : arrêt");
    nxrt::log_flush();
    ExitProcess(0);
}

}  // namespace

// Remplace le trampoline de rtld à 0x770000146c (config sshd, overrides). Code d'origine :
//   146c: mov x0, x30        1478: ldr w2, [x30](x30 = 0x1474 : mot de données qui suit le bl)
//   1470: bl 0x1478   147c: sxtw x2, w2 ; add x2, x2, x30
//   1474: .word off          1484: mov w1, #1 ; str w1, [x2] ; mov x30, x0 ; ret
// Effet : écrit 1 (32 bits) à 0x1474 + off et revient à l'appelant d'origine. Les registres touchés reçoivent les mêmes valeurs.
extern "C" void h_sshd_rtld_flag(::Ctx* c) {
    const uint64_t word = 0x7700001474ull;
    const int32_t off = *reinterpret_cast<const int32_t*>(word);
    const uint64_t flag = word + static_cast<int64_t>(off);
    *reinterpret_cast<uint32_t*>(flag) = 1u;
    c->x[0] = c->x[30];
    c->x[1] = 1;
    c->x[2] = flag;
}

// Un clic dans la console Windows (mode "Edition rapide") suspend toute ecriture vers elle : le premier
// avertissement du journal figerait alors le jeu. On desactive ce mode au demarrage.
static void disable_console_quick_edit() {
    HANDLE in = CreateFileW(L"CONIN$", GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, 0, nullptr);
    if (in == INVALID_HANDLE_VALUE) return;
    DWORD mode = 0;
    if (GetConsoleMode(in, &mode)) SetConsoleMode(in, (mode & ~static_cast<DWORD>(ENABLE_QUICK_EDIT_MODE)) | ENABLE_EXTENDED_FLAGS);
    CloseHandle(in);
}
int main(int argc, char** argv) {
    disable_console_quick_edit();
    // Le pilote DirectInput de SDL bloque SDL_Init sur certaines machines (enumeration des peripheriques HID sans fin) : les manettes
    // passent par HIDAPI (PS4/PS5/Switch), RawInput et WGI (XInput). Il reste activable : SDL_JOYSTICK_DIRECTINPUT=1 dans l'environnement.
    if (!std::getenv("SDL_JOYSTICK_DIRECTINPUT")) _putenv_s("SDL_JOYSTICK_DIRECTINPUT", "0");
    nxrt::game::set_current(&g_info);    // avant tout ce qui lit l'identité du jeu

    std::string exefs = "exefs", romfs, gfx = "window";
    const char* ini = nullptr;
    const char* logp = "sshd.log";
    long max_seconds = 0;
    for (int i = 1; i < argc; ++i) {
 const std::string a = argv[i];
        auto next = [&](const char* what) -> const char* {
            if (i + 1 >= argc) die("option %s sans valeur", what);
            return argv[++i];
        };
        if (a == "--exefs") exefs = next("--exefs");
        else if (a == "--romfs") romfs = next("--romfs");
        else if (a == "--ini") ini = next("--ini");
        else if (a == "--log") logp = next("--log");
 else if (a == "--gfx") gfx = next("--gfx");
        else if (a == "--max-seconds") max_seconds = std::strtol(next("--max-seconds"), nullptr, 10);
        else die("option inconnue : %s", a.c_str());
    }

    nxrt::InitOptions opt;
    opt.ini_path = ini;
    opt.log_path = logp;
    if (!nxrt::init(opt)) die("démarrage du runtime impossible (espace d'adressage)");
    if (!romfs.empty()) nxrt::config_set("fs", "romfs", romfs.c_str());
    else if (!nxrt::config_has("fs", "romfs")) nxrt::config_set("fs", "romfs", "romfs");
    nxrt::config_set("fs", "exefs", exefs.c_str());
    nxrt::config_set("process", "program_id", "0x01002DA013484000");
    NXLOG_I("boot", "%s %s : exefs '%s'", g_info.title, g_info.version, exefs.c_str());

    if (max_seconds > 0)
        CreateThread(nullptr, 0, deadline_thread, reinterpret_cast<void*>(static_cast<uintptr_t>(max_seconds * 1000)), 0, nullptr);

    // Graphismes : front end NVN, puis back end Vulkan (window / headless) ou aucun GPU (null)
    bool play_started = false;
    nxrt::nvn::install();
    if (gfx == "null") {
 if (!nxrt::nvn::install_null_backend()) die("back end NVN null impossible (voir le journal)");
    } else if (gfx == "window" || gfx == "headless") {
        const bool headless = gfx == "headless";
        nxrt::play::DisplayConfig disp;
 if (!headless) {
     disp = nxrt::play::display();
     nxrt::platform::init(nxrt::play::platform_options());
     nxrt::platform::WindowDesc wd;
     wd.title = g_info.product;
     wd.width = disp.width;
     wd.height = disp.height;
     wd.focusable = disp.takes_focus;
     if (!nxrt::platform::create_window(wd)) die("création de la fenêtre impossible (Vulkan 1.3 requis, voir sshd.log)");
        }
 nxrt::gfx::DeviceDesc dd;
 dd.headless = headless ? 1 : 0;
 std::string err;
        g_dev = nxrt::gfx::Device::create(dd, &err);
        if (!g_dev) die("périphérique graphique : %s", err.c_str());
        nxrt::gfx::RendererDesc rd;
 if (!headless) rd.present_mode = disp.present_mode;
        g_ren = nxrt::gfx::Renderer::create(*g_dev, rd, &err);
        if (!g_ren) die("renderer : %s", err.c_str());
 nxrt::nvn::BackendDesc bd;
        bd.device = g_dev.get();
 bd.renderer = g_ren.get();
        if (!headless) {
     bd.limiter = nxrt::play::limiter();
     bd.keep_aspect = disp.keep_aspect;
        }
        if (!nxrt::nvn::install_backend(bd)) die("back end NVN impossible (voir le journal)");
        nxrt::play::StartOptions po;
        po.device = g_dev.get();
        po.renderer = g_ren.get();
        po.window = !headless;
        po.overlay = !headless;
 nxrt::play::start(po);
        play_started = true;
    } else {
 die("--gfx %s : valeurs possibles window, headless, null", gfx.c_str());
    }
    if (!play_started) {
        nxrt::play::StartOptions po;
 po.overlay = false;
        nxrt::play::start(po);
    }

    // 1-2. mapper chaque NSO et enregistrer ses fonctions traduites
    for (const GameModule& g : kModules) {
        nxrt::LoadOptions lo;
        lo.name = g.file;
        lo.base = g.base;
        std::string err;
        const std::string path = join(exefs, g.file);
 nxrt::Module* m = nxrt::module_load_nso_file(path.c_str(), lo, &err);
        if (!m) die("chargement de %s impossible : %s", path.c_str(), err.c_str());
        if (m->base() != g.nx->base) die("le module %s n'est pas à la base pour laquelle il a été traduit", g.file);
 if (g.base == g_info.main_base && m->build_id().compare(0, std::strlen(g_info.main_build), g_info.main_build) != 0)
     die("main n'est pas la version 1.0.1 attendue (build id %s)", m->build_id().substr(0, 16).c_str());
        const nxrt::RegResult r = nxrt::nxmodule_register(m, g.nx, *g.abi);
        if (!r.ok()) die("module traduit %s refusé : %s", g.file, r.message.c_str());
    }

    // Le jeu n'atteint NVN que par nvnBootstrapLoader (import de main défini par sdk) : on le force sur le front end du runtime.
    nxrt::module_override_symbol("nvnBootstrapLoader");
    if (const uint64_t def = nxrt::nxmodule_find_export("nvnBootstrapLoader"))
 if (nxrt::HleFn fn = nxrt::hle_lookup("nvnBootstrapLoader")) nxrt::fn_register(def, fn);

    // 3. édition des liens : par défaut le rtld traduit du jeu reloge les modules, comme sur la console
    if (nxrt::config_get_str("boot", "link", "rtld") == "host") {
        if (!nxrt::module_link_all()) die("édition des liens impossible (voir le journal)");
    } else {
        nxrt::module_protect_all();
    }

    // 4. thread principal : main.npdm demande 1 Mio de pile, priorité 44, cœur 0
    const uint32_t h = nxrt::kernel::main_thread_adopt(1ull << 20, "main");
    if (!h) die("création du thread principal impossible");
    ::Ctx* ctx = nxrt::kernel::current_ctx();
    if (!nxrt::fn_lookup(kModules[0].base)) die("le rtld traduit n'a pas de fonction à son entrée");

    // 5. première instruction : rtld offset 0, x0 = 0, x1 = handle du thread principal
    ctx->x[0] = 0;
    ctx->x[1] = h;
    ctx->x[30] = 0;
    NXLOG_I("boot", "entrée dans rtld à 0x%llx", static_cast<unsigned long long>(kModules[0].base));
    nxrt::dispatch_call(ctx, kModules[0].base);

    NXLOG_I("boot", "la fonction d'entrée est revenue (x0 = 0x%llx)", static_cast<unsigned long long>(ctx->x[0]));
    nxrt::play::stop();
    nxrt::kernel::main_thread_release();
    nxrt::shutdown();
    return static_cast<int>(ctx->x[0] & 0xff);
}

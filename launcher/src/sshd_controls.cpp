// SSHD Recomp : touches clavier et souris par défaut (fichier controls.ini du runtime nxrt, play_types.h).
// Rôles d'après la disposition officielle « manette seule » de Skyward Sword HD :
//   stick gauche : déplacement ; stick droit : épée / visée (caméra en maintenant L) ; A : action ; B : ranger, maintenir = courir ;
//   X : harpe ; Y : recentrer la caméra ; L : regarder autour ; R : bourse ; ZL : cibler / recentrer ; ZR : objets ;
//   R3 : estoc ; L3 : bouclier ; + : inventaire ; - : carte ; croix haut : vue subjective / radar, bas : Fay, droite : aide.
// Manettes PS4 / Xbox (revision 2) : boutons A B X Y lus par l'etiquette (Croix = A, Rond = B, Carre = X, Triangle = Y) ;
// L1/LB = L, R1/RB = R, L2/LT = ZL, R2/RT = ZR, Options/Menu = +, Share/Vue = -, pave tactile PS4 = - (carte), L3/R3 = clic des sticks. Le joueur peut tout changer dans controls.ini.
#include "nxrt/game.h"
#include "nxrt/config.h"
#include "nxrt/frame_limiter.h"
#include "nxrt/hooks.h"
#include "nxrt/log.h"
#include "nxrt/play.h"
#include "play_game.h"
#include "play_types.h"

namespace {

constexpr const char* kSettingsText = R"INI(
[meta]
defaults_rev = 2

[display]
fps_limit = 60

[pad]
label_abxy = 1

[padmap]
touchpad = MINUS

[bindings.all]
W = move_forward
S = move_back
A = move_left
D = move_right
Up = look_up
Down = look_down
Left = look_left
Right = look_right
E = btn_a
Return = btn_a
Keypad Enter = btn_a
Space = btn_b
Left Shift = btn_b
Backspace = btn_b
X = btn_x
C = btn_y
Left Alt = btn_l
R = btn_r
Q = btn_zl
Mouse3 = btn_zl
F = btn_zr
Mouse1 = btn_zr
Left Ctrl = btn_rstick
V = btn_lstick
Escape = btn_plus
M = btn_minus
Tab = btn_minus
1 = dpad_up
2 = dpad_down
3 = dpad_left
4 = dpad_right

[bindings.menu]
WheelUp = dpad_up
WheelDown = dpad_down
)INI";

}  // namespace

// Revision 2 : manettes PS4 / Xbox lues par l'etiquette (Xbox A = A, Croix = A, Rond = B, Carre = X, Triangle = Y) ;
// un controls.ini encore sur l'ancienne valeur d'usine (0) passe a 1, un choix du joueur reste.
constexpr nxrt::play::GameDefaultChange kChanges[] = {
    {2, "pad", "label_abxy", "0", "1"},
};

const nxrt::play::GameDefaults* sshd_play_defaults() {
    static const nxrt::play::GameDefaults d = [] {
 nxrt::play::GameDefaults g;
        g.settings_text = kSettingsText;
               g.defaults_rev = 2;
        g.changes = kChanges;
        g.change_count = sizeof kChanges / sizeof kChanges[0];
        return g;
    }();
    return &d;
}

// Mode play du runtime : la fonction du jeu appelee une fois par image (point d'accroche du clavier, de la souris et du limiteur).
// main 0x7100ed5708 : mise a jour des manettes (appelle nn::hid::GetNpadState), appelee par vtable. Valeur a confirmer a l'execution.
// Le jeu avance d'un pas fixe par image (calibre pour 60 images/s comme sur la Switch) : au-dela de 60, tout va plus vite
// (165 images/s = 2,75 fois trop vite). Plafond du jeu a 60, quel que soit [display] fps_limit.
constexpr double kSshdMaxFps = 60.0;

// Vitesse du jeu : [sshd] game_speed (1 = vitesse de la Switch, 2 = pas de 1,0 a 60 images/s). Le jeu calcule chaque image son pas
// de logique (main 0x710104a4e8..4f8 : 0,5 en mode 60, 1,0 en mode 30) et le range par main 0x710104a4fc (str s0, [x8, #0xd38]) :
// le site inline de cette instruction (recomp/games/sshd/sites_main.txt) multiplie s0 juste avant.
float g_game_speed = 1.0f;
void sshd_speed_hook(::Ctx* c, uint64_t, void*) { c->v[0].f[0] *= g_game_speed; }
void sshd_install(uint64_t, nxrt::play::GameHost*, const nxrt::play::Settings&) {
    {
        double sp = nxrt::config_get_double("sshd", "game_speed", 1.0);
        if (!(sp >= 0.25 && sp <= 4.0)) sp = 1.0;
        g_game_speed = static_cast<float>(sp);
        if (sp != 1.0) nxrt::hook_add_inline(0x710104a4fcull, &sshd_speed_hook);
        NXLOG_I("sshd", "game speed %.2fx ([sshd] game_speed; 1 = the Switch's speed)", sp);
    }
    if (nxrt::FrameLimiter* lim = nxrt::play::limiter()) {
        lim->set_max_fps(kSshdMaxFps);
 NXLOG_I("sshd", "frame rate: game ceiling %.0f fps (the game's step is fixed per frame; a higher cap would speed it up)", kSshdMaxFps);
    }
}

const nxrt::play::GamePlay* sshd_game_play() {
    static const nxrt::play::GamePlay p = [] {
        nxrt::play::GamePlay g;
        g.frame_update = 0xed5708;
 g.install = &sshd_install;
        return g;
    }();
    return &p;
}

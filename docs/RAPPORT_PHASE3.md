# Skyward Sword HD : rapport de la phase 3 (mis à jour le 24/12/2026, soir)

## Résultat : le jeu passe l'intro, l'écran titre et la création d'une partie, puis lance les premières scènes 3D

`<WORK>\build\sshd.exe` (Windows x64, clang-cl) :
- contient les 5 modules du jeu traduits d'ARM64 en C++ puis compilés : **111 913 fonctions** (main 45 960, sdk 38 322, subsdk0 13 943, subsdk1 13 641, rtld 46). Il reste **une seule instruction non traduite** (rtld 0x4c, des octets de données), jamais exécutée ;
- est lié au runtime open source **nxrt** (Recompia, GPL-3.0-or-later), qui remplace Horizon OS : services, threads, fichiers, sauvegardes, audio XAudio2, entrées SDL3, NVN → Vulkan.

**Pas encore jouable au sens propre.** Le parcours vérifié par scénario automatique est le suivant : intro vidéo → `+` (passer) → écran titre → `A` → sélection de fichier → stick + `A` sur un emplacement vide → saisie du nom → **sauvegarde écrite** → chargement de Célesbourg (`F000`) → scènes 3D en cinématique. La prise en main de Link n'a pas encore été atteinte ni testée.

### Ce qui est vérifié à l'exécution (journaux dans `<WORK>\run`)
| Élément | Résultat | Journal |
|---|---|---|
| Démarrage | rtld, init C++, nnMain, services, tas de 2 470 Mo, RomFS | vt_jeu2b.log |
| Shaders | **1 926 / 1 926** traduits en SPIR-V (cache `shader_cache\spirv`) | sshd_run4.log |
| Vidéo d'intro `THP/Demo01_01.webm` (VP9 1080p + Vorbis) | Décodée et transmise au jeu, fermée proprement quand on la passe avec `+` | vt_jeu2b.log |
| Écran titre, sélection de fichier | Atteints. Le curseur se déplace au **stick gauche** (la croix seule ne sélectionne rien) | vt_titre3b.log |
| Saisie du nom (applet swkbd 0x11) | Clavier à l'écran de l'overlay, ou réponse automatique `[applet] swkbd_text` | vt_jeu2b.log |
| Filtre de mots (`nn::ngc`) | Réponse côté hôte, le nom est accepté | vt_jeu2b.log |
| Sauvegarde | `wiiking2.sav` (122 400 octets) écrite. Elle est maintenant dans **`<WORK>\save`** (`[fs] save_dir`) | vt_save.log |
| Scènes 3D après le nom | 94 s sans plantage. Captures : scènes sombres, noir, puis scène claire avec bandes noires (cinématique). **Non vérifié visuellement** | `analysis/captures/planche_jeu2.png` |
| Mode fenêtre | Vulkan (RX 6950 XT), manette PS4 (HIDAPI, gyroscope) | vw6.log |

## Modifications faites (toutes hors du dossier du jeu)
| Fichier | Modification | Pourquoi |
|---|---|---|
| `Recompia/recomp/games/sshd/config.py` | Modules, bases, override de rtld 0x146c | Configuration nxrecomp du jeu |
| `Recompia/recomp/nxrecomp/module_emit.py` | Table de fonctions triée, overrides limités au module | Le runtime refusait une table non triée |
| **`Recompia/recomp/nxrecomp/jumptables.py`** | `_bound` : le `b.hi`/`b.hs` est cherché jusqu'au chargement de la table (au lieu de 5 instructions), tant qu'aucune instruction ne modifie les drapeaux et que le flot ne sort pas | Dans main 0x7100f44994, le `cmp w8,#0x27a` est suivi de 8 écritures avant le `b.hi`. La table (636 cas) était donc lue sans borne, avec 256 entrées par défaut, et le cas 471 manquait : `GUEST TRAP` juste après la saisie du nom. main retraduit |
| `Recompia/runtime/CMakeLists.txt` | `movie_posix.cpp` exclu sous Windows | |
| `Recompia/runtime/src/services/am.cpp` | Applet 0x0C : `ControllerSupportResultInfo` | Le jeu relançait l'applet en boucle |
| **`Recompia/runtime/src/services/ngc_hle.cpp`** (nouveau) + `core/runtime.cpp` | `nn::ngc::ProfanityFilter` côté hôte (constructeur, destructeur, Initialize, SetMaskMode, SkipAtSignCheck, MaskProfanityWordsInText → 0 mot). Option `[hle] ngc` (activée par défaut) | Le filtre monte l'archive système NgWord (0x0100000000000823), absente hors console et non distribuable : `svcBreak` (Result 2-1002) |
| `Recompia/runtime/src/media/movie_mf.cpp` | Voir ci-dessous | Vidéos de sshd |
| `Recompia/runtime/src/media/webm_reader.cpp` | `IMFSourceReader` pour WebM (EBML, VP9/VP8 par libvpx, Vorbis par libvorbis) | Media Foundation ne décode pas ces formats |
| `Recompia/runtime/src/gfx/nvn/api_texture.cpp` | `nxrt::nvn::movie_write_rgba` | Sortie vidéo dans une texture NVN |
| `Recompia/runtime/cmake/media_deps.cmake` | libvorbis + libogg | |
| `Recompia/runtime/src/kernel/kernel_sync.cpp` | Avertissement de diagnostic (`CancelSynchronization`) | Sans effet sur le comportement |
| `work/sshd/sshd-recomp/src/sshd_main.cpp` | Lanceur, `h_sshd_rtld_flag`, DirectInput de SDL désactivé par défaut | DirectInput bloquait `SDL_Init` ; réactivable avec `SDL_JOYSTICK_DIRECTINPUT=1` |
| Build (`CMakeCache`) | `NXRT_TEST_SCRIPTS=ON` | Scénarios de test (`[test] script=`) ; les autres outils de test restent désactivés |

### movie_mf.cpp (rappel)
Vtables invitées (Extractor 16 méthodes, Decoder 19), `SetDataSource(path)` lu dans la RomFS, événements client signalés par `nn::os::SignalEvent`, format 3 (ABGR8) écrit dans le `NVNtexture` du jeu après conversion NV12 → RGBA.

### Bibliothèques ajoutées (vcpkg, `<DEVTOOLS>\vcpkg`, x64-windows-static)
libvpx 1.17.0 (BSD-3-Clause), libvorbis 1.3.7 et libogg 1.3.6 (BSD-3-Clause), à citer dans THIRD_PARTY_NOTICES en cas de distribution du runtime.

### Fonction reconstruite à la main
rtld 0x146c → `h_sshd_rtld_flag` (trampoline au retour non standard, remplacé par une fonction qui produit le même effet).

## Tester soi-même
- Jeu normal : `analysis\tools\run_sshd.cmd window 600 jeu.log` (ini `run\sshd.ini`), puis jouer à la manette. Le clavier de saisie du nom s'affiche dans l'overlay (F1 = menu de l'overlay).
- Scénario automatique : `run_sshd.cmd window 180 vt.log sshd_jeu2.ini` (scénario `analysis/scenarios/jeu2.nxs`, captures dans `run\ttout\shots`).
- Planche de captures : `python analysis\tools\planche.py <dossier> "j*.png" sortie.png`.

## Ajouts du 24/12 (suite)
- **Autres modules retraduits** avec le correctif `jumptables` : sdk (4 fichiers changés), subsdk0 (3), subsdk1 (5). Les différences sont uniquement des `switch` désormais bornés. Outil `lift_cmp.cmd` (traduit dans `gen_cmp` puis compare).
- **Longue session automatique** (`jeu3.nxs`, 4 min de `A`) : 286 s sans plantage, ouverture du jeu traversée, puis scène fixe. **Les déplacements fonctionnent** (`jeu5.nxs`) : stick gauche et retour changent 47 à 63 % des pixels de l'image, alors que l'image reste stable quand rien n'est pressé. Planches : `analysis/captures/planche_jeu3.png` et `planche_jeu5_mouvements.png`. Non vérifié à l'œil.
- **Clavier et souris** :
  - nouveau `sshd-recomp/src/sshd_controls.cpp` : touches par défaut d'après la disposition officielle « manette seule » (ZQSD/WASD selon le clavier, flèches = stick droit, E/Entrée = A, Espace = B, X = harpe, C = Y, Q/clic molette = ZL, F/clic gauche = ZR, R = bourse, Échap = +, M/Tab = −, 1 à 4 = croix). Écrites dans `run\controls.ini` (ancien fichier conservé en `.bak`) ;
  - point d'accroche par image : `entryhook 7100ed5708` (mise à jour des manettes du jeu), dans `recomp/games/sshd/sites_main.txt`, passé à `lift_one.cmd` pour main ;
  - `play_frame.cpp` : quand cette accroche tourne sur un autre thread que la fenêtre, le thread de la fenêtre pompe les événements SDL pendant ses attentes (`patch_pump.py`).
  - **État : les événements clavier arrivent au moteur de touches** (`play: status ... events` augmente au moment des appuis), mais **le jeu ne réagit pas encore** (Échap = + ne passe pas le film). Il reste à comprendre si le moteur produit bien les boutons (`Engine::output`, `play_engine.cpp`) et si le jeu lit le Npad n°1 « FullKey » que le clavier alimente.

## Clavier : diagnostic (24/12, soir)
- **Prouvé dans le journal** : une touche devient bien le bouton Switch attendu dans la manette virtuelle n° 1 lue par le service hid. Échap donne `0x400` (= `+`) et Entrée donne `0x1` (= `A`), pendant toute la durée de l'appui (journaux `vt_clavier9..13.log`, lignes `sshd diag kb`). La vraie manette PS4 est au repos (aucun bouton, sticks centrés : `sshd diag pad`).
- **Pas encore prouvé à l'écran** : on ne sait pas encore si le jeu en tient compte. Passer le film avec `+` est un mauvais test : même `+` envoyé par le scénario échoue selon le moment (`vt_ref.log`). Dans le test « fichiers puis clavier seul » (`clavier4.nxs`), l'image change de 10,5 % après S/W, mais la fenêtre de nom ne s'ouvre pas après Entrée. Le résultat n'est pas concluant (le fond est animé).
- **Piège des scénarios** : un scénario sans étape `press` **remplace** la manette réelle et donc le clavier (`tt_hid.cpp`, mode override). Pour tester le clavier, il faut au moins un `press` dans le scénario (mode fusion).
- Journaux de diagnostic temporaires ajoutés dans `play_input_source.h` (`diag_kb.py`, `diag_pad.py`) et `play_events.cpp` : à retirer une fois le clavier validé.
- Prochain test conseillé : à la main, avec la vraie fenêtre et le vrai clavier, ou par un scénario qui compare deux captures avec et sans appui au même moment.

## Clavier : validé (24/12, soir)
- **Preuve à l'écran par test A/B** (même scénario, même moment, sur l'écran des fichiers après avoir placé le curseur) :
  - témoin, `A` envoyé par le scénario : la fenêtre « Choix du nom » s'ouvre (`vt_temoin.log`) ;
  - **clavier seul**, touche Entrée : bouton `A` à 32,14 s, puis **fenêtre « Choix du nom » ouverte à 32,65 s** (`vt_clavier16.log`, scénario `run\clavier6.nxs`).
- Chaîne vérifiée : touche → moteur de touches → manette virtuelle n° 1 → service hid → jeu. Échap donne `+` (0x400), Entrée donne `A` (0x1).
- **Piège des scénarios** : un scénario remplace la manette réelle, donc aussi le clavier, **sauf s'il contient une étape clavier** (`key`, `keydown`, `keyup`). Une étape `press` ne suffit pas (`tt_internal.h`, `has_key_steps`). Pour tester le clavier, ajouter une ligne `keyup F12` (sans effet).
- Les échecs précédents (film qui ne se fermait pas avec Échap) venaient de ce piège et du moment choisi pour passer le film, pas du clavier.
- Diagnostics temporaires retirés (`undo_diag_kb.py`).
- Pas encore testé : la souris (clics = ZL/ZR ; la visée à la souris demande un point d'accroche propre au jeu, `process_input`, absent pour l'instant) et les touches de déplacement en jeu (ZQSD ou WASD → stick gauche).
- **Essai du déplacement au clavier (`jeu7.nxs`) : non concluant.** L'image ne bouge pas pendant W/D (0,2 % de pixels changés), mais la fenêtre a **perdu le focus à 32 s** (journal : `focused 0`, images « unfocused » ; la fenêtre a aussi été redimensionnée pendant l'essai). Sans focus, le mode play relâche toutes les touches (`play_events.cpp`, `release_all`), ce qui est voulu. La scène atteinte n'était pas non plus la même que dans l'essai à la manette. À refaire sans utiliser le PC pendant les 5 minutes, ou à la main.
- Les touches sont lues par **position physique** (codes de touche SDL) : « W » désigne la touche à gauche de E, donc Z sur un clavier AZERTY. ZQSD en AZERTY et WASD en QWERTY marchent donc sans réglage.
- Problème vu avec `[play] selftest` sur une longue session : à partir de 138 s, une capture d'écran n'a jamais été prise et elle a bloqué toutes les suivantes, puis la fin du test (le watchdog s'est déclenché dans `wait_screenshot_writes`). Contournement : les étapes `key` du scénario remplacent le selftest.

## Manettes PS4 / Xbox (24/12, soir)
- `sshd_controls.cpp`, révision 2 des réglages d'usine :
  - `[pad] label_abxy = 1` : les boutons suivent **leur étiquette**. Xbox : A = A, B = B, X = X (harpe), Y = Y (recentrer). PS4 : **Croix = A, Rond = B, Carré = X, Triangle = Y**. Avant, ils suivaient la position Switch (le bouton du bas donnait B).
  - Le reste est inchangé (valeurs du runtime) : L1/LB = L, R1/RB = R, L2/LT = ZL, R2/RT = ZR (seuil 0,35), Options/Menu = +, Share/Vue = −, L3/R3 = clic des sticks, croix = croix.
  - `[padmap] touchpad = MINUS` : le pavé tactile PS4 ouvre la carte.
- **Migration vérifiée** : au démarrage suivant, le runtime a mis `label_abxy = 1` dans le `controls.ini` existant et gardé l'ancien en `controls.ini.bak` (`vt_padmap.log`). Le pavé tactile, que les migrations du runtime ne couvrent pas, a été réglé directement dans `run\controls.ini`.
- Lecture des étiquettes : SDL donne `labels=0123` pour la manette PS4 (journal), ce qui veut dire Croix → A, Rond → B, Carré → X, Triangle → Y avec `label_abxy = 1` (`pad_map.cpp`).
- Essai en jeu avec une manette Xbox **virtuelle** (`manette1.nxs`, `keydown vpad attach xbox`) : la manette se branche (joueur 2) et reçoit les vibrations du jeu. En revanche, l'essai du bouton du bas n'est **pas concluant** : la fenêtre du nom s'est ouverte plus tôt, à cause des `A` du scénario (sauvegarde neuve, curseur déjà sur un emplacement libre).
- **Vérifié en jeu par test A/B** (`manette2.nxs`, écran titre, manette Xbox virtuelle seule après le `+` du scénario) :

  | Réglage | Après le bouton de droite (east) | Après le bouton du bas (south) |
  |---|---|---|
  | `label_abxy = 1` (nouveau) | toujours l'écran titre (RVB 68,53,40, en fondu) : **B** | écran suivant (191,230,238) : **A** |
  | `label_abxy = 0` (témoin, ancien) | écran suivant (191,230,239) : **A** | (déjà passé) |

  Journaux : `vt_manette2.log`, `vt_manette2_temoin.log`. Le réglage a été remis à 1 après le témoin.
- Pour revenir à la disposition Switch (par position) : `label_abxy = 0` dans `run\controls.ini`, ou depuis l'overlay (F1 → Controller).

## Points ouverts
1. **Vérifier à l'œil** les captures et la vidéo (couleurs, ordre des scènes, son). Seules des statistiques d'image ont été mesurées.
2. Aller plus loin que les cinématiques : prise en main de Link, contrôles sans détection de mouvement, puis clavier et souris.
3. Les modules sdk/subsdk n'ont pas été retraduits avec le correctif `jumptables` (même risque possible sur des tables longues).
4. L'ancienne sauvegarde reste aussi dans `%APPDATA%\SSHDRecomp\save` (copiée, pas supprimée).
5. `nvnTextureGetNvRmSurfaceNVX` non implémenté (vu seulement avec `[media] movie = off`).
6. Distribution : seuls la configuration et le lanceur sont publiables (GPL-3.0). L'exécutable contient du code Nintendo traduit : usage personnel uniquement.

## Outils d'analyse (`analysis/tools`)
`where.py`, `callers.py`, `lift_one.cmd`, `run_sshd.cmd`, `shotstat.py` (statistiques + aperçu ASCII des captures), `shotascii.py` (aperçu détaillé), `planche.py` (planche de captures), `fix_jt_bound.py` (correctif jumptables), scripts `patch_*.py`. Scénarios : `analysis/scenarios/*.nxs`.

## Vitesse du jeu : intervalle de présentation (corrigé)
- Symptôme : même plafonné à 60 FPS, le jeu allait trop vite.
- Mesure (`run/vitesse1.log`, compteurs `speed-diag`) : 60 images par seconde affichées, mais le jeu demandait presque toujours `nvnWindowSetPresentInterval(2)` (30 FPS, deux pas de 1/60 par image). Le runtime enregistrait l'intervalle sans jamais cadencer avec : vitesse doublée.
- Les 4 appels de l'accroche par image (`0x7100ed5708`) sont la lecture des 4 manettes, pas de la logique en plus.
- Correction : `runtime/src/gfx/nvn/api_device.cpp`, `nvnQueuePresentTexture` (`patch_present_pacing.py`). La présentation suivante n'arrive pas avant intervalle × 16,667 ms, sur une grille absolue relancée si une image a plus d'une période de retard. Option `[gfx] present_interval_pacing = 1` (par défaut) ou `0`.
- Résultat (`run/vitesse2.log`) : le jeu reste à l'intervalle 1 (60 FPS, un pas par image). Sans aucune entrée, la vidéo d'intro démarre à 39 s au lieu de 22 s. Un `fps_limit` supérieur à 60 ne peut plus accélérer le jeu.
- Diagnostics conservés (`patch_speeddiag.py`) : une ligne `speed-diag` toutes les 10 s (accroches, présentations, vsync par seconde) et un journal des changements d'intervalle.

## Vitesse reglable : [sshd] game_speed
- Fonction de cadence du jeu (main 0x710104a3xx) : cout 1 ou 2 par image, moyenne sur 10 images ; >= 1,5 : intervalle 2 et pas 1,0, sinon intervalle 1 et pas 0,5 (0x710181bd38).
- Site inline 710104a4fc (sites_main.txt) + sshd_controls.cpp (patch_gamespeed.py) : s0 multiplie par game_speed avant le rangement du pas. 1 = vitesse Switch (defaut du code), 2 = pas 1,0 a 60 images/s.
- run/sshd.ini : game_speed = 2 a la demande de l utilisateur. Verifie (vitesse5.log) : pas moyen 1,000 a 60 images/s.

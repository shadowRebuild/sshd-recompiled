# SSHD Recomp

<a href="https://recomplauncher.com/game/sshd-recompiled"><picture><source media="(prefers-color-scheme: dark)" srcset="https://recomplauncher.com/assets/press/launcher/badge-light.svg"><img alt="Get it on RecompLauncher" src="https://recomplauncher.com/assets/press/launcher/badge-dark.svg" height="48"></picture></a>

Portage Windows x64 natif et non officiel de **The Legend of Zelda: Skyward Sword HD** (Switch, v1.0.1), construit sur votre PC à partir de **votre propre copie** du jeu, avec le runtime open source [Recompia](https://github.com/Dittobyte/Recompia) (nxrecomp + nxrt).

## Jouer
1. **Votre copie du jeu**, version 1.0.1, extraite de votre propre Switch : un fichier `.nup`, ou le dossier qui contient `exefs` et `romfs`. Les fichiers NSP et XCI ne sont pas lus directement.
2. **Un PC** sous Windows 10 ou 11 (64 bits), avec une carte graphique compatible Vulkan 1.3 et environ 8 Go libres (16 Go avec un `.nup`, qui est déballé).
3. Téléchargez `SSHDRecomp-<version>-windows-x64.zip`, décompressez-le, puis lancez `SSHDRecomp.exe`. Le programme demande votre copie, construit le jeu une fois (10 à 30 minutes selon le processeur), puis le lance.

Avec [RecompLauncher](https://recomplauncher.com), les mêmes étapes se font dans le lanceur (`recomplauncher.json`).

Si les outils C++ de Microsoft manquent, ils sont téléchargés chez Microsoft après votre accord sur leur licence. Rien n'est installé et aucun droit administrateur n'est demandé. Linux (Proton) n'a pas été testé.

Tout est écrit dans un seul dossier, `recompdata`, à côté du programme (ou celui donné par `--data` ou `RECOMPLAUNCHER_DATA`) : `saves` (sauvegardes), `game` (jeu construit et réglages `controls.ini`, `sshd.ini`), `logs` (journaux) et `cache`.

> **Ce dépôt ne contient aucun fichier du jeu** : ni code (traduit ou non), ni données, ni shaders, ni images. Il faut extraire le jeu de sa propre console et de sa propre cartouche ou copie achetée. N'utilisez aucune copie téléchargée. Le résultat de la recompilation contient du code de Nintendo : il est réservé à un usage personnel et ne doit pas être partagé.
>
> Projet non officiel, sans lien avec Nintendo. *The Legend of Zelda* et *Skyward Sword* sont des marques de Nintendo.

## Contenu
| Dossier | Contenu |
|---|---|
| `setup/` | `SSHDRecomp.exe` (programme du joueur), `prepare.py` (construction sans fenêtre) et `fetch_msvc.py` (outils Microsoft) |
| `packaging/package.ps1` | Fabrique le zip de version, avec `recomplauncher.json` à sa racine |
| `recomplauncher.json` | Profil [RecompLauncher](https://github.com/elripalda/RecompLauncher) : préparation, lancement, réglages, sauvegardes |
| `runtime-files/` | Listes d'empreintes de shaders et de réglages de rendu, sans code du jeu : premiers chargements plus fluides |
| `launcher/` | Lanceur `sshd.exe` : identité du jeu, touches clavier par défaut, manettes PS4/Xbox, plafond de 60 images/s, réglage `[sshd] game_speed` |
| `recomp-config/` | Configuration nxrecomp du jeu (`config.py`) et liste de sites (`sites_main.txt`) |
| `patches/recompia-sshd.diff` | Modifications du runtime Recompia : vidéos WebM VP9/Vorbis, filtre de mots `nn::ngc`, tables de saut, clavier, respect de l'intervalle de présentation (vitesse du jeu), diagnostics `speed-diag` |
| `tools/` | Scripts d'analyse et d'application des correctifs (Python, cmd). Les `.src` sont des sources dont `~` en début de ligne vaut 4 espaces (`build_tools.py`) |
| `scenarios/` | Scénarios de test automatiques (`.nxs`, outillage `[test]` de nxrt) |
| `docs/` | Rapports d'avancement (phases 1 à 3) |
| `sshd.ini.example` | Exemple de réglages à copier en `sshd.ini` |

## État
Le jeu démarre, passe l'introduction et l'écran titre, crée une partie, sauvegarde et lance les premières scènes. Le clavier et les manettes PS4/Xbox fonctionnent. **Le jeu n'est pas encore validé de bout en bout.**

Vitesse : le jeu choisit lui-même entre 60 images/s (pas de 0,5) et 30 images/s (pas de 1,0). Le runtime respecte désormais cet intervalle (`[gfx] present_interval_pacing = 1`), ce qui donne la vitesse de la Switch. Le réglage `[sshd] game_speed` (1 par défaut, de 0.25 à 4) permet d'accélérer le jeu si on le souhaite. Détails dans `docs/RAPPORT_PHASE3.md`.

## Chemins
Les scripts gardent des repères à remplacer par vos propres dossiers :

| Repère | Signification |
|---|---|
| `<DUMP>` | Dossier de votre extraction du jeu (contient `exefs/`, `romfs/`, `analysis/`) |
| `<RECOMPIA>` | Votre copie de Recompia |
| `<WORK>` | Dossier de travail (build, code traduit `gen/`, `run/`) |
| `<DEVTOOLS>` | Dossier des outils (CMake, LLVM, Ninja, vcpkg, Vulkan SDK) |

## Construire (résumé)
1. Récupérer Recompia et appliquer `patches/recompia-sshd.diff` (`git apply`).
2. Copier `recomp-config/` dans `recomp/games/sshd/`.
3. Traduire les modules depuis votre `exefs` (`tools/lift_one.cmd`, après avoir remplacé les repères de chemins).
4. Construire `launcher/` avec CMake et Ninja (clang-cl, Vulkan SDK, libvpx/libvorbis/libogg via vcpkg, triplet x64-windows-static).
5. Copier `sshd.ini.example` en `sshd.ini` et adapter les chemins.
6. Fabriquer le zip : `packaging/package.ps1` (les paramètres sont décrits en tête du script).

## Licence
GPL-3.0-or-later (voir `LICENSE`), comme Recompia. Bibliothèques tierces : libvpx, libvorbis, libogg (BSD-3-Clause), à citer si vous distribuez un binaire du runtime.

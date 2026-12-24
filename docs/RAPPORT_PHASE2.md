# Skyward Sword HD : rapport d'analyse, phase 2

> Outil : `analysis/tools/phase2.py` (lecture seule). Sorties dans `analysis/out/` (non versionnées) : `shaders.txt`, `imports_main.tsv`, `nvn_names.txt`.

## 1. Shaders : l'hypothèse de la phase 1 est INFIRMÉE

| Fichier | Constat |
|---|---|
| `Shaders.arc.gz` | gzip → archive U8 de 22,8 Mo, **4 192 fichiers** `cache/<hash base64>` |
| Contenu de `cache/*` | **100 % binaire, aucun GLSL texte**. Même en-tête pour tous (`91 68 86 19 …`), faible entropie |
| `custom/*` (30 fichiers : Blit, Bloom, DoF, GaussianBlur, Paint, TimeArea, Sobel…) | Même en-tête que `cache/*` → même format binaire |
| `Dummy.vert` / `Dummy.frag` | Entropie ≈ 7,99 bits/octet et début identique → données **compressées ou chiffrées**. Contenu inconnu |

Conclusion : les shaders sont **précompilés** (format de sortie de glslc / NVN, à confirmer). glslc reste importé par `main` (`glslcInitialize`, `glslcCompile`, `glslcSetAllocator`), peut-être pour un chemin de secours ou de débogage, à confirmer par analyse du code.

**Conséquence :** il faut un **traducteur de binaires shader Maxwell vers SPIR-V**, comme dans les émulateurs ou dans les recomps Switch existants. C'est le chantier le plus lourd après NVN. L'avantage : 4 222 shaders connus à l'avance, donc on peut tous les traduire hors ligne et les mettre en cache.

## 2. Imports de `main` (346)

| Fournisseur | Nombre | Contenu |
|---|---|---|
| `sdk` | 322 | nn::os, fs, hid, audio, oe, util, mem, crypto, prepo, ngc, swkbd, nfp, vi, diag… |
| `subsdk1` (movie) | 17 | `movie::Extractor`, `Decoder`, `Buffer`, `MediaData`, allocateur, threads |
| `subsdk0` (glslc) | 3 | `glslcInitialize`, `glslcCompile`, `glslcSetAllocator` |
| Marqueurs de l'éditeur de liens | 4 | `__rel_dyn_*`, `__rel_plt_*` (pas des fonctions) |

Types : 329 fonctions, 13 objets (variables globales du SDK, à fournir aussi).

Lots HLE identifiés (extrait) :
- **nn::fs (≈ 18)** : MountRom, MountSaveData, Open/Read/Write/Flush/CloseFile, Create/DeleteFile, répertoires, Commit, Unmount → système de fichiers Windows (romfs d'origine + `%APPDATA%`).
- **nn::os (≈ 47)** : threads, mutex, événements, ticks → Win32 / std::thread. Doit respecter priorités et affinités de cœur.
- **nn::oe (14)** : mode portable/dock, langue, notifications, boost CPU → constantes ou réglages PC.
- **nn::hid (≈ 21)** : `GetNpadState`… → SDL3 (manettes, gyroscope) + clavier/souris.
- **nn::audio (68)** : moteur de rendu audio avec splitters et mixes → à réimplémenter fidèlement (2e gros chantier).
- **nn::prepo (8)**, **nn::ngc (3)** : télémétrie et filtre d'insultes → bouchons sans effet.
- **nn::mem::StandardAllocator (7)**, **nn::util**, **nn::crypto**, **nn::diag** : purement logiciels, simples à réécrire.

La liste complète est dans `analysis/out/imports_main.tsv`. Le démanglage n'a pas été fait (`llvm-cxxfilt` absent, il sera fourni par LLVM en phase 3).

## 3. NVN : 524 fonctions utilisées

Principaux groupes : CommandBuffer (146), TextureBuilder (43), SamplerBuilder (25), MultisampleState (23), TextureGet (21), QueueBuilder (19), MemoryPool (18), BlendState (15), TextureView (14), DepthStencil (13), WindowBuilder (12)…

Liste complète : `analysis/out/nvn_names.txt`. Chaque nom correspond à une fonction de la table `nvnDeviceGetProcAddress` à fournir en Vulkan.

## 4. Outils existants (vérifiés en ligne le 23/12/2026)

| Outil | Ce que c'est | Statut annoncé | Utilité pour nous |
|---|---|---|---|
| **nxrecomp** (Dittobyte/Recompia, drakolordx7) | Lifter AArch64 → C++, Python, clang-cl, découverte via .eh_frame, tables de saut, sans interpréteur | Utilisé par plusieurs ports qui fonctionnent (SMO, Xenoblade NS2…) | **Meilleur candidat pour la partie CPU.** Ses points d'entrée correspondent à nos mesures |
| **smo-recomp** | Port complet de Super Mario Odyssey : runtime, NVN → Vulkan, shaders | Jouable selon son README | **Référence d'architecture**, et runtime NVN réutilisable si la licence le permet |
| **Kirikae** (Rust, Cranelift, MIT/Apache) | Recompilateur générique, charge ExeFS, runtime fourni | Distribué sous forme de versions | Alternative tout-en-un, à tester |
| **SwitchRecomp** (kaiyao7) | Cadre de recherche | « Squelette » qui ne fait tourner aucun jeu | Non utilisable pour l'instant |
| Ports xc2/xc3/xc1de-ns2-recomp | Ports GPL-3.0 basés sur nxrecomp | Démarrent et sont jouables à des degrés divers | Exemples de runtime Horizon + NVN |

Règles avant toute utilisation : lire le code et la licence de chaque dépôt, ne lancer aucun binaire précompilé d'origine inconnue, compiler soi-même.

## 5. Bilan de faisabilité (mis à jour)

| Chantier | Volume | Difficulté | Réutilisable ? |
|---|---|---|---|
| CPU : lifting de `main` | 45 957 fonctions | Automatique | nxrecomp / Kirikae |
| HLE SDK | 322 fonctions + 13 objets | Moyenne | En partie (runtimes des ports existants) |
| NVN → Vulkan | 524 fonctions | **Élevée** | En partie (smo-recomp et ports Xenoblade) |
| Shaders Maxwell → SPIR-V | 4 222 binaires | **Élevée** | Traducteurs existants à évaluer |
| Audio `nn::audio` | 68 fonctions | Élevée (exactitude du mixage) | En partie |
| Vidéo `movie::` | 17 fonctions | Faible | libwebm/libvpx/libopus |
| Entrées (gyroscope + mode boutons) | ≈ 21 fonctions | Moyenne | SDL3 |

## 6. Phase 3 proposée : premier binaire Windows

Prérequis à installer (action de ta part ou avec ton accord) :
1. Visual Studio 2022 Build Tools + composants « C++ » et « Clang »
2. CMake ≥ 3.28 et Ninja
3. Vulkan SDK (LunarG)
4. LLVM (pour `llvm-cxxfilt` et `clang-cl`)

Étapes :
1. Cloner nxrecomp **dans un dossier séparé**, puis relire le code et la licence.
2. Lifter `main` seul vers `generated/` et mesurer le taux de fonctions traduites sans erreur.
3. Créer le squelette `sshd-recomp/` (CMake) : runtime minimal + 346 bouchons qui **journalisent** chaque appel SDK (aucun faux comportement).
4. Objectif honnête de la phase 3 : un `.exe` qui charge `main`, exécute l'initialisation C++ et s'arrête proprement au premier appel non implémenté, avec la trace. **Pas encore de jeu jouable.**

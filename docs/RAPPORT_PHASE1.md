# Skyward Sword HD (01002DA013484000, v1.0.1) : rapport d'analyse, phase 1

> Généré à partir de `analysis/tools/analyze_exefs.py` (lecture seule) → `analysis/out/report.json`.
> Aucun fichier d'origine n'a été modifié. `analysis/out/` contient des données dérivées du jeu : **ne jamais publier**.

## 1. Intégrité

Les 5 NSO (rtld, main, subsdk0, subsdk1, sdk) ont été décompressés (LZ4). **Les SHA-256 des 15 segments sont valides.** Le dump est sain.

## 2. Modules

| Module | Rôle identifié | .text | Instructions | Fonctions (eh_frame / union) | Symboles |
|---|---|---|---|---|---|
| `main` | Code du jeu (moteur Wii d'origine porté) | 17,2 Mo | 4 289 108 | 45 631 / 45 957 | 16 nommés, **strippé** |
| `sdk` | nnSdk 11.4.0 (OS, services, NVN, libc++, zlib) | 5,8 Mo | 1 455 660 | 29 434 / 37 262 | 26 570 exportés |
| `subsdk0` | **glslc** : compilateur GLSL→NVN de NVIDIA | 6,3 Mo | 1 574 740 | 13 858 / 13 938 | 20 exportés |
| `subsdk1` | **NintendoSDK_movie 11.4.0** (lecteur vidéo dérivé d'Android NuPlayer/Stagefright, Opus) | 3,4 Mo | 861 276 | 9 844 / 13 341 | 10 895 exportés |
| `rtld` | Éditeur de liens dynamique | 6 Ko | ~1 560 | 26 | — |

Chaîne de compilation : NintendoSDK 11.4 « shoebill » (chemins `d:/nintendosdk/11_4_shoebill/...`), clang/LLVM (libunwind, compiler-rt, libc++abi présents dans `sdk`).

## 3. Points clés pour la recompilation

### 3.1 `main` ne fait AUCUN appel système direct
- 0 instruction `svc` dans `main`. Les 77 sites `svc` (≈ 60 appels système distincts) sont tous dans `sdk`.
- `main` importe **346 symboles** : 322 de `sdk`, 17 de `subsdk1` (vidéo), 3 de `subsdk0` (glslc). Tous sont résolus, aucun import fort manquant.
- Espaces de noms importés (les plus fréquents) : `nn::audio` (68), `nn::os` (47), `nn::nfp` (25, amiibo), `nn::hid` (21), `nn::util` (19), `nn::fs` (18), `nn::oe` (14), `nn::prepo` (11), `nn::swkbd` (9, clavier logiciel pour le nom du joueur), `nn::mem`, `nn::crypto`, `nn::vi`, `nn::ngc`…

**Conséquence majeure :** il est possible de recompiler **uniquement `main`** et de remplacer `sdk` par une réimplémentation PC de ces ~346 fonctions (HLE de haut niveau), sans émuler le noyau Horizon, l'IPC ni les services. C'est l'équivalent de ce que fait N64Recomp avec libultra.

### 3.2 Graphismes : NVN est chargé par nom
- 524 chaînes `nvn*` dans `main` : ce sont les noms passés à `nvnDeviceGetProcAddress`. Le jeu obtient sa table de fonctions NVN dynamiquement.
- **Conséquence :** on peut fournir notre propre table de fonctions NVN qui traduit vers Vulkan (option A). Pas besoin d'émuler le GPU Maxwell ni `nvdrv`.

### 3.3 Shaders : le jeu embarque glslc
- `subsdk0` est le compilateur GLSL de NVIDIA, et `main` l'importe (3 symboles). `romfs/Shaders/` contient `Shaders.arc.gz`, `Dummy.vert`, `Dummy.frag` et un dossier `custom`.
- **Hypothèse forte, à vérifier en phase 2 :** les shaders sont livrés en **GLSL source** et compilés au lancement. Si c'est confirmé, on peut les compiler en SPIR-V avec glslang au lieu de décompiler du code machine Maxwell. Ce serait un énorme gain.

### 3.4 Vidéo
- `romfs/THP/` contient 2 fichiers `.webm` (218 Mo), lus par `subsdk1` (NuPlayer, Opus).
- Remplacement : libwebm + libvpx + libopus (ou FFmpeg) derrière les 17 fonctions importées.

### 3.5 Profil du code `main`
| Mesure | Valeur | Implication |
|---|---|---|
| `blr` (appels indirects) | 85 092 | Énormément de C++ virtuel → table de répartition adresse → fonction |
| `br` (sauts indirects) | 10 498 | Tables de `switch` + appels terminaux, à résoudre statiquement |
| Instructions SIMD/FP | ≈ 11,5 % | Logique de jeu riche en flottants : modes FPCR/NaN à respecter |
| `ldxr/stxr` (atomiques) | 1 583 | Faible, facile à traduire en atomiques x64 |
| Relocations | 118 108 (dont 117 731 relatives) | À appliquer hors ligne (rtld statique) |
| BSS | ≈ 730 Mo | Grande zone statique, à réserver dans l'espace mémoire invité |
| `.eh_frame_hdr` | 45 631 débuts de fonctions | **Découverte des fonctions quasi complète dès le départ** |

### 3.6 Héritage Wii
- Chaînes `revolution/arc` et `core/src` dans `main`.
- Formats Wii dans `romfs` : `.brsar` (2,3 Go), `.arc`, `.lz`, `.brfnt`, `.tpl`, plus des marqueurs de build Wii 2011.
- Le code du jeu lit lui-même ces formats. Une fois recompilé, **aucune conversion des ressources n'est nécessaire** : le runtime n'a qu'à servir les fichiers du `romfs` d'origine.
- La décompilation communautaire Wii (zeldaret/ss) peut aider à nommer les fonctions de `main` par comparaison.

### 3.7 Services déclarés (`main.npdm`)
47 services. Répartition proposée pour un runtime HLE :
- **À implémenter :** fsp-srv (fichiers et sauvegardes), hid (manette, gyroscope), audren/audout, vi, set, time, acc, appletOE, apm, pl:u (polices système), hwopus, swkbd (via applet), nfp (amiibo, à émuler par fichier pour ne pas supprimer la fonction).
- **À remplacer par des bouchons qui répondent « hors ligne » :** bcat, friend, prepo, nifm, ssl, sfdnsres, bsd, ldn, ntc, nim, notif, pctl, caps, ectx, htc*, irs, mii, ngct, banana, mm, pcm.

### 3.8 RomFS
876 fichiers, **7,55 Go**. Sound 5,0 Go, Stage 2,1 Go, THP 0,2 Go, Layout 0,1 Go, textes localisés (EU/US/JP/KR/CN/TW/RU).

## 4. Faisabilité d'une recompilation statique type N64Recomp

| Couche | Automatisable | Commentaire |
|---|---|---|
| Traduction ARM64 → C de `main` | **≈ 99 %** | Code clang standard, pas de code auto-modifiant ni de JIT |
| Découverte des fonctions | **≈ 99 %** (mesuré : eh_frame couvre 45 631 / 45 957) | Les cas restants passent par un interpréteur de secours |
| Sauts indirects (`br`) | ≈ 90 % statiquement | Le reste via la table de répartition et le profilage |
| `sdk` | Non recompilé | Remplacé par HLE (346 points d'entrée) |
| NVN → Vulkan | 0 % | ~500 fonctions à écrire, **le gros du travail** |
| Audio (`nn::audio`, 68 fonctions) | 0 % | Moteur de rendu audio à réimplémenter |
| glslc → glslang | Probablement simple | Si l'hypothèse 3.3 se confirme |
| Vidéo | 0 % | 17 fonctions, bibliothèques libres existantes |

**Estimation : ~100 % du code de jeu est recompilable automatiquement. Le travail manuel est concentré sur ~900 points d'entrée HLE (346 SDK + ~500 NVN + vidéo/glslc).**

## 5. Architecture retenue (révisée après analyse)

```
ton dump (lecture seule)
  └─ exefs/main ──► loader NSO + rtld hors ligne ──► lifter ARM64→C ──► generated/*.c
   │
     runtime/ (C++20, clang-cl x64, CMake) ◄──────────── lié ─────┘
       cpu/      contexte, mémoire invitée (+BSS 730 Mo), FPCR, atomiques, dispatch blr/br, interpréteur de secours
       hle/      nn::os nn::fs nn::hid nn::audio nn::oe nn::nfp nn::swkbd nn::vi nn::util nn::mem nn::crypto …
       nvn/      table nvnDeviceGetProcAddress → Vulkan (SDL3 pour la fenêtre)
       shaders/  glslc → glslang → SPIR-V (cache disque)
       movie/    webm : libvpx + libopus
       audio/    rendu nn::audio → WASAPI/SDL3
input/    manette, clavier/souris, gyroscope (manette DualSense/Switch Pro) ; mode « boutons » du jeu
       fs/       romfs d'origine en lecture, sauvegardes dans %APPDATA%
  sdk, subsdk0, subsdk1 : non utilisés (remplacés par HLE)
```

## 6. Prochaines étapes (phase 2)

1. Vérifier l'hypothèse sur les shaders GLSL (lister le contenu de `Shaders.arc.gz` sans l'extraire dans le dossier du jeu).
2. Générer `imports_main.txt` : les 346 imports démanglés, avec une priorité par fonction.
3. Extraire la liste exacte des noms NVN utilisés (524 chaînes).
4. Évaluer Kirikae, SwitchRECOMP et nxrecomp sur ce `main` précis (dépôts relus avant toute exécution), ou écrire un lifter maison avec Capstone.
5. Outils Windows à installer : Visual Studio 2022 Build Tools (clang-cl), CMake, Vulkan SDK, Git (déjà présent), Ghidra + Java 21 (optionnel, pour la lecture humaine).

## 7. Limites de cette analyse
- Les comptes d'instructions viennent d'un décodage par masques de bits : ce sont des ordres de grandeur, pas un désassemblage exact.
- « Fonctions » = débuts listés dans `.eh_frame_hdr` + cibles `bl` + symboles. Quelques fonctions feuilles sans unwind info peuvent manquer.
- Aucune fonction n'est reconstruite à ce stade. Aucun code n'a été généré ni compilé.

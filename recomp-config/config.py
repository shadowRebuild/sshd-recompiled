# SPDX-License-Identifier: GPL-3.0-or-later
"""Configuration nxrecomp de The Legend of Zelda: Skyward Sword HD (Switch 1, 01002DA013484000, v1.0.1).

Build id de main : 5441af3c89f97e1d25a8ccf14c742bf8 (analysis/RAPPORT_PHASE1.md).
Modules : main à 0x7100000000 ; sdk, subsdk0 (glslc), subsdk1 (movie) et rtld aux bases du runtime.
Aucune donnée du jeu ici : seulement des adresses de chargement et des réglages.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from nxrecomp.config import GameConfig, ModuleSpec   # noqa: E402

BUILD_101 = '5441AF3C89F97E1D25A8CCF14C742BF8'


class Config(GameConfig):
    name = 'sshd'
    title_id = '01002DA013484000'
    version = '1.0.1'
    build_id = BUILD_101
    versions = ('1.0.1',)
    # ordre = NxModule.index ; unités de traduction d'environ 45 k instructions
    modules = [
        ModuleSpec('main', 0x7100000000, 'main', shards=96),
        ModuleSpec('sdk', 0x7500000000, 'sdk', shards=32),
        ModuleSpec('subsdk0', 0x7600000000, 'subsdk0', shards=36),
        ModuleSpec('subsdk1', 0x7680000000, 'subsdk1', shards=20),
        ModuleSpec('rtld', 0x7700000000, 'rtld', shards=1, entry=True),
    ]
    # 0x146c (adresse absolue 0x770000146c) : trampoline "mov x0, x30 ; bl 0x1478 ; .word off" atteint par pointeur.
    # 0x1478 écrit 1 dans le drapeau à (0x1474 + off) puis revient à l'appelant d'origine via x30 = x0 : un retour que le C
    # traduit ne peut pas reproduire. Remplacé par h_sshd_rtld_flag (sshd_main.cpp), même effet sur les registres et la mémoire.
    overrides = {0x770000146c: 'sshd_rtld_flag'}
    extra_entries = {'rtld': [0x0]}
    reg_locals = 'off'

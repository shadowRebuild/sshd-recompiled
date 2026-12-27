# SPDX-License-Identifier: GPL-3.0-or-later
"""SSHD Recomp: builds the game on the player's PC, from the player's own copy. No window, no question, no administrator rights.

python prepare.py [--game=<folder with exefs and romfs, or a .nup>] --data=<data folder> [--accept-vs-license]

Everything is written under --data:
    game/  the built sshd.exe, its settings (sshd.ini, controls.ini), and build.json: the versions the build was made with
    cache/        translated shaders, pipelines, textures, Microsoft's build tools when they had to be downloaded
    nup_dump/     the unpacked game, only for a .nup copy
    saves/ logs/  what their names say
    build/        work files, removed when the build is finished

SSHD_PORTABLE_TOOLS=1 downloads Microsoft's packages even when Visual Studio is installed (for tests).

Output: "progress <0-1> <text>" lines, and "wrong-input game <reason>" when the copy is not the right one. Exit code 0 = ready to play.
"""
import argparse
import csv
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHADERS = 1926        # every shader of version 1.0.1
ROMFS_MIN_FILES = 876
NO_WINDOW = 0x08000000

# name, base address, index, build id (version 1.0.1)
MODULES = [
    ('main', '0x7100000000', 0, '5441AF3C89F97E1D25A8CCF14C742BF82336D8A8'),
    ('sdk', '0x7500000000', 1, 'B39ADD63421BE525D352E576DAB438D3812EFDF0'),
    ('subsdk0', '0x7600000000', 2, '4DD097B435891C5E0E15A65DBE47124F4D7FD1C1'),
    ('subsdk1', '0x7680000000', 3, '535249A546887CAC875A099E9C8EF367077CF58B'),
    ('rtld', '0x7700000000', 4, '6F8B1226CC8CD958021D6BFD226EBF23F892AB9B'),
]
FLAGS = ('/nologo /DWIN32 /D_WINDOWS /EHsc /O2 /Ob2 /DNDEBUG -std:c++20 -MT /O1 /w /EHs-c- /GR- '
         '-fno-strict-aliasing -ffp-contract=off -mcx16')
LIBS = ['nxrt_gfx', 'nxrt', 'pokopia_coop', 'nxrt_modtopia', 'vpx', 'vorbis', 'ogg', 'nxrt_imgui', 'nxrt_volk', 'nxrt_tiling',
        'astc2bc7', 'bc7e_ispc', 'nxrt_zstd', 'SDL3-static']
SYSTEM_LIBS = ('psapi.lib ws2_32.lib iphlpapi.lib kernel32.lib user32.lib gdi32.lib winmm.lib imm32.lib ole32.lib oleaut32.lib '
               'version.lib uuid.lib advapi32.lib setupapi.lib shell32.lib dinput8.lib winspool.lib comdlg32.lib')

SETTINGS = r"""; SSHD Recomp settings. Paths start from this file's folder.
[nvn]
shader_cache = ..\cache\shader_cache\spirv
shader_order = ..\cache\shader_order.txt
pipeline_cache = ..\cache\pipeline_cache.bin
pipeline_keys = ..\cache\pipeline_keys.bin
bc7_cache = ..\cache\bc7

[fs]
save_dir = ..\saves

[sshd]
; game speed: 1 = the Switch's speed (0.25 to 4)
game_speed = 1
"""

_log = None


def say(text):
    print(text, flush=True)
    if _log:
        _log.write(text + '\n')
        _log.flush()


def progress(part, text):
    say('progress %.3f %s' % (part, text))


class Stop(Exception):
    """Ends the setup; the text is the last thing printed, in words the player can act on."""


class WrongCopy(Stop):
    pass


def read_text(path):
    try:
        with open(path, encoding='utf-8', newline='') as f:
            return f.read()
    except OSError:
        return ''


def write_text(path, text):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)


def remove(path):
    if os.path.isdir(path):
        shutil.rmtree(path, ignore_errors=True)
    elif os.path.exists(path):
        os.remove(path)


def run(args, cwd, env=None, on_line=None):
    """Runs a program without a window; every line it prints goes through say(), or on_line when it takes it."""
    p = subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         creationflags=NO_WINDOW, text=True, encoding='utf-8', errors='replace')
    for line in p.stdout:
        line = line.rstrip()
        if line and not (on_line and on_line(line)):
            say(line)
    return p.wait()


# ---- the player's copy ----------------------------------------------------------------------------------------------------------------
def unpack_nup(path, out):
    """ExeFS and RomFS of a .nup (github.com/a55uka/nup, SPEC.md format 1): the highest update of each, else the base game."""
    import hashlib
    done = os.path.join(out, '.done')
    size = os.path.getsize(path)
    with open(path, 'rb') as f:
        sb = f.read(0x80)
        if len(sb) < 0x80 or sb[:4] != b'NUP\x01':
            raise WrongCopy('This file is not a .nup package.')
        toc_off, toc_size = struct.unpack_from('<QQ', sb, 8)
        file_size, _, flags = struct.unpack_from('<QII', sb, 0x40)
        stamp = sb[0x50:0x60].hex() + sb[0x18:0x38].hex()
        if file_size != size or toc_off + toc_size > size or flags:
            raise WrongCopy('This .nup is incomplete or damaged. Make it again from your own dump.')
        if read_text(done) == stamp:
            return
        f.seek(toc_off)
        toc = f.read(toc_size)
        if hashlib.sha256(toc).digest() != sb[0x18:0x38]:
            raise WrongCopy('This .nup is damaged (its table of contents does not match). Make it again from your own dump.')
        packages, dirs, files, pool, _ = struct.unpack_from('<IQQQQ', toc, 4)
        dir_at = 0x30 + 0x40 * packages
        file_at = dir_at + 0x18 * dirs
        child_at = file_at + 0x50 * files

        def name(at):
            off, n = struct.unpack_from('<II', toc, at)
            s = toc[pool + off:pool + off + n].decode('utf-8')
            if not s or s in ('.', '..') or re.search(r'[/\\:\0]', s):
                raise WrongCopy('This .nup holds a file with an invalid name.')
            return s

        def walk(d, prefix, depth=0):
            if d >= dirs or depth > 64:
                raise WrongCopy('This .nup is damaged (its folder tree is invalid).')
            first, count = struct.unpack_from('<II', toc, dir_at + 0x18 * d + 8)
            for node in struct.unpack_from('<%dI' % count, toc, child_at + 4 * first):
                if node < dirs:
                    yield from walk(node, prefix + name(dir_at + 0x18 * node) + '/', depth + 1)
                else:
                    at = file_at + 0x50 * (node - dirs)
                    yield (prefix + name(at), toc[at + 0x40], toc[at + 0x20:at + 0x40]) + struct.unpack_from('<QQQ', toc, at + 8)

        best = {}
        for i in range(packages):
            at = 0x30 + 0x40 * i
            exefs, romfs, version = struct.unpack_from('<III', toc, at + 0x0C)
            kind = toc[at + 0x18]
            if kind in (0, 1):
                for what, d in (('exefs', exefs), ('romfs', romfs)):
                    if d != 0xFFFFFFFF:
                        best[what] = max(best.get(what, (-1, 0)), (version + 1 if kind else 0, d))
        if len(best) < 2:
            raise WrongCopy('This .nup does not hold the whole game (exefs and romfs).')
        entries = [e for what in ('exefs', 'romfs') for e in walk(best[what][1], what + '/')]
        total = sum(e[3] for e in entries)
        drive = os.path.dirname(out)
        remove(out)
        if shutil.disk_usage(drive).free < total + (2 << 30):
            raise Stop('Not enough free space to unpack the game: %.1f GB are needed on this drive.' % ((total + (2 << 30)) / 1e9))
        written, last = 0, 0
        for rel, codec, sha, length, off, stored in entries:
            if codec > 1 or off + stored > size:
                raise WrongCopy('This .nup is damaged, or uses a compression this program does not know.')
            target = os.path.join(out, *rel.split('/'))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            h = hashlib.sha256()
            f.seek(off)
            with open(target, 'wb') as o:
                for block in blocks(f, stored, codec):
                    o.write(block)
                    h.update(block)
                    written += len(block)
                    if time.time() - last > 1:
                        last = time.time()
                        progress(0.02 + 0.08 * written / max(1, total), 'Unpacking your game')
            if h.digest() != sha:
                raise WrongCopy('This .nup is damaged (%s). Make it again from your own dump.' % rel)
    write_text(done, stamp)


def blocks(f, stored, codec):
    def raw():
        left = stored
        while left:
            b = f.read(min(left, 1 << 20))
            if not b:
                return
            left -= len(b)
            yield b
    if codec == 0:
        yield from raw()
    else:
        import zstandard
        d = zstandard.ZstdDecompressor().decompressobj()
        for b in raw():
            yield d.decompress(b)


def check_copy(folder):
    if not os.path.isfile(os.path.join(folder, 'exefs', 'main')):
        raise WrongCopy('No exefs/main in there. Choose the folder that contains both "exefs" and "romfs".')
    for name, _, _, build in MODULES:
        try:
            with open(os.path.join(folder, 'exefs', name), 'rb') as f:
                head = f.read(0x60)
        except OSError:
            raise WrongCopy('exefs/%s is missing: the dump is incomplete.' % name)
        if head[:4] != b'NSO0':
            raise WrongCopy('exefs/%s is still encrypted or badly extracted.' % name)
        if head[0x40:0x54].hex().upper() != build:
            raise WrongCopy('This is another version of the game (or a modified one). Version 1.0.1 is needed.')
    romfs = os.path.join(folder, 'romfs')
    if sum(len(f) for _, _, f in os.walk(romfs)) < ROMFS_MIN_FILES:
        raise WrongCopy('The "romfs" folder is missing or incomplete, next to "exefs".')


def open_copy(game, data):
    """The folder with exefs and romfs to read the game from."""
    if os.path.isdir(game):
        check_copy(game)
        return game
    if not os.path.isfile(game):
        raise WrongCopy('It is not there any more. Choose your copy of the game again.')
    out = os.path.join(data, 'nup_dump')
    unpack_nup(game, out)
    check_copy(out)
    return out


# ---- the build ------------------------------------------------------------------------------------------------------------------------
def build_environment(data, versions, accepted, portable):
    """Environment with INCLUDE and LIB: the PC's own Visual Studio when it is recent enough, else Microsoft's packages in the cache."""
    import fetch_msvc
    env = None if portable else fetch_msvc.installed(versions['msvc'])
    if env is None:
        folder = os.path.join(data, 'cache', 'msvc')
        if not fetch_msvc.ready(folder) and not accepted:
            raise Stop("Microsoft's C++ libraries are needed to build the game, and their license was not accepted. "
                           'Tick "Microsoft C++ build tools", then set the game up again.')
        env = fetch_msvc.fetch(folder, lambda p, t: progress(0.10 + 0.06 * p, t), say)
    full = dict(os.environ)
    full.update(env)
    return full


def lift(copy, build):
    python = sys.executable
    jobs = str(os.cpu_count() or 4)
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    for i, (name, base, index, _) in enumerate(MODULES):
        out = os.path.join(build, 'gen', name)
        ok = os.path.join(build, name + '.ok')
        progress(0.16 + 0.03 * i, 'Translating the game code (%d of %d)' % (i + 1, len(MODULES)))
        if os.path.exists(ok):
            continue
        remove(out)
        args = [python, '-u', '-m', 'nxrecomp', 'lift', os.path.join(copy, 'exefs', name), out, '--game', 'sshd', '--name', name,
                '--base', base, '--index', str(index), '--jobs', jobs]
        if name == 'main':
            args += ['--sites', os.path.join(ROOT, 'recomp', 'games', 'sshd', 'sites_main.txt')]
        if run(args, os.path.join(ROOT, 'recomp'), env):
            raise Stop('Translating the game code failed (%s).' % name)
        write_text(ok, 'ok')


def compile_game(build, env):
    def q(path):
        return path.replace('$', '$$').replace(' ', '$ ').replace(':', '$:')

    def root(*p):
        return os.path.join(ROOT, *p)
    lines = ['rule cc',
             '  command = "%s" %s "-I%s" -I$inc -c $in /Fo$out' % (root('llvm', 'bin', 'clang-cl.exe'), FLAGS, root('recomp', 'include')),
             '  description = CC $in',
             'rule link',
             '  command = "%s" /nologo /out:$out @$out.rsp' % root('llvm', 'bin', 'lld-link.exe'),
             '  rspfile = $out.rsp',
             '  rspfile_content = $in $extra',
             '  description = LINK $out']
    objs = []
    for name, *_ in MODULES:
        for f in sorted(os.listdir(os.path.join(build, 'gen', name))):
            if f.endswith('.cpp'):
                obj = 'obj\\%s\\%s.obj' % (name, f[:-4])
                lines += ['build %s: cc gen\\%s\\%s' % (obj, name, f), '  inc = gen\\%s' % name]
                objs.append(obj)
    extra = ['"%s"' % root('sdk', 'obj', o) for o in ('sshd_main.cpp.obj', 'sshd_controls.cpp.obj', 'sshd.res')]
    extra += ['"%s"' % root('sdk', 'lib', lib + '.lib') for lib in LIBS]
    extra += [SYSTEM_LIBS, '/machine:x64 /INCREMENTAL:NO /subsystem:console /STACK:8388608',
              '"/LIBPATH:%s"' % root('llvm', 'lib', 'clang', '23', 'lib', 'windows')]
    lines += ['build sshd.exe: link ' + ' '.join(objs), '  extra = ' + ' '.join(extra).replace('$', '$$')]
    write_text(os.path.join(build, 'build.ninja'), '\n'.join(lines) + '\n')

    def on_line(line):
        m = re.match(r'\[(\d+)/(\d+)\]', line)
        if m:
            progress(0.32 + 0.50 * int(m[1]) / int(m[2]), 'Compiling the game')
        return bool(m)
    if run([root('ninja', 'ninja.exe'), '-j', str(os.cpu_count() or 4)], build, env, on_line):
        raise Stop('Compiling the game failed. If the PC ran out of memory, close other programs and set the game up again.')


# ---- the shaders ----------------------------------------------------------------------------------------------------------------------
def shaders_ok(folder):
    try:
        with open(os.path.join(folder, 'results.tsv'), encoding='utf-8', newline='') as f:
            return sum(1 for r in csv.DictReader(f, delimiter='\t') if r['status'].startswith('ok')) >= SHADERS
    except (OSError, KeyError, TypeError):
        return False


def run_game(copy, cwd, ini, log, seconds, stop):
    """The game without a window, until stop() or for so many seconds."""
    p = subprocess.Popen([os.path.join(cwd, 'sshd.exe'), '--exefs', os.path.join(copy, 'exefs'), '--romfs', os.path.join(copy, 'romfs'),
                           '--ini', ini, '--gfx', 'headless', '--max-seconds', str(seconds), '--log', log],
                          cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
    try:
        end = time.time() + seconds + 30
        while p.poll() is None and time.time() < end and not stop():
            time.sleep(1)
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()


def translate_shaders(copy, data, build):
    work = os.path.join(build, 'shaders')
    remove(work)
    raw, out = os.path.join(work, 'raw'), os.path.join(work, 'spirv')
    for d in (raw, out, os.path.join(work, 'saves')):
        os.makedirs(d)
    game = os.path.join(data, 'game')
    ini, log = os.path.join(work, 'export.ini'), os.path.join(data, 'logs', 'setup-shaders.log')
    write_text(ini, '[nvn]\ndump_missing = %s\nbc7_cache =\npipeline_cache = %s\npipeline_keys =\nshader_order = %s\n\n[audio]\nvolume = 0\n\n'
                '[fs]\nsave_dir = %s\n' % (raw, os.path.join(work, 'p.bin'), os.path.join(work, 'order.txt'), os.path.join(work, 'saves')))
    count = [0]

    def enough():
        count[0] = sum(1 for n in os.listdir(raw) if n.startswith('code_') and n.endswith('.bin'))
        progress(0.84 + 0.05 * min(1, count[0] / SHADERS), 'Reading the shaders of your copy')
        return count[0] >= SHADERS
    run_game(copy, game, ini, log, 600, enough)
    if not enough():
        raise Stop('Only %d of %d shaders were read. The game needs a graphics card with Vulkan 1.3 and an up-to-date driver.' % (count[0], SHADERS))
    time.sleep(1)
    progress(0.90, 'Translating the shaders')
    tool = os.path.join(ROOT, 'shadertool')
    jobs = str(max(2, (os.cpu_count() or 4) - 2))
    run([os.path.join(tool, 'spirv_harness.exe'), '--batch', raw, '--out', out, '--jobs', jobs, '--spirv-val', os.path.join(tool, 'spirv-val.exe')], work)
    if not shaders_ok(out):
        raise Stop('Some shaders could not be translated. Send logs/setup.log with your report.')
    cache = os.path.join(data, 'cache', 'shader_cache')
    remove(cache)
    os.makedirs(cache)
    shutil.move(out, os.path.join(cache, 'spirv'))


def warm_up(copy, data, build):
    """One short run that packs the shaders in one file for faster starts. A comfort only: a failure here does not matter."""
    cache = os.path.join(data, 'cache')
    saves = os.path.join(build, 'saves')
    os.makedirs(saves, exist_ok=True)
    ini = os.path.join(build, 'warm.ini')
    write_text(ini, SETTINGS.replace(r'..\saves', saves) + '\n[audio]\nvolume = 0\n')
    pack = os.path.join(cache, 'shader_cache', 'spirv.preload.pack')
    start, size = time.time(), [0]

    def packed():
        progress(min(0.99, 0.95 + 0.04 * (time.time() - start) / 60), 'Getting the first start ready')
        before = size[0]      # finished once its size stays the same
        size[0] = sum(os.path.getsize(pack + s) for s in ('', '.new') if os.path.exists(pack + s))
        return size[0] > 0 and size[0] == before
    try:
        run_game(copy, os.path.join(data, 'game'), ini, os.path.join(data, 'logs', 'setup-warm.log'), 90, packed)
    except OSError as e:
        say('warm-up skipped: %s' % e)


# ---- all of it ------------------------------------------------------------------------------------------------------------------------
def prepare(a):
    data = os.path.abspath(a.data)
    game, cache, build = (os.path.join(data, d) for d in ('game', 'cache', 'build'))
    versions_text = read_text(os.path.join(ROOT, 'setup', 'versions.json'))
    versions = json.loads(versions_text)
    marker = os.path.join(game, 'build.json')
    exe = os.path.join(game, 'sshd.exe')
    spirv = os.path.join(cache, 'shader_cache', 'spirv')
    try:
        old = json.loads(read_text(marker) or '{}')
    except ValueError:
        old = {}
    exe_ok = old.get('game') == versions['game'] and os.path.isfile(exe)
    shaders_fine = old.get('shaders') == versions['shaders'] and shaders_ok(spirv)

    copy = None
    if a.game:
        progress(0.01, 'Checking your copy of the game')
        copy = open_copy(os.path.abspath(a.game), data)
    if exe_ok and shaders_fine:
        progress(1, 'Already built')
        return
    if copy is None:
        raise WrongCopy('Choose your copy of the game.')
    if shutil.disk_usage(data).free < 6 << 30:
        raise Stop('Not enough free space: the build needs 6 GB on the drive of the game.')

    remove(marker)
    for d in (game, cache, build):
        os.makedirs(d, exist_ok=True)
    if not exe_ok:
        stamp = os.path.join(build, 'version.txt')   # a build cut short is picked up where it stopped, one of another version is dropped
        if read_text(stamp) != versions['game']:
            remove(build)
            os.makedirs(build)
            write_text(stamp, versions['game'])
        env = build_environment(data, versions, a.accept_vs_license, os.environ.get('SSHD_PORTABLE_TOOLS') == '1')
        lift(copy, build)
        compile_game(build, env)
        progress(0.83, 'Installing the game')
        shutil.copyfile(os.path.join(build, 'sshd.exe'), exe)
    for n in os.listdir(os.path.join(ROOT, 'runtime')):
        src = os.path.join(ROOT, 'runtime', n)
        if n.endswith('.dll'):
            shutil.copyfile(src, os.path.join(game, n))
        elif not os.path.exists(os.path.join(cache, n)):
            shutil.copyfile(src, os.path.join(cache, n))
    ini = os.path.join(game, 'sshd.ini')
    if not os.path.exists(ini):
        write_text(ini, SETTINGS)
    if not shaders_fine:
        translate_shaders(copy, data, build)
    warm_up(copy, data, build)
    remove(build)
    write_text(marker, versions_text)
    progress(1, 'Ready to play')


def main():
    global _log
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    p = argparse.ArgumentParser()
    p.add_argument('--game', default='')
    p.add_argument('--data', required=True)
    p.add_argument('--accept-vs-license', action='store_true')
    a = p.parse_args()
    if sys.stdin and sys.stdin.isatty():       # a click in a console window must not pause the build
        import ctypes
        k = ctypes.windll.kernel32
        k.GetStdHandle.restype = ctypes.c_void_p
        h, mode = ctypes.c_void_p(k.GetStdHandle(-10)), ctypes.c_uint32()
        if k.GetConsoleMode(h, ctypes.byref(mode)):
            k.SetConsoleMode(h, (mode.value & ~0x40) | 0x80)
    os.makedirs(os.path.join(a.data, 'logs'), exist_ok=True)
    _log = open(os.path.join(a.data, 'logs', 'setup.log'), 'w', encoding='utf-8')
    try:
        prepare(a)
    except WrongCopy as e:
        say('wrong-input game %s' % e)
        return 1
    except Stop as e:
        say(str(e))
        return 1
    except OSError as e:
        say('The setup stopped on a file it could not use: %s' % e)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())

# SPDX-License-Identifier: GPL-3.0-or-later
"""Microsoft's C++ headers and libraries, and the Windows SDK's: from the PC's Visual Studio, else downloaded from Microsoft.

The download is a plain folder: no installer runs and no administrator rights are needed. The caller asks the player to accept
Microsoft's license first (https://visualstudio.microsoft.com/license-terms/). Every file is checked against the SHA-256 of Microsoft's list.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import urllib.request
import zipfile

CHANNEL = 'https://aka.ms/vs/17/release/channel'
NO_WINDOW = 0x08000000
SDK_FILES = [
    'Universal CRT Headers Libraries and Sources-x86_en-us.msi',
    'Windows SDK Desktop Headers x64-x86_en-us.msi',
    'Windows SDK Desktop Headers x86-x86_en-us.msi',
    'Windows SDK Desktop Libs x64-x86_en-us.msi',
    'Windows SDK for Windows Store Apps Headers-x86_en-us.msi',
    'Windows SDK for Windows Store Apps Headers OnecoreUap-x86_en-us.msi',
    'Windows SDK for Windows Store Apps Libs-x86_en-us.msi',
]


def number(text):
    return tuple(int(n) for n in re.findall(r'\d+', text))


def installed(at_least):
    """INCLUDE and LIB of a Visual Studio on this PC whose C++ tools are not older than at_least, or None. The release's libraries were
    compiled with that version: older tools could not link them."""
    base = os.environ.get('ProgramFiles(x86)', '')
    where = os.path.join(base, 'Microsoft Visual Studio', 'Installer', 'vswhere.exe')
    if not os.path.isfile(where):
        return None
    r = subprocess.run([where, '-products', '*', '-requires', 'Microsoft.VisualStudio.Component.VC.Tools.x86.x64', '-latest', '-utf8',
                         '-property', 'installationPath'], capture_output=True, creationflags=NO_WINDOW)
    vs = r.stdout.decode('utf-8', 'replace').strip().splitlines()
    if not vs:
        return None
    aux = os.path.join(vs[0], 'VC', 'Auxiliary', 'Build')
    try:
        with open(os.path.join(aux, 'Microsoft.VCToolsVersion.default.txt')) as f:
            version = f.read().strip()
    except OSError:
        return None
    if number(version) < number(at_least):
        return None
    r = subprocess.run('"%s" >nul 2>&1 && set' % os.path.join(aux, 'vcvars64.bat'), shell=True, capture_output=True, creationflags=NO_WINDOW)
    env = {}
    for line in r.stdout.decode('oem', 'replace').splitlines():
        k, _, v = line.partition('=')
        if k.upper() in ('INCLUDE', 'LIB', 'VCTOOLSINSTALLDIR'):
            env[k.upper()] = v
    has = lambda name, key: any(os.path.isfile(os.path.join(d, name)) for d in env.get(key, '').split(';') if d)
    if not (has('windows.h', 'INCLUDE') and has('stdio.h', 'INCLUDE') and has('kernel32.lib', 'LIB') and has('libcmt.lib', 'LIB')):
        return None      # the C++ tools without a Windows SDK
    return env


def ready(folder):
    return os.path.isfile(os.path.join(folder, 'env.json'))


def environment(folder):
    with open(os.path.join(folder, 'env.json'), encoding='utf-8') as f:
        rel = json.load(f)
    env = {k: ';'.join(os.path.join(folder, *p.split('/')) for p in v) for k, v in rel.items()}
    env['VCTOOLSINSTALLDIR'] += os.sep
    return env


def download(item, target, say):
    url, sha = item['url'], item['sha256'].lower()
    if not re.match(r'https://([a-z0-9-]+\.)*(microsoft\.com|visualstudio\.com|aka\.ms|azureedge\.net|msecnd\.net)/', url, re.I):
        raise OSError('unexpected download address: ' + url)
    for attempt in range(3):
        h = hashlib.sha256()
        try:
            with urllib.request.urlopen(url, timeout=60) as r, open(target, 'wb') as o:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    o.write(b)
                    h.update(b)
            if h.hexdigest() == sha:
                return
            say('checksum mismatch, trying again: %s' % os.path.basename(target))
        except OSError as e:
            say('download failed (%s), trying again: %s' % (e, os.path.basename(target)))
    raise OSError("a file of Microsoft's build tools could not be downloaded. Check the Internet connection and set the game up again.")


def get_json(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.loads(r.read().decode('utf-8-sig'))


def fetch(folder, progress, say):
    """Downloads and unpacks what the build needs (once), and returns INCLUDE and LIB."""
    if ready(folder):
        return environment(folder)
    shutil.rmtree(folder, ignore_errors=True)
    tmp = os.path.join(folder, 'tmp')
    os.makedirs(tmp)
    progress(0, "Downloading Microsoft's C++ libraries")
    channel = get_json(CHANNEL)
    manifest = next(i for i in channel['channelItems'] if i['id'] == 'Microsoft.VisualStudio.Manifests.VisualStudio')
    packages = {}
    for p in get_json(manifest['payloads'][0]['url'])['packages']:
        packages.setdefault(p['id'].lower(), []).append(p)

    crt = max((m[1] for m in (re.fullmatch(r'microsoft\.vc\.([\d.]+)\.crt\.headers\.base', i) for i in packages) if m), key=number)
    sdk = max((i for i in packages if re.fullmatch(r'win1[01]sdk_10\.0\.\d+', i)), key=lambda i: number(i)[-1])
    say('C++ tools %s, %s' % (crt, sdk))
    jobs = []
    for part in ('crt.headers.base', 'crt.x64.desktop.base', 'crt.x64.store.base'):
        found = packages['microsoft.vc.%s.%s' % (crt, part)]
        p = next((x for x in found if x.get('language') in (None, 'en-US', 'neutral')), found[0])
        jobs += [(x, 'vc') for x in p['payloads']]
    sdk_payloads = {os.path.basename(x['fileName'].replace('\\', '/')): x for x in packages[sdk][0]['payloads']}
    msis = [n for n in SDK_FILES if n in sdk_payloads]

    done = 0
    total = len(jobs) + 2 * len(msis)
    for item, _ in jobs:
        target = os.path.join(tmp, 'package.vsix')
        download(item, target, say)
        with zipfile.ZipFile(target) as z:
            for n in z.namelist():
                if n.startswith('Contents/') and not n.endswith('/'):
                    out = os.path.join(folder, 'vc', *urllib.request.unquote(n[9:]).split('/'))
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    with z.open(n) as i, open(out, 'wb') as o:
                        shutil.copyfileobj(i, o)
        done += 1
        progress(done / total, "Downloading Microsoft's C++ libraries")
    for n in msis:
        msi = os.path.join(tmp, n)
        download(sdk_payloads[n], msi, say)
        with open(msi, 'rb') as f:
            cabs = set(re.findall(rb'[0-9a-f]{32}\.cab', f.read()))
        for c in sorted(cabs):
            c = c.decode()
            if c in sdk_payloads and not os.path.exists(os.path.join(tmp, c)):
                download(sdk_payloads[c], os.path.join(tmp, c), say)
        done += 1
        progress(done / total, 'Downloading the Windows SDK')
    for n in msis:      # an administrative image: files only, nothing is installed
        r = subprocess.run('msiexec.exe /a "%s" /qn TARGETDIR="%s"' % (os.path.join(tmp, n), os.path.join(folder, 'sdk')), creationflags=NO_WINDOW)
        if r.returncode:
            raise OSError('the Windows SDK could not be unpacked (%s, code %d)' % (n, r.returncode))
        done += 1
        progress(done / total, 'Unpacking the Windows SDK')

    tools = os.path.join(folder, 'vc', 'VC', 'Tools', 'MSVC')
    version = max(os.listdir(tools), key=number)
    kits = os.path.join(folder, 'sdk', 'Windows Kits', '10')
    kit = max(os.listdir(os.path.join(kits, 'Include')), key=number)
    vc, k = 'vc/VC/Tools/MSVC/' + version, 'sdk/Windows Kits/10/'
    env = {
        'VCTOOLSINSTALLDIR': [vc],
        'INCLUDE': [vc + '/include'] + [k + 'Include/%s/%s' % (kit, d) for d in ('ucrt', 'shared', 'um', 'winrt')],
        'LIB': [vc + '/lib/x64'] + [k + 'Lib/%s/%s/x64' % (kit, d) for d in ('ucrt', 'um')],
    }
    shutil.rmtree(tmp, ignore_errors=True)
    with open(os.path.join(folder, 'env.json'), 'w', encoding='utf-8') as f:
        json.dump(env, f, indent=1)
    return environment(folder)

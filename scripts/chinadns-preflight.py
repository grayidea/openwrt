#!/usr/bin/env python3
"""Build the pinned DNS component before spending time on the full toolchain."""
import hashlib
import json
import pathlib
import platform
import shutil
import subprocess
import tarfile
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOCK = json.loads((ROOT / 'sources.lock.json').read_text())
if platform.system() != 'Linux' or platform.machine() not in ('x86_64', 'amd64'):
    raise SystemExit('ChinaDNS preflight requires Linux x86_64 (Ubuntu 24.04 / Python 3.12).')
DOWNLOADS = ROOT / 'build/openwrt/dl'
WORK = ROOT / 'build/chinadns-preflight'
DOWNLOADS.mkdir(parents=True, exist_ok=True)
if WORK.exists():
    shutil.rmtree(WORK)
WORK.mkdir(parents=True)

def fetch(spec):
    target = DOWNLOADS / spec['archive_file']
    if not target.exists():
        urllib.request.urlretrieve(spec['archive_url'], target)
    actual = hashlib.sha256(target.read_bytes()).hexdigest()
    if actual != spec['sha256']:
        raise SystemExit('Archive digest mismatch: ' + target.name)
    print('SHA256 verified:', target.name, flush=True)
    return target

source_spec = LOCK['extra_sources']['chinadns-ng']
wolf_spec = LOCK['extra_sources']['wolfssl-chinadns']
zig_spec = LOCK['build_tools']['zig-chinadns']
source_archive = fetch(source_spec)
wolf_archive = fetch(wolf_spec)
zig_archive = fetch(zig_spec)
for archive in (source_archive, zig_archive):
    with tarfile.open(archive) as tar:
        tar.extractall(WORK, filter='data')
source = WORK / ('chinadns-ng-' + source_spec['commit'])
zig = WORK / ('zig-linux-x86_64-' + zig_spec['version']) / 'zig'
(source / 'dep').mkdir(exist_ok=True)
shutil.copy2(wolf_archive, source / 'dep' / ('wolfssl-' + wolf_spec['version'] + '.tar.gz'))
subprocess.run(['patch', '-p1', '-i', str(ROOT / 'packages/chinadns-ng/patches/001-lock-version-metadata.patch')], cwd=source, check=True)
subprocess.run([str(zig), 'version'], check=True)
subprocess.run([str(zig), 'build', '-Dtarget=x86_64-linux-musl', '-Dcpu=x86_64',
                '-Dwolfssl', '-Dwolfssl-noasm', '-Dname=chinadns-ng'], cwd=source, check=True)
binary = source / 'zig-out/bin/chinadns-ng'
version = subprocess.check_output([str(binary), '--version'], stderr=subprocess.STDOUT, text=True)
if source_spec['version'] not in version or source_spec['commit'][:7] not in version:
    raise SystemExit('Built DNS binary has unexpected version metadata: ' + version)
print(version, flush=True)
subprocess.run(['file', str(binary)], check=True)
(ROOT / 'logs').mkdir(exist_ok=True)
(ROOT / 'logs/chinadns-version.txt').write_text(version)
# Keep only verified downloads and evidence; OpenWrt builds its own package below.
shutil.rmtree(WORK)
print('ChinaDNS-NG source-build preflight passed.', flush=True)

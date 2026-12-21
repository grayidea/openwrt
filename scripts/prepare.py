#!/usr/bin/env python3
"""Materialize only locked Git revisions, retaining verified commit provenance."""
import json
import pathlib
import re
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
BUILD = ROOT / 'build/openwrt'
LOCK = json.loads((ROOT / 'sources.lock.json').read_text())

def run(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True)

def checkout(spec, dest):
    if not re.fullmatch(r'[0-9a-f]{40}', spec['commit']):
        raise SystemExit('Unpinned source: ' + str(spec))
    dest.mkdir(parents=True, exist_ok=True)
    if not (dest / '.git').exists():
        run('git', 'init', str(dest))
        run('git', 'remote', 'add', 'origin', spec['url'], cwd=dest)
    url = subprocess.check_output(['git', 'remote', 'get-url', 'origin'], cwd=dest, text=True).strip()
    if url != spec['url']:
        raise SystemExit('Source URL mismatch: ' + str(dest))
    run('git', 'fetch', '--depth=1', 'origin', spec['commit'], cwd=dest)
    run('git', 'checkout', '--detach', spec['commit'], cwd=dest)
    actual = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=dest, text=True).strip()
    assert actual == spec['commit']

checkout(LOCK['openwrt'], BUILD)
# Official release feeds are already pinned. Install ordinary feeds before explicit overrides.
feeds = LOCK['feeds']
(BUILD / 'feeds.conf').write_text(''.join(
    f"src-git {name} {spec['url']}^{spec['commit']}\n" for name, spec in feeds.items()))
for name, spec in feeds.items():
    checkout(spec, BUILD / 'feeds' / name)
run('./scripts/feeds', 'update', '-i', cwd=BUILD)
run('./scripts/feeds', 'install', '-a', '-p', 'packages', cwd=BUILD)
run('./scripts/feeds', 'install', '-a', '-p', 'luci', cwd=BUILD)
run('./scripts/feeds', 'install', '-a', '-p', 'routing', cwd=BUILD)
# Never globally install passwall-packages: deliberately replace just required shared cores.
for name, packages in {
    'passwall_packages': ['sing-box', 'xray-core', 'chinadns-ng', 'geoview', 'tcping', 'v2ray-geodata'],
    'nikki': ['mihomo-meta', 'nikki', 'luci-app-nikki'],
    'openclash': ['luci-app-openclash'],
    'homeproxy': ['luci-app-homeproxy'],
    'passwall2': ['luci-app-passwall2'],
}.items():
    run('./scripts/feeds', 'install', '-f', '-p', name, *packages, cwd=BUILD)
shutil.copy2(ROOT / 'config/x86_64.config', BUILD / '.config')
shutil.copytree(ROOT / 'files', BUILD / 'files', dirs_exist_ok=True)
run('make', 'defconfig', cwd=BUILD)
run('python3', str(ROOT / 'scripts/check-config.py'), str(BUILD / '.config'))
# Include immutable provenance in the image, without credentials.
provenance = BUILD / 'files/etc/openwrt-custom/sources.lock.json'
shutil.copy2(ROOT / 'sources.lock.json', provenance)
run('./scripts/diffconfig.sh', cwd=BUILD)

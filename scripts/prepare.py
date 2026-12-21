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
feeds = {name: spec for name, spec in LOCK['feeds'].items() if name != 'homeproxy'}
(BUILD / 'feeds.conf').write_text(''.join(
    f"src-git {name} {spec['url']}^{spec['commit']}\n" for name, spec in feeds.items()))
for name, spec in feeds.items():
    checkout(spec, BUILD / 'feeds' / name)
# HomeProxy is a standalone package, not a multi-package feed. The feed scanner
# cannot index its root Makefile; place the locked checkout directly in package/.
old_homeproxy = BUILD / 'feeds/homeproxy'
if old_homeproxy.exists():
    shutil.rmtree(old_homeproxy)
checkout(LOCK['feeds']['homeproxy'], BUILD / 'package/custom/luci-app-homeproxy')
shutil.copytree(ROOT / 'packages', BUILD / 'package/custom', dirs_exist_ok=True)
# PassWall2 still uses legacy PO directory names. Official LuCI enumerates only
# zh_Hans/zh_Hant, mapping them to the existing zh-cn/zh-tw package names.
# This is an explicit local compatibility patch on top of the locked revision.
for old, new in [('zh-cn', 'zh_Hans'), ('zh-tw', 'zh_Hant')]:
    po = BUILD / 'feeds/passwall2/luci-app-passwall2/po'
    if (po / old).is_dir() and not (po / new).exists():
        (po / old).rename(po / new)
# Xray 26.11.9 declares go 1.27. The feed defaults to 1.26.12 and
# GOTOOLCHAIN=local, so explicitly select the already pinned official 1.27 host.
xray_recipe = BUILD / 'feeds/passwall_packages/xray-core/Makefile'
xray_text = xray_recipe.read_text()
old_go = 'PKG_BUILD_DEPENDS:=golang/host'
new_go = 'PKG_BUILD_DEPENDS:=golang1.27/host'
if old_go in xray_text:
    xray_recipe.write_text(xray_text.replace(old_go, new_go))
elif new_go not in xray_text:
    raise SystemExit('Unexpected Xray build dependency; review compiler compatibility')
run('./scripts/feeds', 'update', '-i', cwd=BUILD)
run('./scripts/feeds', 'install', '-a', '-p', 'packages', cwd=BUILD)
run('./scripts/feeds', 'install', '-a', '-p', 'luci', cwd=BUILD)
run('./scripts/feeds', 'install', '-a', '-p', 'routing', cwd=BUILD)
# Never globally install passwall-packages: deliberately replace just required shared cores.
for name, packages in {
    'passwall_packages': ['sing-box', 'xray-core', 'geoview', 'tcping', 'v2ray-geodata'],
    'nikki': ['mihomo-meta', 'nikki', 'luci-app-nikki'],
    'openclash': ['luci-app-openclash'],
    'passwall2': ['luci-app-passwall2'],
}.items():
    # -f overrides core packages, but does NOT replace an already installed feed
    # source. Remove existing feed links first so the intended recipe wins.
    run('./scripts/feeds', 'uninstall', *packages, cwd=BUILD)
    run('./scripts/feeds', 'install', '-f', '-p', name, *packages, cwd=BUILD)
    for package in packages:
        link = BUILD / 'package/feeds' / name / package
        if not link.is_symlink():
            raise SystemExit(f'Required feed recipe not installed: {link}')
shutil.copy2(ROOT / 'config/x86_64.config', BUILD / '.config')
shutil.copytree(ROOT / 'files', BUILD / 'files', dirs_exist_ok=True)
run('make', 'defconfig', cwd=BUILD)
run('python3', str(ROOT / 'scripts/check-config.py'), str(BUILD / '.config'))
# Include immutable provenance in the image, without credentials.
provenance = BUILD / 'files/etc/openwrt-custom/sources.lock.json'
shutil.copy2(ROOT / 'sources.lock.json', provenance)
run('./scripts/diffconfig.sh', cwd=BUILD)

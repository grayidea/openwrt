#!/usr/bin/env python3
import hashlib
import json
import pathlib
import shutil
import subprocess

root = pathlib.Path(__file__).resolve().parents[1]
build = root / 'build/openwrt'
target = build / 'bin/targets/x86/64'
dist = root / 'dist'
if dist.exists():
    shutil.rmtree(dist)
dist.mkdir()
lock = json.loads((root / 'sources.lock.json').read_text())
version = lock['openwrt']['version']
prefix = f'openwrt-{version}-x86-64-generic-ext4-combined'
native_prefix = 'openwrt-x86-64-generic-ext4-combined'
image_names = []
for suffix in ('.img.gz', '-efi.img.gz'):
    candidates = [target / (p + suffix) for p in (prefix, native_prefix)]
    matches = [p for p in candidates if p.is_file()]
    if len(matches) != 1:
        available = sorted(p.name for p in target.glob('*.img.gz'))
        raise SystemExit(f'Expected exactly one image for {suffix}; '
                         f'found {[p.name for p in matches]}; available: {available}')
    image = matches[0]
    output_name = prefix + suffix
    shutil.copy2(image, dist / output_name)
    image_names.append((image.name, output_name))
    print(f'Collected {image.name} -> {output_name}')
# Verify the source checkout and, when available, OpenWrt's own image metadata.
source_revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=build, text=True).strip()
if source_revision != lock['openwrt']['commit']:
    raise SystemExit('OpenWrt checkout differs from sources.lock.json')
if (target / 'profiles.json').is_file():
    profiles = json.loads((target / 'profiles.json').read_text())
    if profiles.get('version_number') != version:
        raise SystemExit('Image profile version differs from sources.lock.json')
manifests = list(target.glob('*.manifest'))
if not manifests:
    raise SystemExit('Missing installed package manifest')
for p in manifests:
    shutil.copy2(p, dist / p.name)
manifest = '\n'.join(p.read_text() for p in manifests)
required = ['luci-app-nikki', 'luci-app-openclash', 'luci-app-homeproxy', 'luci-app-passwall2',
            'mihomo-meta', 'sing-box', 'xray-core', 'dnsmasq-full', 'firewall4',
            'acme-acmesh', 'acme-acmesh-dnsapi', 'luci-app-acme', 'chinadns-ng',
            'nikki', 'ruby', 'ruby-yaml', 'kmod-nft-tproxy', 'kmod-nft-socket', 'kmod-tun']
names = {line.split()[0] for line in manifest.splitlines() if line.strip()}
missing = set(required) - names
if missing:
    raise SystemExit('Packages absent from firmware: ' + str(sorted(missing)))
if {'dnsmasq', 'firewall', 'iptables-zz-legacy'} & names:
    raise SystemExit('Conflicting legacy packages in manifest')
shutil.copy2(root / 'sources.lock.json', dist / 'sources.lock.json')
shutil.copy2(build / '.config', dist / 'build.config')
for name in ('profiles.json', 'config.buildinfo', 'feeds.buildinfo', 'version.buildinfo'):
    if (target / name).is_file():
        shutil.copy2(target / name, dist / name)
revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
(dist / 'VERSION.md').write_text(
    f'# OpenWrt {version} custom PVE x86_64\n\n'
    f'Project commit: `{revision}`\n\n'
    f'OpenWrt commit: `{lock["openwrt"]["commit"]}`\n\n'
    'Native image names (file bytes are preserved):\n' +
    ''.join(f'- `{native}` -> `{output}`\n' for native, output in image_names) + '\n' +
    'ext4; root partition 2048 MiB; kernel/boot partition 64 MiB.\n\n'
    'Build: successful (images and package manifest checked).\n\n'
    'PVE boot: NOT VERIFIED. QEMU results, when present, are separate smoke tests.\n\n'
    'Default LAN: 192.168.1.2/24; gateway/DNS: 192.168.1.1.\n'
    'DHCP/RA servers and all proxy applications disabled. No preset password or credentials.\n')
(dist / 'SHA256SUMS').write_text(''.join(
    hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.name + '\n'
    for p in sorted(dist.iterdir()) if p.is_file() and p.name != 'SHA256SUMS'))
print('Verified images, manifests and checksums in', dist)

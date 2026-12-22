#!/usr/bin/env python3
"""Boot both images in isolated QEMU; no NIC is attached to the host LAN."""
import gzip
import json
import pathlib
import selectors
import shutil
import subprocess
import tempfile
import time
from serial_console import ConsoleHandshake, guest_command, guest_readiness

root = pathlib.Path(__file__).resolve().parents[1]
expected_version = json.loads((root / 'sources.lock.json').read_text())['openwrt']['version']
logs = root / 'logs'
logs.mkdir(exist_ok=True)
for mode in ('bios', 'uefi'):
    pattern = '*-ext4-combined.img.gz' if mode == 'bios' else '*-ext4-combined-efi.img.gz'
    images = list((root / 'dist').glob(pattern))
    assert len(images) == 1, images
    with tempfile.TemporaryDirectory() as work:
        work = pathlib.Path(work)
        disk = work / 'disk.img'
        with gzip.open(images[0], 'rb') as src, disk.open('wb') as dst:
            shutil.copyfileobj(src, dst)
        table = json.loads(subprocess.check_output(['sfdisk', '--json', str(disk)]))['partitiontable']
        sizes = [p['size'] * table.get('sectorsize', 512) for p in table['partitions']]
        assert 64 * 1024**2 in sizes, sizes
        assert 2048 * 1024**2 in sizes, sizes
        command = ['qemu-system-x86_64', '-machine', 'q35', '-accel', 'tcg', '-m', '1024',
                   '-display', 'none', '-serial', 'stdio', '-monitor', 'none', '-no-reboot',
                   '-drive', f'file={disk},format=raw,if=virtio',
                   '-netdev', 'user,id=n0', '-device', 'virtio-net-pci,netdev=n0']
        if mode == 'uefi':
            code = pathlib.Path('/usr/share/OVMF/OVMF_CODE_4M.fd')
            vars_src = pathlib.Path('/usr/share/OVMF/OVMF_VARS_4M.fd')
            assert code.exists() and vars_src.exists(), 'Install ovmf'
            variables = work / 'vars.fd'
            shutil.copy2(vars_src, variables)
            command += ['-drive', f'if=pflash,format=raw,readonly=on,file={code}',
                        '-drive', f'if=pflash,format=raw,file={variables}']
        ready = guest_readiness()
        check = (
            ready + ' && '
            f"test \"$(ubus call system board | jsonfilter -e '@.release.version')\" = '{expected_version}' && "
            "test \"$(uci -q get network.lan.ipaddr)\" = 192.168.1.2 && "
            "test \"$(uci -q get network.lan.gateway)\" = 192.168.1.1 && "
            "test \"$(uci -q get dhcp.lan.ignore)\" = 1 && "
            "test \"$(uci -q get nikki.config.enabled)\" = 0 && "
            "test \"$(uci -q get openclash.config.enable)\" = 0 && "
            "test \"$(uci -q get 'passwall2.@global[0].enabled')\" = 0 && "
            "test \"$(uci -q get homeproxy.config.main_node)\" = nil && "
            "test -x /etc/openclash/core/clash_meta && "
            "test -z \"$(awk -F: '$1==\"root\" {print $2}' /etc/shadow)\" && "
            "! pidof mihomo sing-box xray && "
            "ubus call system board && /usr/libexec/mihomo -v && "
            "/usr/bin/sing-box version && /usr/bin/xray version && fw4 check"
        )
        # Split the output marker to avoid matching the echoed command itself.
        script = '\nfor n in $(seq 1 180); do ' + ready + ' && break; sleep 1; done; ' + check + "; r=$?; printf '\\nSMOKE_%s=%s\\n' RESULT \"$r\"\n"
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ)
        output = bytearray()
        console = ConsoleHandshake(guest_command(script))
        deadline = time.monotonic() + 300
        try:
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    break
                for key, _ in selector.select(timeout=1):
                    block = key.fileobj.read1(65536)
                    if not block:
                        continue
                    output.extend(block)
                    for message in console.feed(block):
                        process.stdin.write(message)
                        process.stdin.flush()
                if console.result is not None:
                    break
            if console.result != 0:
                raise SystemExit(f'{mode} smoke failed: shell commands sent={console.command_sent}, '
                                 f'guest result={console.result}; inspect logs/qemu-{mode}.log')
        finally:
            (logs / f'qemu-{mode}.log').write_bytes(output)
            selector.close()
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        print(mode, 'partition sizes, boot, network defaults, cores and firewall verified')
# Evidence accompanies the release but does not imply PVE validation.
for mode in ('bios', 'uefi'):
    shutil.copy2(logs / f'qemu-{mode}.log', root / 'dist' / f'qemu-{mode}.log')
with (root / 'dist/VERSION.md').open('a') as f:
    f.write('\nQEMU BIOS + UEFI smoke tests: PASSED. PVE VM: NOT VERIFIED.\n')
import hashlib
(root / 'dist/SHA256SUMS').write_text(''.join(
    hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.name + '\n'
    for p in sorted((root / 'dist').iterdir()) if p.is_file() and p.name != 'SHA256SUMS'))

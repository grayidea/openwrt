"""Collection regression tests use synthetic bytes, never bootable firmware."""
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

PROJECT = pathlib.Path(__file__).resolve().parents[1]
VERSION = '25.12.7'
NATIVE = 'openwrt-x86-64-generic-ext4-combined'
OUTPUT = 'openwrt-25.12.7-x86-64-generic-ext4-combined'
# Required runtime capabilities for the requested firmware, not build success evidence.
PACKAGES = '''luci-app-nikki luci-app-openclash luci-app-homeproxy luci-app-passwall2
mihomo-meta sing-box xray-core dnsmasq-full firewall4 acme-acmesh
acme-acmesh-dnsapi luci-app-acme chinadns-ng nikki ruby ruby-yaml
kmod-nft-tproxy kmod-nft-socket kmod-tun'''.split()


def git_fixture(path):
    subprocess.run(['git', 'init', '-q', str(path)], check=True)
    (path / '.fixture').write_text('synthetic collection test\n')
    subprocess.run(['git', 'add', '.fixture'], cwd=path, check=True)
    subprocess.run(['git', '-c', 'user.name=Collection Test',
                    '-c', 'user.email=collection@example.invalid',
                    '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=/dev/null',
                    'commit', '-qm', 'Synthetic test fixture'], cwd=path, check=True)
    return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=path, text=True).strip()


class CollectTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='openwrt-collect-test-')
        self.addCleanup(temporary.cleanup)
        self.root = pathlib.Path(temporary.name)
        git_fixture(self.root)
        self.build = self.root / 'build/openwrt'
        self.build.mkdir(parents=True)
        self.source_commit = git_fixture(self.build)
        self.target = self.build / 'bin/targets/x86/64'
        self.target.mkdir(parents=True)
        (self.root / 'scripts').mkdir()
        shutil.copy2(PROJECT / 'scripts/collect.py', self.root / 'scripts/collect.py')
        self.lock = {'openwrt': {'version': VERSION, 'commit': self.source_commit}}
        self.write_lock()
        (self.build / '.config').write_text('# synthetic configuration fixture\n')
        self.manifest = self.target / 'openwrt-x86-64-generic.manifest'
        self.manifest.write_text(''.join(p + ' - fixture-version\n' for p in PACKAGES))
        (self.target / 'profiles.json').write_text(json.dumps({'version_number': VERSION}))

    def write_lock(self):
        (self.root / 'sources.lock.json').write_text(json.dumps(self.lock))

    def images(self, prefix=NATIVE):
        for suffix, payload in [('.img.gz', b'synthetic-bios-bytes'),
                                ('-efi.img.gz', b'synthetic-uefi-bytes')]:
            (self.target / (prefix + suffix)).write_bytes(payload)

    def collect(self):
        return subprocess.run([sys.executable, 'scripts/collect.py'], cwd=self.root,
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def assert_valid_delivery(self):
        result = self.collect()
        self.assertEqual(result.returncode, 0, result.stdout)
        sums = (self.root / 'dist/SHA256SUMS').read_text()
        for suffix, payload in [('.img.gz', b'synthetic-bios-bytes'),
                                ('-efi.img.gz', b'synthetic-uefi-bytes')]:
            image = self.root / 'dist' / (OUTPUT + suffix)
            self.assertEqual(image.read_bytes(), payload)
            self.assertIn(hashlib.sha256(payload).hexdigest() + '  ' + image.name, sums)
        self.assertIn('PVE boot: NOT VERIFIED', (self.root / 'dist/VERSION.md').read_text())

    def test_unversioned_source_build_names_are_normalized_without_byte_changes(self):
        self.images()
        self.assert_valid_delivery()
        self.assertIn(NATIVE, (self.root / 'dist/VERSION.md').read_text())

    def test_versioned_release_names_are_accepted(self):
        self.images(OUTPUT)
        self.assert_valid_delivery()

    def test_missing_required_core_blocks_success_but_keeps_diagnostic_images(self):
        self.images()
        self.manifest.write_text(''.join(p + ' - fixture-version\n' for p in PACKAGES if p != 'xray-core'))
        result = self.collect()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('xray-core', result.stdout)
        self.assertFalse((self.root / 'dist/VERSION.md').exists())
        self.assertTrue((self.root / 'dist' / (OUTPUT + '.img.gz')).exists())

    def test_ambiguous_native_and_versioned_images_are_rejected(self):
        self.images()
        self.images(OUTPUT)
        result = self.collect()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Expected exactly one image', result.stdout)

    def test_source_commit_mismatch_is_rejected(self):
        self.images()
        self.lock['openwrt']['commit'] = '0' * 40
        self.write_lock()
        result = self.collect()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('checkout differs', result.stdout)

    def test_profile_version_mismatch_is_rejected(self):
        self.images()
        (self.target / 'profiles.json').write_text(json.dumps({'version_number': '0.0.0'}))
        result = self.collect()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('profile version differs', result.stdout)


if __name__ == '__main__':
    unittest.main()

#!/usr/bin/env python3
"""Verify an existing successful build, without invoking any firmware compiler."""
import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
LOGS = ROOT / 'logs'


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def api(endpoint):
    return json.loads(subprocess.check_output(['gh', 'api', endpoint], text=True))


def verify_checksums(directory):
    entries = {}
    for line in (directory / 'SHA256SUMS').read_text().splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  (.+)', line)
        if not match:
            raise SystemExit('Malformed SHA256SUMS entry')
        expected, name = match.groups()
        if pathlib.Path(name).name != name or name in entries or name == 'SHA256SUMS':
            raise SystemExit('Unsafe or duplicate checksum filename')
        path = directory / name
        if path.is_symlink() or not path.is_file() or digest(path) != expected:
            raise SystemExit('Checksum verification failed: ' + name)
        entries[name] = expected
    actual = {p.name for p in directory.iterdir() if p.is_file() and p.name != 'SHA256SUMS'}
    if actual != set(entries):
        raise SystemExit('Artifact contains files not accounted for by SHA256SUMS')
    print(f'Verified {len(entries)} original artifact checksums.', flush=True)


def download(run_id, repository):
    if not re.fullmatch(r'[0-9]+', run_id):
        raise SystemExit('Build run ID must be numeric')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
        raise SystemExit('Invalid repository')
    base = f'repos/{repository}/actions/runs/{run_id}'
    run = api(base)
    if run['status'] != 'completed':
        raise SystemExit('Wait for the source build to complete')
    if run.get('head_repository', {}).get('full_name') != repository:
        raise SystemExit('Source run belongs to another repository')
    if run.get('path', '').split('@')[0] != '.github/workflows/build.yml':
        raise SystemExit('Source is not the firmware build workflow')
    jobs = api(base + '/jobs?per_page=100')['jobs']
    if not any(all(any(s['name'] == name and s['conclusion'] == 'success'
                       for s in job['steps'])
                   for name in ('Compile firmware', 'Validate images and package manifests'))
               for job in jobs):
        raise SystemExit('Source run did not successfully compile and validate its images')
    source_sha = run['head_sha']
    if not re.fullmatch(r'[0-9a-f]{40}', source_sha):
        raise SystemExit('Invalid source commit')
    if DIST.exists() and any(DIST.iterdir()):
        raise SystemExit('Use an empty dist directory to avoid mixing artifacts')
    DIST.mkdir(exist_ok=True)
    artifact = f'firmware-{run_id}-{run["run_attempt"]}'
    subprocess.run(['gh', 'run', 'download', run_id, '--repo', repository,
                    '--name', artifact, '--dir', str(DIST)], check=True)
    verify_checksums(DIST)
    if (DIST / 'sources.lock.json').read_bytes() != (ROOT / 'sources.lock.json').read_bytes():
        raise SystemExit('Artifact sources differ from the current source lock')
    recorded = re.search(r'^Project commit: `([0-9a-f]{40})`',
                         (DIST / 'VERSION.md').read_text(), re.MULTILINE)
    if not recorded or recorded.group(1) != source_sha:
        raise SystemExit('Artifact provenance does not match the source run commit')
    subprocess.run(['python3', str(ROOT / 'scripts/check-config.py'),
                    str(DIST / 'build.config')], check=True)
    images = list(DIST.glob('*.img.gz'))
    if len(images) != 2:
        raise SystemExit('Expected exactly two original firmware images')
    LOGS.mkdir(exist_ok=True)
    proof = {'run_id': run_id, 'url': run['html_url'], 'source_sha': source_sha,
             'artifact': artifact, 'images': {p.name: digest(p) for p in images}}
    (LOGS / 'source-build.json').write_text(json.dumps(proof, indent=2) + '\n')
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
            output.write('source_sha=' + source_sha + '\n')
    print('Downloaded verified original firmware from commit', source_sha, flush=True)


def finalize():
    proof = json.loads((LOGS / 'source-build.json').read_text())
    for name, expected in proof['images'].items():
        if digest(DIST / name) != expected:
            raise SystemExit('Original firmware image changed during testing: ' + name)
    for mode in ('bios', 'uefi'):
        if not re.search(rb'\r?\nSMOKE_RESULT=0\r?\n', (LOGS / f'qemu-{mode}.log').read_bytes()):
            raise SystemExit('Missing successful guest result for ' + mode)
    verification_sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    proof['verification_sha'] = verification_sha
    (DIST / 'source-build.json').write_text(json.dumps(proof, indent=2) + '\n')
    with (DIST / 'VERSION.md').open('a') as version:
        version.write(f'\nOriginal build: {proof["url"]}\n\n'
                      f'Verification workflow commit: `{verification_sha}`\n\n'
                      'Both firmware images were reused unchanged; no firmware recompilation.\n'
                      'QEMU BIOS/UEFI passed. Actual PVE VM boot remains NOT VERIFIED.\n')
    (DIST / 'SHA256SUMS').write_text(''.join(
        digest(p) + '  ' + p.name + '\n'
        for p in sorted(DIST.iterdir()) if p.is_file() and p.name != 'SHA256SUMS'))
    print('Both original image hashes are unchanged. Final delivery checksums updated.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['download', 'finalize'])
    parser.add_argument('--run-id')
    parser.add_argument('--repo', default=os.environ.get('GITHUB_REPOSITORY', ''))
    args = parser.parse_args()
    if args.action == 'download':
        download(args.run_id or '', args.repo)
    else:
        finalize()

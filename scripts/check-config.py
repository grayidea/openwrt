#!/usr/bin/env python3
"""Fail if Kconfig silently removes a requested package or changes a critical option."""
import pathlib
import sys
root = pathlib.Path(__file__).resolve().parents[1]
actual = pathlib.Path(sys.argv[1]).read_text().splitlines()
actual = set(actual)
errors = []
for line in (root / 'config/x86_64.config').read_text().splitlines():
    if not line or line.startswith('#') and not line.endswith(' is not set'):
        continue
    key = line.split('=')[0]
    if line.endswith('=n'):
        line = '# ' + key + ' is not set'
    if line not in actual:
        errors.append(line)
if errors:
    raise SystemExit('Unresolved or changed Kconfig requests:\n' + '\n'.join(errors))
print('All requested configuration options resolved.')

#!/usr/bin/env python3
"""Print the project's runtime dependencies as hash-pinned pip requirements.

Reads the names from the project's entry in ``uv.lock`` and prints each one with its
locked version and the hashes of its wheels, for
``pip install --require-hashes --only-binary :all: -r``. The lock file stays the only
place that carries versions, and uv keeps it consistent with ``pyproject.toml``.
Dependencies of dependencies are included.
"""

import pathlib
import sys
import tomllib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main() -> int:
    project = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))['project']['name']
    packages = {p['name']: p for p in tomllib.loads((ROOT / 'uv.lock').read_text(encoding='utf-8'))['package']}
    pending = [d['name'] for d in packages[project].get('dependencies', [])]
    seen: set[str] = set()
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        package = packages[name]
        hashes = [wheel['hash'] for wheel in package.get('wheels', [])]
        if not hashes:
            print(f'{name} has no wheel in uv.lock', file=sys.stderr)
            return 1
        print(' '.join([f'{name}=={package["version"]}', *(f'--hash={h}' for h in hashes)]))
        pending += [d['name'] for d in package.get('dependencies', [])]
    return 0


if __name__ == '__main__':
    sys.exit(main())

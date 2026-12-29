"""Verify and apply a podcast-only release patch before a Git commit."""

import json
from pathlib import Path
from stage_release import CONTENT_PATHS, allowed, digest


def apply(source, current, patch):
    source, current, patch = (Path(path).resolve() for path in (source, current, patch))
    if patch in (source, current) or source in patch.parents or current in patch.parents:
        raise ValueError('Patch must be separate')
    index = patch / 'manifest.json'
    if not index.is_file():
        return []
    manifest = json.loads(index.read_text(encoding='utf-8'))
    if manifest.get('changed') is not True or manifest.get('actual_deploy') is not False:
        raise ValueError('Bad manifest')
    if not manifest['content'] or not manifest['pages']:
        raise ValueError('Empty podcast patch')
    output = {}
    for root, rows, permits in (
        (current, manifest['pages'], allowed),
        (source, manifest['content'], CONTENT_PATHS.__contains__),
    ):
        for row in rows:
            path = row['path']
            if not permits(path):
                raise ValueError('Unexpected patch file: ' + path)
            target = root / path
            incoming = patch / path
            if root not in target.resolve().parents or patch not in incoming.resolve().parents:
                raise ValueError('Unsafe target')
            data = incoming.read_bytes()
            if digest(data) != row['after']:
                raise ValueError('Bad patch bytes')
            if digest(target.read_bytes() if target.is_file() else None) != row['before']:
                raise ValueError('Current file changed: ' + path)
            if 'records' in row and len(json.loads(data)) != row['records']:
                raise ValueError('Bad record count')
            if target in output:
                raise ValueError('Duplicate paths')
            output[target] = data
    # Perform all validation before writing to the checkout.
    for target, data in output.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return [str(path) for path in output]


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True)
    parser.add_argument('--current', required=True)
    parser.add_argument('--patch', required=True)
    args = parser.parse_args()
    print(json.dumps(apply(args.source, args.current, args.patch)))

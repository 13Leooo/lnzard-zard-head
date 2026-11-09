"""Read-only original integrity validation."""
import argparse
import hashlib
import json
from pathlib import Path
IDS = {'red-front', 'silver-side', 'structure-video'}
DEFAULT = Path(__file__).resolve().parents[2] / 'references/manifest.json'


def validate(manifest=DEFAULT, require_all=False):
    manifest = Path(manifest)
    seen = set()
    for entry in json.loads(manifest.read_text())['references']:
        identity = entry['id']
        if identity not in IDS or identity in seen:
            raise ValueError('Unknown or duplicate ID')
        seen.add(identity)
        relative = Path(entry['path'])
        target = (manifest.parent / relative).resolve()
        if relative.is_absolute() or not target.is_relative_to((manifest.parent / 'originals').resolve()):
            raise ValueError('Path outside originals')
        with target.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if digest != entry['sha256']:
            raise ValueError('Hash mismatch: ' + identity)
    missing = IDS - seen
    if require_all and missing:
        raise ValueError('Missing: ' + ', '.join(sorted(missing)))
    return sorted(missing)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--require-all', action='store_true')
    args = parser.parse_args()
    print('Pending references:', validate(require_all=args.require_all))

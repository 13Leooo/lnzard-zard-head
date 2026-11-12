"""Read-only original integrity validation."""
import argparse
import hashlib
import json
from pathlib import Path
REQUIRED_IDS = {'red-front', 'silver-side', 'structure-video'}
OPTIONAL_IDS = {'ai-red-7030', 'ai-red-7032', 'ai-red-7034'}
IDS = REQUIRED_IDS | OPTIONAL_IDS
ROOT_ORIGINALS = {'red-front': 'zard-front-red.jpg', 'silver-side': 'zard-side-silver.jpg', 'structure-video': 'zard-reference-motion.mp4'}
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
        legacy_original = (relative.parts[0:1] == ('originals',)
                           and target.is_relative_to((manifest.parent / 'originals').resolve()))
        registered_root = (entry['path'] == ROOT_ORIGINALS.get(identity)
                           and target.parent == manifest.parent.resolve()
                           and not (manifest.parent / relative).is_symlink())
        if relative.is_absolute() or not (legacy_original or registered_root):
            raise ValueError('Path outside permitted originals')
        with target.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if digest != entry['sha256']:
            raise ValueError('Hash mismatch: ' + identity)
    missing = REQUIRED_IDS - seen
    if require_all and missing:
        raise ValueError('Missing: ' + ', '.join(sorted(missing)))
    return sorted(missing)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--require-all', action='store_true')
    args = parser.parse_args()
    print('Pending references:', validate(require_all=args.require_all))

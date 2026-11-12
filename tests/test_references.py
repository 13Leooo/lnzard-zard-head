import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
spec = importlib.util.spec_from_file_location('refs', Path(__file__).resolve().parents[1] / 'scripts/blender/references.py')
refs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(refs)


class ReferencesTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / 'originals').mkdir()
        self.manifest = self.root / 'manifest.json'
        (self.root / 'originals/a').write_bytes(b'original')
        self.entry = dict(id='red-front', path='originals/a', sha256=hashlib.sha256(b'original').hexdigest())

    def write(self, entries):
        self.manifest.write_text(json.dumps({'references': entries}))

    def test_missing(self):
        self.write([])
        self.assertEqual(len(refs.validate(self.manifest)), 3)
        with self.assertRaisesRegex(ValueError, 'Missing'):
            refs.validate(self.manifest, True)

    def test_integrity(self):
        self.write([self.entry])
        self.assertNotIn('red-front', refs.validate(self.manifest))
        (self.root / 'originals/a').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Hash mismatch'):
            refs.validate(self.manifest)

    def test_duplicates(self):
        self.write([self.entry, self.entry])
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            refs.validate(self.manifest)

    def test_escape(self):
        for name in ['../a', '/tmp/a']:
            self.write([dict(self.entry, path=name)])
            with self.assertRaisesRegex(ValueError, 'outside'):
                refs.validate(self.manifest)

    def test_all(self):
        self.write([dict(self.entry, id=i) for i in refs.IDS])
        self.assertEqual(refs.validate(self.manifest, True), [])

    def test_registered_root_original(self):
        name = refs.ROOT_ORIGINALS['red-front']
        (self.root / name).write_bytes(b'original')
        self.write([dict(self.entry, path=name)])
        self.assertNotIn('red-front', refs.validate(self.manifest))
        self.write([dict(self.entry, id='silver-side', path=name)])
        with self.assertRaisesRegex(ValueError, 'outside'):
            refs.validate(self.manifest)

    def test_root_symlink_rejected(self):
        name = refs.ROOT_ORIGINALS['red-front']
        (self.root / name).symlink_to(self.root / 'originals/a')
        self.write([dict(self.entry, path=name)])
        with self.assertRaisesRegex(ValueError, 'outside'):
            refs.validate(self.manifest)

    def test_optional_ai_references_do_not_become_required(self):
        self.write([dict(self.entry,id=i) for i in refs.REQUIRED_IDS])
        self.assertEqual(refs.validate(self.manifest,True),[])
        self.write([dict(self.entry,id='ai-red-7030')])
        self.assertEqual(set(refs.validate(self.manifest)),refs.REQUIRED_IDS)

    def test_optional_registered_hash_is_checked(self):
        self.write([dict(self.entry,id='ai-red-7034')])
        refs.validate(self.manifest)
        (self.root/'originals/a').write_bytes(b'changed screenshot')
        with self.assertRaisesRegex(ValueError,'Hash mismatch'):
            refs.validate(self.manifest)

    def test_optional_cannot_use_root_original_alias(self):
        self.write([dict(self.entry,id='ai-red-7032',path='zard-front-red.jpg')])
        with self.assertRaisesRegex(ValueError,'outside'):
            refs.validate(self.manifest)

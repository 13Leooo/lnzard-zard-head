import importlib.util
from pathlib import Path
import tempfile
import unittest
try:
    from PIL import Image
except ImportError:
    Image = None
ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(Image is None, 'Pillow is optional for basic reference tests')
class CompareTests(unittest.TestCase):
    def test_pixels_and_original_preserved(self):
        spec = importlib.util.spec_from_file_location('compare', ROOT / 'scripts/blender/compare.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        (ROOT / 'outputs').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / 'outputs') as folder:
            a, b, out = [Path(folder) / name for name in ['a.png', 'b.png', 'out.png']]
            Image.new('RGB', (10, 20), 'red').save(a)
            Image.new('RGB', (15, 8), 'blue').save(b)
            before = a.read_bytes()
            module.compare(a, b, out)
            self.assertEqual(a.read_bytes(), before)
            with Image.open(out) as result:
                self.assertEqual(result.size, (25, 52))
                self.assertEqual(result.getpixel((0, 32)), (255, 0, 0))
                self.assertEqual(result.getpixel((10, 32)), (0, 0, 255))
            with self.assertRaises(ValueError):
                module.compare(a, b, out)
            with self.assertRaises(ValueError):
                module.compare(a, b, ROOT / 'references/no.png')

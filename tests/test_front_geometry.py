import importlib.util
import math
from pathlib import Path
import unittest
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('front_geometry', ROOT/'scripts/blender/front_geometry.py')
front = importlib.util.module_from_spec(spec)
spec.loader.exec_module(front)


class FrontGeometryTests(unittest.TestCase):
    def setUp(self):
        self.data = front.load()

    def test_source_dimensions_and_landmarks(self):
        from PIL import Image
        with Image.open(ROOT/self.data['source']) as im:
            self.assertEqual(im.size, tuple(self.data['image_size']))
        w,h = self.data['image_size']
        self.assertGreaterEqual(len(self.data['coordinates']), 20)
        for x,y in self.data['coordinates'].values():
            self.assertTrue(0 <= x < w and 0 <= y < h)
        for names in [self.data['outline']]+self.data['ridges']:
            self.assertTrue(set(names) <= self.data['coordinates'].keys())

    def test_guides_and_bounds(self):
        self.assertEqual(len(self.data['spikes']), 6)
        self.assertEqual(len(self.data['eyes']), 2)
        self.assertLess(self.data['eyes'][0]['center'][0], self.data['coordinates']['nose'][0])
        self.assertGreater(self.data['eyes'][1]['center'][0], self.data['coordinates']['nose'][0])
        for eye in self.data['eyes']:
            points = front.eye_points(eye)
            self.assertEqual(len(points),96)
            self.assertAlmostEqual(sum(p[0] for p in points)/96,eye['center'][0])
            self.assertAlmostEqual(sum(p[1] for p in points)/96,eye['center'][1])
        for spike in self.data['spikes']:
            self.assertEqual(len(spike['polygon']),3)

    def test_depth_does_not_change_front_coordinates(self):
        for name, pixel in self.data['coordinates'].items():
            for depth in [0,.025,.115]:
                x,y,z = front.xyz(pixel,depth)
                self.assertAlmostEqual(x*1000+600,pixel[0])
                self.assertAlmostEqual(850-z*1000,pixel[1])
                self.assertEqual(y,-depth)

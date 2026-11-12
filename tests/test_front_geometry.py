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

class SymmetryTests(unittest.TestCase):
    def test_landmarks_and_center_axis(self):
        data = front.load()
        for name, point in data['coordinates'].items():
            if name.endswith('_left'):
                other = data['coordinates'][name.replace('_left', '_right')]
                self.assertEqual(other, [1200-point[0], point[1]])
                x,y,z = front.xyz(point,.025)
                self.assertEqual(front.xyz(other,.025), (-x,y,z))
            elif not name.endswith('_right'):
                self.assertEqual(front.xyz(point)[0], 0)

    def test_eyes_and_three_spike_pairs(self):
        data = front.load()
        left,right = data['eyes']
        self.assertEqual(right['rotation_degrees'], -left['rotation_degrees'])
        self.assertEqual(right['radii'],left['radii'])
        for a,b in zip(front.eye_points(left),front.eye_points(right)):
            self.assertEqual(b,[1200-a[0],a[1]])
        spikes = {s['id']:s['polygon'] for s in data['spikes']}
        self.assertEqual(len(spikes),6)
        for level in ('upper','middle','lower'):
            a,b = spikes['image-left-'+level],spikes['image-right-'+level]
            self.assertEqual(b,[[1200-x,y] for x,y in a])
            # Reflection preserves every edge length and reverses horizontal direction.
            for i in range(3):
                self.assertAlmostEqual(math.dist(a[i],a[(i+1)%3]), math.dist(b[i],b[(i+1)%3]))

    def test_right_annotations_cannot_drive_geometry(self):
        import json
        raw = json.loads((ROOT/'design/front-landmarks.json').read_text())
        expected = front.symmetric(raw)
        raw['coordinates']['chin_right'] = [1000,1200]
        raw['eyes'][1]['center'] = [1000,1000]
        raw['spikes'][-1]['polygon'][0] = [1100,1000]
        actual = front.symmetric(raw)
        for field in ('coordinates','eyes','spikes'):
            self.assertEqual(actual[field],expected[field])
        raw['coordinates']['chin_left'][0] += 3
        actual = front.symmetric(raw)
        self.assertEqual(actual['coordinates']['chin_right'][0],
                         expected['coordinates']['chin_right'][0]-3)

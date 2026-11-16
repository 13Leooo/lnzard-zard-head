import sys
import unittest
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts/blender'))
import full_head_geometry as full
from front_geometry import load,xyz


class FullHeadTests(unittest.TestCase):
    def test_exterior_symmetry_and_connectivity(self):
        vertices,faces=full.exterior()
        mirror=lambda p:(-p[0],p[1],p[2])
        key=lambda p:tuple(round(x,10) for x in p)
        self.assertEqual(Counter(map(key,vertices)),Counter(key(mirror(p)) for p in vertices))
        face_keys=lambda reflected:Counter(tuple(sorted(key(mirror(vertices[i]) if reflected else vertices[i]) for i in f)) for f in faces)
        self.assertEqual(face_keys(False),face_keys(True))
        edges=Counter(tuple(sorted((a,b))) for f in faces for a,b in zip(f,f[1:]+f[:1]))
        self.assertLessEqual(max(edges.values()),2)
        self.assertGreater(sum(n==1 for n in edges.values()),0) # Deliberately open underside/front.

    def test_face_attachment_and_rear_coverage(self):
        cfg=full.config()
        data=load()
        vertices,faces=full.exterior()
        for name,v in zip(cfg['arch'],vertices):
            depth=.065 if name=='top_center' else (.02 if name.startswith('jaw_') else 0)
            self.assertEqual(v,xyz(data['coordinates'][name],depth))
        self.assertEqual(max(v[1] for v in vertices),.62)
        self.assertGreater(len(faces),30)
        self.assertTrue(all(v[1]==.62 for v in [vertices[i] for i in faces[-1]]))
        self.assertEqual(full.config()['provisional_head_circumference_mm'],600)

    def test_scale_is_explicit_hypothesis(self):
        import hashlib
        cfg=full.config()
        self.assertEqual(hashlib.sha256((ROOT/cfg['source_blend']).read_bytes()).hexdigest(),cfg['phase2_blend_sha256'])
        self.assertAlmostEqual(full.meters_per_unit()*.614*1000,260)
        self.assertTrue(590 < full.head_ellipse_circumference_mm() < 610)

import sys
import math
import unittest
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/blender'))
import integrated_helmet_geometry as g

class IntegratedHelmetTests(unittest.TestCase):
    def test_face_anchors_are_retained(self):
        vertices,faces,n=g.helmet()
        for i,point in enumerate(g.anchors()):
            self.assertEqual(vertices[i*g.config()['edge_subdivisions']],point)
        self.assertEqual(vertices[n//2][0],0)

    def test_symmetric_vertices_and_faces(self):
        vertices,faces,n=g.helmet()
        key=lambda p:tuple(round(x,8) for x in p)
        reflect=lambda p:(-p[0],p[1],p[2])
        self.assertEqual(Counter(map(key,vertices)),Counter(key(reflect(p)) for p in vertices))
        original=Counter(tuple(sorted(key(vertices[i]) for i in f)) for f in faces)
        mirrored=Counter(tuple(sorted(key(reflect(vertices[i])) for i in f)) for f in faces)
        self.assertEqual(original,mirrored)

    def test_rounded_rear_and_single_surface(self):
        vertices,faces,n=g.helmet()
        ymax=max(p[1] for p in vertices)
        self.assertAlmostEqual(ymax,.48)
        self.assertEqual(sum(abs(p[1]-ymax)<1e-8 for p in vertices),1)
        self.assertGreater(max(p[2] for p in vertices),max(p[2] for p in g.anchors()))
        edges=Counter(tuple(sorted((a,b))) for f in faces for a,b in zip(f,f[1:]+f[:1]))
        self.assertLessEqual(max(edges.values()),2)
        self.assertGreater(sum(v==1 for v in edges.values()),0)

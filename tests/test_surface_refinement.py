import sys
import math
import unittest
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/blender'))
from integrated_helmet_geometry import helmet
from surface_refinement_geometry import fair_front_band, mirrored_triangles


class SurfaceRefinementTests(unittest.TestCase):
    def test_rim_and_rounded_rear_fixed_and_local_change_bounded(self):
        original, faces, n=helmet()
        result=fair_front_band(original,n)
        changed=[i for i,(a,b) in enumerate(zip(original,result)) if a!=b]
        self.assertTrue(changed)
        self.assertTrue(all(i//n in (1,2,3) for i in changed))
        self.assertEqual(original[:n],result[:n])
        self.assertEqual(original[4*n:],result[4*n:])
        self.assertLessEqual(max(math.dist(a,b) for a,b in zip(original,result)),.001+1e-12)

    def test_complete_mirror_topology(self):
        original,faces,n=helmet()
        result=fair_front_band(original,n)
        key=lambda p:tuple(round(x,8) for x in p)
        mirror=lambda p:(-p[0],p[1],p[2])
        self.assertEqual(Counter(map(key,result)),Counter(key(mirror(p)) for p in result))
        self.assertEqual(Counter(tuple(sorted(key(result[i]) for i in f)) for f in faces),
                         Counter(tuple(sorted(key(mirror(result[i])) for i in f)) for f in faces))

    def test_render_triangles_follow_mirrored_diagonals(self):
        vertices,faces,n=helmet()
        vertices=fair_front_band(vertices,n)
        triangles=mirrored_triangles(vertices,faces)
        self.assertTrue(triangles)
        self.assertTrue(all(len(t)==3 for t in triangles))
        key=lambda p:tuple(round(x,7) for x in p)
        reflect=lambda p:(-p[0],p[1],p[2])
        self.assertEqual(Counter(tuple(sorted(key(vertices[i]) for i in t)) for t in triangles),
                         Counter(tuple(sorted(key(reflect(vertices[i])) for i in t)) for t in triangles))
        edges=Counter(tuple(sorted((a,b))) for t in triangles for a,b in zip(t,t[1:]+t[:1]))
        self.assertLessEqual(max(edges.values()),2)

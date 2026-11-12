import sys
import math
import unittest
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/blender'))
import face_appearance_geometry as g
from front_geometry import load,xyz,eye_points

class AppearanceTests(unittest.TestCase):
    def test_eye_projection_and_layer_order(self):
        c=g.config()['eye']
        v,f=g.annulus(1,c['outer_inner_ratio'],c['outer_front_depth'],c['outer_back_depth'])
        for a,b in zip(v[:96],eye_points(load()['eyes'][0])):
            self.assertAlmostEqual(a[0],xyz(b)[0])
            self.assertAlmostEqual(a[2],xyz(b)[2])
        self.assertGreater(c['outer_front_depth'],c['inner_ring_depth'])
        self.assertGreater(c['inner_ring_depth'],c['dish_depth'])
        self.assertGreater(c['dish_depth'],0)

    def test_closed_ring_and_wedges(self):
        c=g.config()['eye']
        for v,faces in [g.annulus(1,.9,.145,.13),g.annulus(.6,.46,.142,.133,0,.3,6,False)]+[g.spike(i) for i in range(3)]:
            edges=Counter(tuple(sorted((a,b))) for f in faces for a,b in zip(f,f[1:]+f[:1]))
            self.assertTrue(all(n==2 for n in edges.values()))
        for i in range(3):
            v,f=g.spike(i)
            expected=load()['spikes'][i]['polygon']
            for a,b in zip(v[:3],expected):
                self.assertEqual((a[0],a[2]),(xyz(b)[0],xyz(b)[2]))

    def test_mouth_frame_anchors_and_lattice(self):
        v,f=g.mouth_frame();d=load()['coordinates']
        for i,n in [(0,'mouth_left'),(1,'mouth_center'),(8,'v_tip'),(9,'jaw_left')]:
            self.assertEqual((v[i][0],v[i][2]),(xyz(d[n])[0],xyz(d[n])[2]))
        vertices,faces=g.mouth_lattice()
        self.assertEqual(len(vertices),2*(g.config()['mouth']['grid_steps']-1)*8)
        self.assertTrue(all(v[0]<=0 for v in vertices))
        self.assertEqual([p[0] for p in g.mouth_inner()][1:],[0,0])

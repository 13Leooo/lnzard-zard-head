import math
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/blender'))
from front_geometry import load,xyz
from multireference_face_geometry import config,vertex,mouth_delta


class MultiReferenceFaceTests(unittest.TestCase):
    def test_depth_profile_changes_without_moving_front_landmarks(self):
        c=config();data=load()
        for name in c['depths']:
            p=vertex(name);original=xyz(data['coordinates'][name])
            self.assertEqual((p[0],p[2]),(original[0],original[2]))
            if name.endswith('_left'):
                q=vertex(name.replace('_left','_right'))
                self.assertEqual(q,(-p[0],p[1],p[2]))
        self.assertGreater(c['depths']['nose'],c['depths']['brow_center'])
        self.assertGreater(c['depths']['brow_center'],c['depths']['top_center'])
        self.assertGreater(c['depths']['v_tip'],c['depths']['jaw_left'])

    def test_eye_is_recessed_behind_armor(self):
        c=config()['eye']
        self.assertGreater(c['opening_depth'],c['outer_front_depth'])
        self.assertGreater(c['outer_front_depth'],c['inner_segment_front_depth'])
        self.assertGreater(c['inner_segment_front_depth'],c['dish_depth'])
        self.assertGreater(c['dish_depth'],c['well_back_depth'])

    def test_shared_mouth_field_hits_anchors_and_mirrors(self):
        c=config();data=load()
        for name,old in {'mouth_left':0,'mouth_center':.065,'jaw_left':.02,'v_tip':.09}.items():
            x,_,z=xyz(data['coordinates'][name])
            self.assertAlmostEqual(mouth_delta(x,z),c['depths'][name]-old)
            self.assertEqual(mouth_delta(x,z),mouth_delta(-x,z))

    def test_forehead_panels_do_not_gain_an_extra_diagonal_crease(self):
        from multireference_face_geometry import PANELS
        for name in ('ForeheadUpper','ForeheadLower'):
            a,b,c,d=[vertex(n) for n in PANELS[name]]
            u=[b[i]-a[i] for i in range(3)];v=[c[i]-a[i] for i in range(3)]
            normal=(u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0])
            self.assertAlmostEqual(sum(normal[i]*(d[i]-a[i]) for i in range(3)),0,places=12)

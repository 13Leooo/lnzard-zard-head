import sys
import unittest
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/blender'))
from integrated_helmet_geometry import helmet
from surface_refinement_geometry import fair_front_band,mirrored_triangles
from multireference_face_geometry import vertex
from side_oblique_geometry import config,subdivide,swept_shell,pchip


class SideObliqueTests(unittest.TestCase):
    def geometry(self):
        v,f,n=helmet();v=fair_front_band(v,n);f=mirrored_triangles(v,f)
        names=['chin_left','lower_left','jaw_left','mouth_left','temple_left','top_left','top_center','top_right','temple_right','mouth_right','jaw_right','lower_right','chin_right']
        front=subdivide([vertex(n) for n in names])
        return v,f,front,swept_shell(v,f,front)

    def test_retains_rear_and_reconnects_new_front(self):
        old,faces,front,(v,f,report)=self.geometry()
        for i,j in report['rear_vertex_map'].items():self.assertEqual(v[j],old[i])
        self.assertEqual(v[:49],front)
        self.assertGreater(report['front_rows'],6)
        # Intermediate sections alter lateral width and height, not only depth.
        self.assertNotEqual(v[6*49+16][0],front[16][0])
        self.assertNotEqual(v[6*49+16][2],front[16][2])
        self.assertEqual(len(report['face_groups']),len(f))

    def test_swept_mesh_is_connected_and_mirrored(self):
        _,_,_,(v,f,report)=self.geometry()
        key=lambda p:tuple(round(x,7) for x in p)
        mirror=lambda p:(-p[0],p[1],p[2])
        self.assertEqual(Counter(map(key,v)),Counter(key(mirror(p)) for p in v))
        self.assertEqual(Counter(tuple(sorted(key(v[i]) for i in t)) for t in f),Counter(tuple(sorted(key(mirror(v[i])) for i in t)) for t in f))
        edges=Counter(tuple(sorted((a,b))) for t in f for a,b in zip(t,t[1:]+t[:1]))
        self.assertLessEqual(max(edges.values()),2)
        adj={i:set() for i in range(len(v))}
        for a,b in edges:adj[a].add(b);adj[b].add(a)
        seen={0};todo=[0]
        while todo:
            for p in adj[todo.pop()]-seen:seen.add(p);todo.append(p)
        self.assertEqual(len(seen),len(v))

    def test_longitudinal_interpolation_matches_join_tangent(self):
        values=[0,.04,.12,.18,.24]
        self.assertEqual(pchip(values,3,0),.18)
        self.assertAlmostEqual(pchip(values,3,1),.24)
        eps=1e-6;end=.08
        derivative=(pchip(values,3,1,end)-pchip(values,3,1-eps,end))/eps
        self.assertAlmostEqual(derivative,end,places=5)

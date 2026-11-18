"""Extend six direct-seated fins in their original panel planes."""
import json
import math
import sys
from itertools import combinations
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.geometry import closest_point_on_tri

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_inner_helmet_shell_01 import tree
from build_mouth_jaw_04 import mirror, points, triangles
from build_rear_shell_study_01 import material_state
from build_three_layer_helmet_03 import state
from build_zard_head_spikes_01 import TARGET as SOURCE01
from build_zard_head_spikes_02 import TARGET as SOURCE02, topology
from build_zard_head_spikes_03 import TARGET as SOURCE03
from build_zard_head_spikes_04 import TARGET as SOURCE04
from build_zard_head_spikes_05 import TARGET as SOURCE05
from build_zard_head_spikes_06 import TARGET as SOURCE06, wedge_face
from verify_approved_mouth_jaw import ROOT, sha, verify

OUT = ROOT/'artifacts/zard-head-spikes-07'
TARGET = OUT/'zard-head-spikes-07.blend'
THICKNESS = .032
EMISSION_CONTROL = 'PanelEmission'


EDGE = .56
HEIGHT_FACTOR=1.5


def extend_panel(obj):
    for a,b,tip in ((0,1,2),(3,4,5)):
        vertices=obj.data.vertices
        midpoint=(vertices[a].co+vertices[b].co)/2
        vertices[tip].co=midpoint+(vertices[tip].co-midpoint)*HEIGHT_FACTOR
    obj.data.update()


def audit(panels, fixed):
    meshes = {obj.name:triangles(obj) for obj in fixed+panels}
    trees = {name:tree(ts) for name,ts in meshes.items()}
    checks = {}
    for obj in panels:
        vs=list(map(Vector,points(obj)))
        wedge='RightWedgeArmor' if obj.name.startswith('PanelR') else 'LeftWedgeArmor'
        surface,n=wedge_face(next(o for o in fixed if o.name==wedge))
        signed=[(v-surface[0]).dot(n) for v in vs]
        bottom=[0,1,3,4]
        assert max(signed[i] for i in bottom)<0
        assert min(signed[i] for i in (2,5))>0
        assert min(signed)>-.03
        # The section through the seating plane is a convex quadrilateral.
        # All four corners must lie in the actual wedge triangle.
        seam=[]
        for i,j in ((0,2),(1,2),(3,5),(4,5)):
            p=vs[i].lerp(vs[j],-signed[i]/(signed[j]-signed[i]))
            assert (p-closest_point_on_tri(p,*surface)).length<2e-6
            seam.append(p)
        count=0
        for old in fixed:
            pairs=trees[obj.name].overlap(trees[old.name])
            if pairs:
                assert old.name==wedge,(obj.name,old.name)
                for _,j in pairs:
                    assert all(abs((Vector(p)-surface[0]).dot(n))<2e-6
                               for p in meshes[wedge][j]),(obj.name,meshes[wedge][j])
                count+=len(pairs)
        assert count>0
        edges=[(vs[i]-vs[(i+1)%3]).length for i in range(3)]
        assert abs(edges[0]-EDGE)<1e-6 and abs(edges[1]-edges[2])<2e-6
        midpoint=(vs[0]+vs[1])/2
        height=(vs[2]-midpoint).length
        assert abs(height-EDGE*math.sqrt(3)*HEIGHT_FACTOR/2)<2e-6
        assert abs((vs[1]-vs[0]).dot(vs[2]-midpoint))<1e-6
        normal=(vs[1]-vs[0]).cross(vs[2]-vs[0]).normalized()
        depths=[vs[i]-vs[i+3] for i in range(3)]
        assert all(abs(abs(d.dot(normal))-THICKNESS)<1e-6 for d in depths)
        assert all((d-depths[0]).length<1e-6 for d in depths)
        checks[obj.name]={'seated_on':wedge,'allowed_contact_pairs':count,
                          'signed_root_depths': [signed[i] for i in bottom],
                          'surface_contact_xz_y_vertices':[list(v) for v in seam],
                          'contact_lengths':[(seam[1]-seam[0]).length,(seam[3]-seam[2]).length],
                          'edge_lengths':edges,'height':height,'thickness':depths[0].length,
                          'topology':topology(obj)}
    assert not any(trees[a.name].overlap(trees[b.name]) for a,b in combinations(panels,2))
    for right,left in zip(panels[::2],panels[1::2]):
        assert [mirror(p) for p in points(right)]==points(left)
        assert [tuple(reversed(f.vertices)) for f in right.data.polygons]==[
            tuple(f.vertices) for f in left.data.polygons]
    return checks


def main():
    assert not OUT.exists()
    masters={}
    for old in (SOURCE01,SOURCE02,SOURCE03,SOURCE04,SOURCE05,SOURCE06):
        expected=json.loads(old.with_name('artifact-hashes.json').read_text())['sha256'][old.name]
        assert sha(old)==expected
        masters[old.name]=expected
    verify(SOURCE06)
    scene=bpy.context.scene
    names=[o.name for o in scene.objects if o.name.startswith('Panel')]
    assert len(names)==6
    assert not any(o.name.startswith('Base') for o in scene.objects)
    fixed=[o for o in scene.objects if o.type=='MESH' and o.name not in names]
    assert len(fixed)==13
    frozen={o.name:state(o) for o in fixed}
    materials=material_state(fixed)
    shells=[scene.objects[f'Panel{side}{i:02d}'] for i in range(1,4) for side in ('R','L')]
    original_roots={obj.name: [points(obj)[i] for i in (0,1,3,4)] for obj in shells}
    for obj in shells:
        extend_panel(obj)
    bpy.context.view_layer.update()
    report={'parts':audit(shells,fixed)}
    scene.name='ZardHeadSpikes07_REVIEW'
    scene['assembly_policy']='All outer armor fixed in one helmet; donning untested'
    OUT.mkdir()
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
    report['protection']=verify(TARGET)
    scene=bpy.context.scene
    assert {n:state(scene.objects[n]) for n in frozen}==frozen
    assert material_state([scene.objects[n] for n in materials])==materials
    assert audit([scene.objects[o] for o in report['parts']],
                 [scene.objects[o] for o in frozen])==report['parts']
    assert not any(o.name.startswith('Base') for o in scene.objects)
    for name, root in original_roots.items():
        assert [points(scene.objects[name])[i] for i in (0,1,3,4)]==root
    assert all(sha(p)==masters[p.name] for p in (SOURCE01,SOURCE02,SOURCE03,SOURCE04,SOURCE05,SOURCE06))
    report.update({'original_spike_blends_sha256':masters,'spikes_06_commit':'69ae4ef','base_vertices_unchanged':True,'height_factor':HEIGHT_FACTOR,
                   'panel_edge':EDGE,'supports':0,'unwanted_intersections':0,
                   'frozen_parts':list(frozen),'existing_materials_unchanged':True,
                   'mode':'appearance only, all exterior fixed; donning untested'})
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()

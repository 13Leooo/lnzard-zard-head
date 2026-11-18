"""Seat six equilateral diffuser fins directly in the frozen armor surface."""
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
from build_zard_head_spikes_03 import TARGET as SOURCE03, panel
from build_zard_head_spikes_04 import TARGET as SOURCE04
from build_zard_head_spikes_05 import TARGET as SOURCE05
from verify_approved_mouth_jaw import ROOT, sha, verify

OUT = ROOT/'artifacts/zard-head-spikes-06'
TARGET = OUT/'zard-head-spikes-06.blend'
THICKNESS = .032
EMISSION_CONTROL = 'PanelEmission'


EDGE = .56
CENTERS = (.36, 1.02, 1.68)
EMBED = .016


def wedge_face(obj):
    side = 'R' if obj.name.startswith('Right') else 'L'
    keys = (f'F02{side}',f'S02{side}',f'TempleJ_{side}')
    coordinates = dict(zip(obj['control_ids'], map(Vector,points(obj))))
    face = [coordinates[k] for k in keys]
    n = (face[1]-face[0]).cross(face[2]-face[0]).normalized()
    if n.x*face[0].x < 0:
        n.negate()
    return face,n


def dimensions(wedge, distance):
    face, normal = wedge_face(wedge)
    origin, end, temple = face
    along = (end-origin).normalized()
    inward = temple-origin
    inward = (inward-along*inward.dot(along)).normalized()
    tilt = Vector((.48,0,.88))
    up = (tilt-along*tilt.dot(along)).normalized()
    assert up.dot(normal)>.6
    middle = origin+along*distance+inward*.052-normal*EMBED
    cap = [middle-along*EDGE/2,middle+along*EDGE/2,middle+up*EDGE*math.sqrt(3)/2]
    n=along.cross(up).normalized()
    vs=[tuple(p+n*THICKNESS/2) for p in cap]+[tuple(p-n*THICKNESS/2) for p in cap]
    return vs,[(0,1,2),(5,4,3),(1,0,3,4),(2,1,4,5),(0,2,5,3)]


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
        assert max(edges)-min(edges)<2e-6
        normal=(vs[1]-vs[0]).cross(vs[2]-vs[0]).normalized()
        depths=[vs[i]-vs[i+3] for i in range(3)]
        assert all(abs(abs(d.dot(normal))-THICKNESS)<1e-6 for d in depths)
        assert all((d-depths[0]).length<1e-6 for d in depths)
        checks[obj.name]={'seated_on':wedge,'allowed_contact_pairs':count,
                          'signed_root_depths': [signed[i] for i in bottom],
                          'surface_contact_xz_y_vertices':[list(v) for v in seam],
                          'contact_lengths':[(seam[1]-seam[0]).length,(seam[3]-seam[2]).length],
                          'edge_lengths':edges,'thickness':depths[0].length,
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
    for old in (SOURCE01,SOURCE02,SOURCE03,SOURCE04,SOURCE05):
        expected=json.loads(old.with_name('artifact-hashes.json').read_text())['sha256'][old.name]
        assert sha(old)==expected
        masters[old.name]=expected
    verify(SOURCE05)
    scene=bpy.context.scene
    names=[o.name for o in scene.objects if o.name.startswith('Panel')]
    assert len(names)==6
    names += [o.name for o in scene.objects if o.name.startswith('Base')]
    assert len(names)==12
    fixed=[o for o in scene.objects if o.type=='MESH' and o.name not in names]
    assert len(fixed)==13
    frozen={o.name:state(o) for o in fixed}
    materials=material_state(fixed)
    mat=scene.objects[names[0]].data.materials[0]
    for name in names:
        bpy.data.objects.remove(scene.objects[name],do_unlink=True)
    collection=bpy.data.collections.new('06 - Direct seated LED fins')
    scene.collection.children.link(collection)
    shells=[]
    for i,distance in enumerate(CENTERS,1):
        vs,fs=dimensions(scene.objects["RightWedgeArmor"],distance)
        shells.append(panel(collection,f'PanelR{i:02d}',vs,fs,mat))
        shells.append(panel(collection,f'PanelL{i:02d}',[mirror(p) for p in vs],
                            [tuple(reversed(f)) for f in fs],mat))
    bpy.context.view_layer.update()
    report={'parts':audit(shells,fixed)}
    scene.name='ZardHeadSpikes06_REVIEW'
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
    assert all(sha(p)==masters[p.name] for p in (SOURCE01,SOURCE02,SOURCE03,SOURCE04,SOURCE05))
    report.update({'original_spike_blends_sha256':masters,'spikes_05_commit':'005677d',
                   'panel_edge':EDGE,'supports':0,'unwanted_intersections':0,
                   'frozen_parts':list(frozen),'existing_materials_unchanged':True,
                   'mode':'appearance only, all exterior fixed; donning untested'})
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()

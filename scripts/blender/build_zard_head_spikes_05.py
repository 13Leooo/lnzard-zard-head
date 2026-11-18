"""Fit six diffuser panels with discreet armor contact bases."""
import json
import math
import sys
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
from build_zard_head_spikes_02 import TARGET as SOURCE02
from build_zard_head_spikes_03 import TARGET as SOURCE03, panel, audit
from build_zard_head_spikes_04 import TARGET as SOURCE04
from verify_approved_mouth_jaw import ROOT, sha, verify

OUT = ROOT/'artifacts/zard-head-spikes-05'
TARGET = OUT/'zard-head-spikes-05.blend'
THICKNESS = .032
EMISSION_CONTROL = 'PanelEmission'


EDGE = .56
YAW = math.radians(73)
ROW = ((1.59,.64,.66),(1.66,1.21,.58),(1.73,1.78,.46))


def dimensions(x, y, z):
    center = Vector((x, y, z))
    along = Vector((math.cos(YAW),math.sin(YAW),0))
    up = Vector((0,0,1))
    altitude = EDGE*math.sqrt(3)/2
    face = [center-along*EDGE/2-up*altitude/3,
            center+along*EDGE/2-up*altitude/3,
            center+up*altitude*2/3]
    n=along.cross(up)
    vertices=[tuple(p+n*THICKNESS/2) for p in face]+[tuple(p-n*THICKNESS/2) for p in face]
    faces=[(0,1,2),(5,4,3),(1,0,3,4),(2,1,4,5),(0,2,5,3)]
    return vertices,faces


def bridge(vs, wedge):
    controls = dict(zip(wedge['control_ids'], map(Vector, points(wedge))))
    face = [controls[n] for n in ('F02R','S02R','TempleJ_R')]
    center = sum(face,Vector((0,0,0)))/3
    normal = (face[1]-face[0]).cross(face[2]-face[0]).normalized()
    if normal.x<0:
        normal.negate()
    top = [Vector(vs[i]) for i in (0,1,4,3)]
    mid = sum(top,Vector((0,0,0)))/4
    top = [mid.lerp(p,.64) for p in top]
    foot_center = closest_point_on_tri(mid,*face).lerp(center,.09)
    projected = [p-mid-normal*(p-mid).dot(normal) for p in top]
    scale = .82
    foot = [foot_center+delta*scale for delta in projected]
    while any((p-closest_point_on_tri(p,*face)).length>1e-6 for p in foot):
        scale *= .75
        assert scale>.03
        foot = [foot_center+delta*scale for delta in projected]
    faces=[(0,1,2,3),(7,6,5,4)]
    for i in range(4):
        j=(i+1)%4
        faces += [(j,i,i+4),(j,i+4,j+4)]
    vertices=top+foot
    volume=sum(vertices[f[0]].dot(vertices[f[i]].cross(vertices[f[i+1]]))/6
               for f in faces for i in range(1,len(f)-1))
    if volume<0:
        faces=[tuple(reversed(f)) for f in faces]
    depth=min((p-face[0]).dot(normal) for p in top)
    assert depth>-1e-6, (tuple(mid),depth)
    return [tuple(p) for p in top+foot],faces


def contact_checks(bases, panels, fixed):
    from itertools import combinations
    ft={o.name:tree(triangles(o)) for o in fixed}
    pt={o.name:tree(triangles(o)) for o in panels}
    bt={o.name:tree(triangles(o)) for o in bases}
    links={}
    for base,plate in zip(bases,panels):
        bt0=bt[base.name]
        name='RightWedgeArmor' if 'R' in base.name[-3:] else 'LeftWedgeArmor'
        for n,t in ft.items():
            if n!=name:
                assert not bt0.overlap(t),(base.name,n)
        for n,t in pt.items():
            if n!=plate.name:
                assert not bt0.overlap(t),(base.name,n)
        vs=points(base)
        prox=[pt[plate.name].find_nearest(Vector(p))[3] for p in vs[:4]]
        seat=[ft[name].find_nearest(Vector(p))[3] for p in vs[4:]]
        assert max(prox+seat)<2e-6
        links[base.name]={'armor':name,'panel':plate.name,
                         'panel_interface_vertex_gaps':prox,'armor_interface_vertex_gaps':seat,
                         'max_bridge_span':max((Vector(a)-Vector(b)).length for a,b in zip(vs[:4],vs[4:]))}
    assert not any(a.overlap(b) for a,b in combinations(bt.values(),2))
    for right,left in zip(bases[::2],bases[1::2]):
        assert [mirror(p) for p in points(right)]==points(left)
    return links


def main():
    assert not OUT.exists()
    masters={}
    for old in (SOURCE01,SOURCE02,SOURCE03,SOURCE04):
        expected=json.loads(old.with_name('artifact-hashes.json').read_text())['sha256'][old.name]
        assert sha(old)==expected
        masters[old.name]=expected
    verify(SOURCE04)
    scene=bpy.context.scene
    names=[o.name for o in scene.objects if o.name.startswith('Panel')]
    assert len(names)==6
    fixed=[o for o in scene.objects if o.type=='MESH' and o.name not in names]
    assert len(fixed)==13
    frozen={o.name:state(o) for o in fixed}
    materials=material_state(fixed)
    mat=scene.objects[names[0]].data.materials[0]
    for name in names:
        bpy.data.objects.remove(scene.objects[name],do_unlink=True)
    collection=bpy.data.collections.new('05 - Armor-connected LED panels')
    scene.collection.children.link(collection)
    shells=[]
    bases=[]
    wedge=scene.objects["RightWedgeArmor"]
    for i,xyz in enumerate(ROW,1):
        vs,fs=dimensions(*xyz)
        shells.append(panel(collection,f'PanelR{i:02d}',vs,fs,mat))
        shells.append(panel(collection,f'PanelL{i:02d}',[mirror(p) for p in vs],
                            [tuple(reversed(f)) for f in fs],mat))
        bv,bf=bridge(vs,wedge)
        bases.append(panel(collection,f'BaseR{i:02d}',bv,bf,wedge.data.materials[0]))
        bases.append(panel(collection,f'BaseL{i:02d}',[mirror(v) for v in bv],
                          [tuple(reversed(f)) for f in bf],wedge.data.materials[0]))
    bpy.context.view_layer.update()
    report=audit(shells,fixed)
    report['contacts']=contact_checks(bases,shells,fixed)
    scene.name='ZardHeadSpikes05_REVIEW'
    scene['assembly_policy']='All outer armor fixed in one helmet; donning untested'
    OUT.mkdir()
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
    report['protection']=verify(TARGET)
    scene=bpy.context.scene
    assert {n:state(scene.objects[n]) for n in frozen}==frozen
    assert material_state([scene.objects[n] for n in materials])==materials
    assert audit([scene.objects[o] for o in report['parts']],
                 [scene.objects[o] for o in frozen])=={
        k:v for k,v in report.items() if k not in ('protection','contacts')}
    assert all(sha(p)==masters[p.name] for p in (SOURCE01,SOURCE02,SOURCE03,SOURCE04))
    report.update({'original_spike_blends_sha256':masters,'spikes_04_commit':'00d07b4',
                   'panel_edge':EDGE,'right_row_xyz':ROW,
                   'frozen_parts':list(frozen),'existing_materials_unchanged':True,
                   'mode':'appearance only, all exterior fixed; donning untested'})
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()

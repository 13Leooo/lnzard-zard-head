"""Build six larger equilateral diffuser panels in level side rows."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_mouth_jaw_04 import mirror, points
from build_rear_shell_study_01 import material_state
from build_three_layer_helmet_03 import state
from build_zard_head_spikes_01 import TARGET as SOURCE01
from build_zard_head_spikes_02 import TARGET as SOURCE02
from build_zard_head_spikes_03 import TARGET as SOURCE03, panel, audit
from verify_approved_mouth_jaw import ROOT, sha, verify

OUT = ROOT/'artifacts/zard-head-spikes-04'
TARGET = OUT/'zard-head-spikes-04.blend'
THICKNESS = .032
EMISSION_CONTROL = 'PanelEmission'


EDGE = .56
CENTER_HEIGHT = .60
YAW = math.radians(73)
ROW = ((1.47,.66),(1.69,1.24),(1.91,1.82))


def dimensions(x, y):
    center = Vector((x, y, CENTER_HEIGHT))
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


def projected_gaps(panels):
    gaps = {}
    for name,axis in (('front',(1,0,0)),('side',(0,1,0)),('oblique',(2**-.5,2**-.5,0))):
        intervals = []
        for obj in panels:
            horizontal = [Vector(p).dot(Vector(axis)) for p in points(obj)]
            intervals.append((min(horizontal),max(horizontal)))
        distances = [b[0]-a[1] for a,b in zip(intervals,intervals[1:])]
        assert min(distances)>0, (name,distances)
        gaps[name]=distances
    return gaps


def main():
    assert not OUT.exists()
    masters={}
    for old in (SOURCE01,SOURCE02,SOURCE03):
        expected=json.loads(old.with_name('artifact-hashes.json').read_text())['sha256'][old.name]
        assert sha(old)==expected
        masters[old.name]=expected
    verify(SOURCE03)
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
    collection=bpy.data.collections.new('04 - Large level LED panels')
    scene.collection.children.link(collection)
    shells=[]
    for i,(x,y) in enumerate(ROW,1):
        vs,fs=dimensions(x,y)
        shells.append(panel(collection,f'PanelR{i:02d}',vs,fs,mat))
        shells.append(panel(collection,f'PanelL{i:02d}',[mirror(p) for p in vs],
                            [tuple(reversed(f)) for f in fs],mat))
    bpy.context.view_layer.update()
    report=audit(shells,fixed)
    separation=projected_gaps(shells[::2])
    scene.name='ZardHeadSpikes04_REVIEW'
    scene['assembly_policy']='All outer armor fixed in one helmet; donning untested'
    OUT.mkdir()
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
    report['protection']=verify(TARGET)
    scene=bpy.context.scene
    assert {n:state(scene.objects[n]) for n in frozen}==frozen
    assert material_state([scene.objects[n] for n in materials])==materials
    assert audit([scene.objects[o] for o in report['parts']],
                 [scene.objects[o] for o in frozen])=={
        k:v for k,v in report.items() if k!='protection'}
    assert all(sha(p)==masters[p.name] for p in (SOURCE01,SOURCE02,SOURCE03))
    report.update({'original_spike_blends_sha256':masters,'spikes_03_commit':'2e173ab',
                   'panel_edge':EDGE,'center_height':CENTER_HEIGHT,'right_row_xy':ROW,
                   'projected_horizontal_gaps':separation,
                   'frozen_parts':list(frozen),'existing_materials_unchanged':True,
                   'mode':'appearance only, all exterior fixed; donning untested'})
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()

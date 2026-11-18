"""Build six mirrored constant-thickness equilateral diffuser panels."""
import json
import math
import sys
from itertools import combinations
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_inner_helmet_shell_01 import tree
from build_mouth_jaw_04 import mirror, points, triangles
from build_rear_shell_study_01 import material_state
from build_three_layer_helmet_03 import state
from build_zard_head_spikes_01 import TARGET as SOURCE01
from build_zard_head_spikes_02 import NAMES, TARGET as SOURCE02, topology
from verify_approved_mouth_jaw import ROOT, sha, verify

OUT = ROOT/'artifacts/zard-head-spikes-03'
TARGET = OUT/'zard-head-spikes-03.blend'
THICKNESS = .032
EMISSION_CONTROL = 'PanelEmission'


def make_material(scene):
    scene[EMISSION_CONTROL] = 0.
    scene.id_properties_ui(EMISSION_CONTROL).update(
        min=0.,max=1.,description='0 = unlit diffuser; 1 = uniform orange visualization')
    material=bpy.data.materials.new('TrianglePanel03_SatinDiffuser')
    material.diffuse_color=(.65,.42,.27,1)
    material.use_nodes=True
    nodes=material.node_tree.nodes
    links=material.node_tree.links
    diffuser=nodes['Principled BSDF']
    diffuser.inputs['Base Color'].default_value=material.diffuse_color
    diffuser.inputs['Roughness'].default_value=.35
    diffuser.inputs['Transmission Weight'].default_value=.20
    emission=nodes.new('ShaderNodeEmission')
    emission.name='Uniform orange panel visualization'
    emission.inputs['Color'].default_value=(1,.16,.018,1)
    emission.inputs['Strength'].default_value=3.1
    mix=nodes.new('ShaderNodeMixShader')
    links.new(diffuser.outputs[0],mix.inputs[1])
    links.new(emission.outputs[0],mix.inputs[2])
    links.new(mix.outputs[0],nodes['Material Output'].inputs['Surface'])
    curve=mix.inputs[0].driver_add('default_value')
    driver=curve.driver
    driver.type='AVERAGE'
    var=driver.variables.new()
    var.name='panel_emission'
    var.type='SINGLE_PROP'
    var.targets[0].id_type='SCENE'
    var.targets[0].id=scene
    var.targets[0].data_path='["'+EMISSION_CONTROL+'"]'
    return material


def dimensions(old, degrees, inset, forward):
    # Reuse the visible outlines and stagger from 02. Each XZ triangle is
    # rigidly yawed as a whole before extruding along its plane normal.
    base=(Vector(old[4])+Vector(old[5]))/2
    y=sum(p[1] for p in old[:4])/4+.10
    base.y=y
    yaw=Matrix.Rotation(math.radians(degrees),3,'Z')
    front=[base+yaw@Vector((p[0]-base.x,0,p[2]-base.z))
           for p in old[4:7]]
    outward=(front[2]-(front[0]+front[1])/2)
    outward.y=0
    outward.normalize()
    shift=-outward*inset+Vector((0,-forward,0))
    front=[p+shift for p in front]
    normal=(front[1]-front[0]).cross(front[2]-front[0]).normalized()
    vs=[tuple(p+normal*THICKNESS/2) for p in front]+[
        tuple(p-normal*THICKNESS/2) for p in front]
    fs=[(0,1,2),(5,4,3),(1,0,3,4),(2,1,4,5),(0,2,5,3)]
    return vs,fs


def panel(collection,name,vs,fs,material):
    mesh=bpy.data.meshes.new(name+'_UniformPrism')
    mesh.from_pydata(vs,[],fs)
    mesh.update()
    mesh.materials.append(material)
    obj=bpy.data.objects.new(name,mesh)
    collection.objects.link(obj)
    return obj


def audit(shells,objects):
    frozen={o.name:tree(triangles(o)) for o in objects}
    panels={o.name:tree(triangles(o)) for o in shells}
    conflicts=[(a,b) for a,ta in panels.items() for b,tb in frozen.items() if ta.overlap(tb)]
    collisions=[(a,b) for a,b in combinations(panels,2) if panels[a].overlap(panels[b])]
    assert not(conflicts or collisions),(conflicts,collisions)
    stats={}
    for p in shells:
        mesh=topology(p)
        assert mesh['vertices']==6 and mesh['faces']==5
        vs=list(map(Vector,points(p)))
        normal=(vs[1]-vs[0]).cross(vs[2]-vs[0]).normalized()
        if (vs[0]-vs[3]).dot(normal)<0:
            normal.negate()
        # Independent signed-plane and corresponding-vertex offset checks.
        offsets=[(v-vs[0]).dot(normal) for v in vs[3:]]
        assert max(offsets)-min(offsets)<1e-6
        assert max(abs(t+THICKNESS) for t in offsets)<1e-6
        assert max(((a-b)+normal*THICKNESS).length for a,b in zip(vs[3:],vs[:3]))<1e-6
        sides=[(vs[i]-vs[(i+1)%3]).length for i in range(3)]
        assert max(sides)/min(sides)<1.000002
        wedge='RightWedgeArmor' if p.name.startswith('PanelR') else 'LeftWedgeArmor'
        base_gaps=[frozen[wedge].find_nearest(vs[i])[3] for i in (0,1,3,4)]
        stats[p.name]={'base_vertex_gaps':base_gaps,'side_lengths':sides,'side_ratio':max(sides)/min(sides),
                      'thicknesses':[-d for d in offsets],
                      'opposite_plane_deviation':max(offsets)-min(offsets),
                      'mesh':mesh}
    for a,b in zip(shells[::2],shells[1::2]):
        assert [mirror(p) for p in points(a)]==points(b)
        assert [tuple(reversed(p.vertices)) for p in a.data.polygons]==[
            tuple(p.vertices) for p in b.data.polygons]
    return {'parts':stats,'nonpanel_intersections':conflicts,'panel_intersections':collisions,
            'mirror_error':0}


def main():
    assert not OUT.exists()
    masters={}
    for old in (SOURCE01,SOURCE02):
        expected=json.loads(old.with_name('artifact-hashes.json').read_text())['sha256'][old.name]
        assert sha(old)==expected
        masters[old.name]=expected
    verify(SOURCE02)
    scene=bpy.context.scene
    fixed=[o for o in scene.objects if o.type=='MESH' and o.name not in NAMES]
    assert len(fixed)==13
    frozen={o.name:state(o) for o in fixed}
    materials=material_state(fixed)
    prior=[points(scene.objects[n]) for n in NAMES[::2]]
    # Only the unsaved duplicate loses the 02 spike objects.
    for name in NAMES:
        bpy.data.objects.remove(scene.objects[name],do_unlink=True)
    collection=bpy.data.collections.new('03 - Flat LED appearance panels')
    scene.collection.children.link(collection)
    mat=make_material(scene)
    shells=[]
    arrangement=((12,.025,.10),(15,.06,.36),(18,.105,.58))
    for i,(old,(yaw,inset,forward)) in enumerate(zip(prior,arrangement),1):
        vs,fs=dimensions(old,yaw,inset,forward)
        shells.append(panel(collection,f'PanelR{i:02d}',vs,fs,mat))
        shells.append(panel(collection,f'PanelL{i:02d}',[mirror(p) for p in vs],
                            [tuple(reversed(f)) for f in fs],mat))
    bpy.context.view_layer.update()
    report=audit(shells,fixed)
    scene.name='ZardHeadSpikes03_REVIEW'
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
    assert all(sha(p)==masters[p.name] for p in (SOURCE01,SOURCE02))
    report.update({'both_original_spike_blends_sha256':masters,'spikes_02_commit':'76ddaea',
                   'frozen_parts':list(frozen),'existing_materials_unchanged':True,
                   'mode':'appearance only, all exterior fixed; donning untested'})
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()

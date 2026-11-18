"""Build six independent appearance-only spikes on the frozen prototype 03."""
import json
import sys
from itertools import combinations
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_inner_helmet_shell_01 import tree
from build_mouth_jaw_04 import mirror, points, triangles
from build_rear_shell_study_01 import material_state
from build_three_layer_helmet_02 import DOME, RING, nominal_tree
from build_three_layer_helmet_03 import TARGET as SOURCE, docking, state
from mouth_collision_geometry import cyclic
from verify_approved_mouth_jaw import ROOT, sha, verify

OUT = ROOT/'artifacts/zard-head-spikes-01'
TARGET = OUT/'zard-head-spikes-01.blend'
# Along the F02R-S02R upper edge, toward the exterior wedge face.
DESIGN = (
    (.165, .23, .17, (.37,.15,.60)),
    (.43, .26, .19, (.55,.31,.50)),
    (.72, .25, .17, (.62,.45,.42)),
)
ROOT_CLEARANCE = .018


def spike_material():
    mat = bpy.data.materials.new('Spike01_SatinCopper')
    mat.diffuse_color = (.43,.16,.052,1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value = mat.diffuse_color
    shader.inputs['Metallic'].default_value = .43
    shader.inputs['Roughness'].default_value = .38
    return mat


def root_frame(wedge):
    control = dict(zip(wedge['control_ids'],map(Vector,points(wedge))))
    start, end, temple = (control[key] for key in ('F02R','S02R','TempleJ_R'))
    along = (end-start).normalized()
    across = temple-start
    across = (across - along * across.dot(along)).normalized()
    normal = along.cross(across)
    if normal.x < 0:
        normal.negate()
    return start,end,along,across,normal


def spike_geometry(frame, specification):
    start,end,along,across,normal = frame
    location,length,width,offset = specification
    center = start.lerp(end,location) + across * (width*.5+.024) + normal*ROOT_CLEARANCE
    root = [center+along*a*length+across*b*width for a,b in
            [(-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5)]]
    tip = center+Vector(offset)
    # A second bevel ring creates angular highlights with angular taper surfaces.
    shoulder = [center.lerp(tip,.36)+(p-center)*.63 for p in root]
    vertices = [tuple(p) for p in root+shoulder+[tip]]
    faces = [(3,2,1,0)]
    for a in range(4):
        b = (a+1)%4
        faces += [(a,b,b+4,a+4),(a+4,b+4,8)]
    volume = sum(Vector(vertices[f[0]]).dot(Vector(vertices[f[i]]).cross(Vector(vertices[f[i+1]])))/6
                 for f in faces for i in range(1,len(f)-1))
    if volume<0:
        faces = [tuple(reversed(f)) for f in faces]
    assert (tip-center).dot(normal)>0
    return vertices,faces


def add_spike(scene, name, vertices, faces, material):
    mesh = bpy.data.meshes.new(name+'_Facets')
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    obj['stage'] = 'appearance prototype 01 / independent part / review pending'
    return obj


def audit(scene, spikes, fixed):
    spike_tris = {obj.name:triangles(obj) for obj in spikes}
    spike_trees = {name:tree(ts) for name,ts in spike_tris.items()}
    fixed_tris = {obj.name:triangles(obj) for obj in fixed}
    fixed_trees = {name:tree(ts) for name,ts in fixed_tris.items()}
    pairs = {name:[other for other,bvh in fixed_trees.items() if t.overlap(bvh)]
             for name,t in spike_trees.items()}
    assert not any(pairs.values()),pairs
    assert not any(a.overlap(b) for a,b in combinations(spike_trees.values(),2))
    for right,left in zip(spikes[::2],spikes[1::2]):
        vr,vl=points(right),points(left)
        assert [mirror(p) for p in vr]==vl
        assert {cyclic([mirror(vr[i]) for i in reversed(f.vertices)]) for f in right.data.polygons} == {
            cyclic([vl[i] for i in f.vertices]) for f in left.data.polygons}

    minimum_head = min(nominal_tree(ts).find_nearest(Vector((0,0,0)))[3] for ts in spike_tris.values())
    assert minimum_head>1
    # Keep the spikes out of conservative forward sight and low neck volumes.
    eye_objects=[obj for obj in fixed if obj.name.startswith('Eye')]
    spike_y_min=min(v[1] for o in spikes for v in points(o))
    eyes_y_max=max(v[1] for obj in eye_objects for v in points(obj))
    rim_z=max(v[2] for v in points(scene.objects[DOME])[:64])
    spike_z_min=min(v[2] for o in spikes for v in points(o))
    assert spike_y_min>eyes_y_max and spike_z_min>rim_z,(spike_y_min,eyes_y_max,spike_z_min,rim_z)

    moving={n:ts for n,ts in fixed_tris.items() if n not in (DOME,RING)}
    moving.update(spike_tris)
    fit=docking(moving,fixed_tris[DOME]+fixed_tris[RING])
    anchor_gaps={}
    for obj in spikes:
        wedge='RightWedgeArmor' if obj.name.startswith('SpikeR') else 'LeftWedgeArmor'
        nearest=[fixed_trees[wedge].find_nearest(Vector(p))[3] for p in points(obj)[:4]]
        assert min(nearest)>.012 and max(nearest)<.055,(obj.name,nearest)
        anchor_gaps[obj.name]=nearest
    return {'armor_dome_ring_intersections':pairs,'spike_pair_intersections':0,
            'mirror_error':0,'minimum_head_normalized_radius':minimum_head,
            'spike_min_y':spike_y_min,'eye_mesh_max_y':eyes_y_max,
            'spike_min_z':spike_z_min,'outer_neck_rim_max_z':rim_z,
            'armor_base_vertex_gaps':anchor_gaps,
            'B_armor_and_spikes_front_attachment_and_removal':fit,
            'parts':{obj.name:points(obj) for obj in spikes}}


def main():
    assert not OUT.exists()
    manifest=json.loads(SOURCE.with_name('artifact-hashes.json').read_text())['sha256']
    assert sha(SOURCE)==manifest[SOURCE.name]
    source_guard=verify(SOURCE)
    scene=bpy.context.scene
    fixed=[o for o in scene.objects if o.type=='MESH' and o.name!='HeadEnvelope_Provisional']
    assert len(fixed)==12
    protected=[*fixed,scene.objects['HeadEnvelope_Provisional']]
    frozen={o.name:state(o) for o in protected}
    materials=material_state(fixed)
    frame=root_frame(scene.objects['RightWedgeArmor'])
    material=spike_material()
    spikes=[]
    for i,spec in enumerate(DESIGN,1):
        vs,fs=spike_geometry(frame,spec)
        spikes.append(add_spike(scene,f'SpikeR{i:02d}',vs,fs,material))
        spikes.append(add_spike(scene,f'SpikeL{i:02d}',[mirror(v) for v in vs],
                                [tuple(reversed(f)) for f in fs],material))
    bpy.context.view_layer.update()
    report=audit(scene,spikes,fixed)
    scene.name='ZardHeadSpikes01_REVIEW'
    OUT.mkdir()
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
    report['protection']=verify(TARGET)
    scene=bpy.context.scene
    assert report['protection']['approved_face_and_eye_parts']==source_guard['approved_face_and_eye_parts']
    assert len([o for o in scene.objects if o.type=='MESH'])==19
    assert {n:state(scene.objects[n]) for n in frozen}==frozen
    assert material_state([scene.objects[n] for n in materials])==materials
    assert {n:points(scene.objects[n]) for n in report['parts']}==report['parts']
    assert sha(SOURCE)==manifest[SOURCE.name]
    report['frozen_source_sha256']=manifest[SOURCE.name]
    report['unchanged_geometry_and_materials']=[obj for obj in frozen]
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()

"""Replace only the six spike meshes with broad, solid triangular facets."""
import json
import math
import sys
from itertools import combinations
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_inner_helmet_shell_01 import tree
from build_mouth_jaw_04 import mirror, points, triangles
from build_rear_shell_study_01 import material_state
from build_three_layer_helmet_03 import state
from build_zard_head_spikes_01 import TARGET as SOURCE
from verify_approved_mouth_jaw import ROOT, sha, verify

OUT = ROOT/'artifacts/zard-head-spikes-02'
TARGET = OUT/'zard-head-spikes-02.blend'
WIDTHS = (.36, .39, .37)
DEPTHS = (.18, .21, .20)
NAMES = [f'Spike{side}{i:02d}' for i in range(1,4) for side in ('R','L')]


def revised_shape(old, edge, width, depth):
    root = sum((Vector(p) for p in old[:4]), Vector((0,0,0)))/4
    direction = Vector(old[-1])-root
    tangent = edge[1]-edge[0]
    tangent.y = 0
    tangent.normalize()
    outward = Vector((-tangent.z,0,tangent.x))
    # Place the visible triangle's base just beyond the armor silhouette.
    # The original root footprint remains connected beneath that triangle.
    setback = max(0., .018-(root-edge[0]).dot(outward))
    visible_base = root+outward*setback
    visible_base.y += direction.y*.24
    tip = visible_base+outward*(math.sqrt(3)*width/2)
    tip.y += direction.y*.66
    ridge = visible_base.lerp(tip,.32)
    depth_offset = Vector((0,depth/2,0))
    controls = [tuple(p) for p in (visible_base-tangent*width/2,
                visible_base+tangent*width/2,tip,ridge-depth_offset,ridge+depth_offset)]
    vertices = [*old[:4], *controls]
    # Exact convex facets join the retained root footprint and broad crown.
    hull = bmesh.new()
    try:
        vs = [hull.verts.new(v) for v in vertices]
        result = bmesh.ops.convex_hull(hull,input=vs,use_existing_faces=False)
        assert result['geom']
        hull.verts.index_update()
        faces = [tuple(v.index for v in f.verts) for f in hull.faces]
        used = sorted({i for face in faces for i in face})
        assert {0,1,2,3,4,5,6} <= set(used)
        indices = {old:new for new,old in enumerate(used)}
        volume = hull.calc_volume(signed=True)
        if volume<0:
            faces = [tuple(reversed(f)) for f in faces]
    finally:
        hull.free()
    return [vertices[i] for i in used], [tuple(indices[i] for i in f) for f in faces]


def set_shape(obj, vs, faces):
    mat = obj.data.materials[0]
    mesh = bpy.data.meshes.new(obj.name+'_BroadTriangle02')
    mesh.from_pydata(vs,[],faces)
    mesh.update()
    mesh.materials.append(mat)
    obj.data = mesh
    obj['stage'] = 'appearance prototype 02 / independent part / review pending'


def topology(obj):
    mesh = bmesh.new()
    try:
        mesh.from_mesh(obj.data)
        assert all(edge.is_manifold and edge.is_contiguous for edge in mesh.edges)
        volume = mesh.calc_volume(signed=True)
        assert volume > 0
        return {'vertices': len(mesh.verts), 'faces': len(mesh.faces), 'volume': volume}
    finally:
        mesh.free()


def projected_edges(obj):
    # Vertices 4 through 6 bound the triangular overhang beyond the armor.
    p=[(v[0],v[2]) for v in points(obj)]
    return [math.dist(p[a],p[b]) for a,b in [(4,5),(5,6),(6,4)]]


def main():
    assert not OUT.exists()
    manifest=json.loads(SOURCE.with_name('artifact-hashes.json').read_text())['sha256']
    assert sha(SOURCE)==manifest[SOURCE.name]
    verify(SOURCE)
    scene=bpy.context.scene
    fixed=[o for o in scene.objects if o.type=='MESH' and o.name not in NAMES]
    assert len(fixed)==13
    all_objects=fixed+[scene.objects[n] for n in NAMES]
    before={o.name:state(o) for o in fixed}
    materials=material_state(all_objects)
    wedge=scene.objects['RightWedgeArmor']
    controls=dict(zip(wedge['control_ids'],map(Vector,points(wedge))))
    edge=controls['F02R'],controls['TempleJ_R']
    roots={}
    for i,(width,depth) in enumerate(zip(WIDTHS,DEPTHS)):
        right,left=(scene.objects[n] for n in NAMES[2*i:2*i+2])
        old=points(right)
        root=[sum(p[i] for p in old[:4])/4 for i in range(3)]
        vs,faces=revised_shape(old,edge,width,depth)
        set_shape(right,vs,faces)
        set_shape(left,[mirror(v) for v in vs],[tuple(reversed(f)) for f in faces])
        roots[right.name]=root
        roots[left.name]=mirror(root)
    bpy.context.view_layer.update()
    spikes=[scene.objects[n] for n in NAMES]
    checks={o.name:topology(o) for o in spikes}
    rays={o.name:tree(triangles(o)) for o in fixed+spikes}
    conflicts=[(a,b) for a in NAMES for b in before if rays[a].overlap(rays[b])]
    pair_conflicts=[(a,b) for a,b in combinations(NAMES,2) if rays[a].overlap(rays[b])]
    assert not(conflicts or pair_conflicts),(conflicts,pair_conflicts)
    ratios={}
    for o in spikes:
        vs=points(o)
        root=[sum(p[i] for p in vs[:4])/4 for i in range(3)]
        assert math.dist(root,roots[o.name])<1e-7
        sides=projected_edges(o)
        assert max(sides)/min(sides)<1.001
        ratios[o.name]={'front_sides':sides,'max_to_min_ratio':max(sides)/min(sides),
                        'minimum_ridge_thickness_along_y':DEPTHS[(int(o.name[-2:])-1)],
                        'root_center':root}
    for right,left in zip(spikes[::2],spikes[1::2]):
        assert [mirror(v) for v in points(right)]==points(left)
        assert [tuple(reversed(f.vertices)) for f in right.data.polygons]==[
            tuple(f.vertices) for f in left.data.polygons]
    scene.name='ZardHeadSpikes02_REVIEW'
    scene['assembly_policy']='All outer armor fixed as one helmet; appearance study only'
    OUT.mkdir()
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
    protection=verify(TARGET)
    scene=bpy.context.scene
    assert {n:state(scene.objects[n]) for n in before}==before
    assert material_state([scene.objects[n] for n in materials])==materials
    assert sha(SOURCE)==manifest[SOURCE.name]
    report={'source_commit':'41bbddc','source_sha256':manifest[SOURCE.name],
            'spikes':ratios,'closed_meshes':checks,'frozen_nonspike_objects':list(before),
            'spike_materials_unchanged':True,'fixed_mesh_intersections':conflicts,
            'spike_pair_intersections':pair_conflicts,'protection':protection,
            'assembly':'All outer armor fixed; donning untested; appearance only'}
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()

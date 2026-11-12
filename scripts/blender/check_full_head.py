"""Reload checks: unchanged Phase2 geometry, symmetric exterior, spatial study."""
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from front_geometry import ROOT
from full_head_geometry import config,meters_per_unit,head_ellipse_circumference_mm


def snapshot(obj):
    result={'type':obj.type,'matrix':[list(row) for row in obj.matrix_world]}
    if obj.type=='MESH':
        result.update(vertices=[list(v.co) for v in obj.data.vertices],
                      faces=[list(f.vertices) for f in obj.data.polygons])
    elif obj.type=='CURVE':
        result.update(bevel_depth=obj.data.bevel_depth,bevel_resolution=obj.data.bevel_resolution,
                      splines=[{'type':s.type,'cyclic':s.use_cyclic_u,
                                'points':[list(p.co) for p in s.points]} for s in obj.data.splines])
    elif obj.type=='CAMERA':
        result.update(projection=obj.data.type,ortho_scale=obj.data.ortho_scale)
    if hasattr(obj.data,'materials'):
        result['materials']=[{'diffuse':list(m.diffuse_color),
            'emission':[list(n.inputs['Color'].default_value) for n in m.node_tree.nodes if n.type=='EMISSION']}
            for m in obj.data.materials]
    return result

assert hashlib.sha256((ROOT/config()['source_blend']).read_bytes()).hexdigest()==config()['phase2_blend_sha256']
target=Path(bpy.data.filepath)
scene=bpy.context.scene
actual={o.name:snapshot(o) for o in scene.objects if o.get('phase3_preserved_phase2')}
bpy.ops.wm.open_mainfile(filepath=str(ROOT/config()['source_blend']))
expected={o.name:snapshot(o) for o in bpy.context.scene.objects}
assert actual==expected,'Phase2 face/camera/material data changed'
bpy.ops.wm.open_mainfile(filepath=str(target))
scene=bpy.context.scene
obj=bpy.data.objects['FullHead_Exterior_Surface']
vertices=[tuple(obj.matrix_world@v.co) for v in obj.data.vertices]
mirror=lambda p:(-p[0],p[1],p[2])
errors=[min(math.dist(mirror(p),q) for q in vertices) for p in vertices]
assert max(errors)<1e-7
def face_keys(reflected):
    return Counter(tuple(sorted(tuple(round(c,7) for c in (mirror(vertices[i]) if reflected else vertices[i]))
                                for i in f.vertices)) for f in obj.data.polygons)
assert face_keys(False)==face_keys(True)
edges=Counter(tuple(sorted((a,b))) for f in obj.data.polygons for a,b in zip(list(f.vertices),list(f.vertices)[1:]+list(f.vertices)[:1]))
assert max(edges.values())==2
# Connected graph; excludes hidden study geometry.
adj={i:set() for i in range(len(vertices))}
for a,b in edges:
    adj[a].add(b);adj[b].add(a)
seen={0};pending=[0]
while pending:
    for v in adj[pending.pop()]-seen:
        seen.add(v);pending.append(v)
assert len(seen)==len(vertices)
# Detect asymmetric edits; compare counts with original mirrored counterpart.
saved=vertices[0]
vertices[0]=(saved[0]+.001,saved[1],saved[2])
assert max(min(math.dist(mirror(p),q) for q in vertices) for p in vertices)>.0001
vertices[0]=saved
# All visible mesh and curve geometry, including the untouched Phase2 face.
visible_points=list(vertices)
source_mesh_points=[]
for o in scene.objects:
    if not o.get('phase3_preserved_phase2'):continue
    if o.type=='MESH':
        points=[tuple(o.matrix_world@v.co) for v in o.data.vertices]
        visible_points.extend(points)
        source_mesh_points.extend(points)
    elif o.type=='CURVE':
        visible_points.extend(tuple(o.matrix_world@Vector(p.co[:3])) for s in o.data.splines for p in s.points)
full_error=max(min(math.dist(mirror(p),q) for q in visible_points) for p in visible_points)
assert full_error<1e-7
attachment_error=max(min(math.dist(p,q) for q in source_mesh_points) for p in vertices[:len(config()['arch'])])
assert attachment_error<1e-7
head=bpy.data.objects['Study_Head_Envelope_UNMEASURED']
assert head.hide_render and head.display_type=='WIRE'
head_points=[tuple(head.matrix_world@v.co) for v in head.data.vertices]
# Finite, coarse surface distance study. This is NOT a containment or clearance guarantee.
all_verts=[];all_faces=[]
for o in scene.objects:
    if o.type!='MESH' or o==head:continue
    offset=len(all_verts)
    all_verts.extend(tuple(o.matrix_world@v.co) for v in o.data.vertices)
    all_faces.extend(tuple(offset+i for i in f.vertices) for f in o.data.polygons)
tree=BVHTree.FromPolygons(all_verts,all_faces)
distances=[tree.find_nearest(Vector(p))[3]*meters_per_unit()*1000 for p in head_points]
bounds={axis:[min(v[i] for v in all_verts)*meters_per_unit()*1000,max(v[i] for v in all_verts)*meters_per_unit()*1000]
        for i,axis in enumerate(('x','y','z'))}
report={
    'phase2_objects_unchanged':len(expected),
    'phase2_source_sha256':hashlib.sha256((ROOT/config()['source_blend']).read_bytes()).hexdigest(),
    'axis_world_x':0,'max_exterior_reflection_error_units':max(errors),'tolerance_units':1e-7,
    'all_visible_geometry_points':len(visible_points),'max_full_head_reflection_error_units':full_error,
    'max_front_attachment_error_units':attachment_error,
    'exterior_vertices':len(vertices),'exterior_faces':len(obj.data.polygons),
    'exterior_boundary_edges':sum(n==1 for n in edges.values()),'connected_exterior':True,
    'asymmetric_edit_negative_control':'detected',
    'rear_max_y_units':max(v[1] for v in vertices),
    'provisional_scale_meters_per_unit':meters_per_unit(),
    'surface_mesh_bounds_mm':bounds,
    'head_study_ellipse_circumference_mm':head_ellipse_circumference_mm(),
    'head_sample_count':len(head_points),
    'head_sample_nearest_surface_distance_min_mm':min(distances),
    'head_study_warning':'Unsigned sampled distance only; no wall thickness, containment, continuous collision or fit validation. Head proportions and placement unmeasured.',
    'manufacturing_ready':False}
assert report['phase2_objects_unchanged']>20
target.with_name('validation.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS',json.dumps(report))

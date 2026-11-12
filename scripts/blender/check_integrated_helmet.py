"""Reload: protected geometry, exact face anchors, symmetry and coarse fit caveats."""
import json
import hashlib
import math
import sys
from pathlib import Path
from collections import Counter
import bpy
from mathutils import Vector,Matrix
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from front_geometry import ROOT
from integrated_helmet_geometry import config

c=config();target=Path(bpy.data.filepath)
assert hashlib.sha256((ROOT/c['source_blend']).read_bytes()).hexdigest()==c['source_sha256']
trial=bpy.data.scenes['Integrated_Helmet_Trial']
baseline=bpy.data.scenes['After_Face3D']
body=bpy.data.objects['Continuous_Helmet_Envelope']

def snapshot(obj):
    assert not obj.parent and not obj.constraints
    data={'type':obj.type,'location':list(obj.location),'rotation':list(obj.rotation_euler),
          'rotation_mode':obj.rotation_mode,'scale':list(obj.scale)}
    if obj.type=='MESH':
        data.update(vertices=[list(v.co) for v in obj.data.vertices],faces=[list(p.vertices) for p in obj.data.polygons])
    if obj.type=='CURVE':
        data.update(bevel=obj.data.bevel_depth,points=[[list(p.co) for p in s.points] for s in obj.data.splines])
    if obj.type=='CAMERA':data.update(projection=obj.data.type,ortho_scale=obj.data.ortho_scale)
    if hasattr(obj.data,'materials'):
        data['materials']=[(m.name,list(m.diffuse_color)) for m in obj.data.materials]
    return data

actual={name:{o.name:snapshot(o) for o in bpy.data.scenes[name].objects if not o.name.startswith('HelmetReview_')}
        for name in ('Before_Phase3','After_Face3D')}
protected={o['trial_source_object']:snapshot(o) for o in trial.objects if 'trial_source_object' in o}
# Anchor positions come from the stored facial meshes rather than the generator.
positions=[
('FacetedJaw_L',2),('FacetedJaw_L',3),('FacetedJaw_L',0),
('FacetedCheek_L',5),('FacetedCheek_L',6),('FacetedCheek_L',0),
('Preserved_ForeheadLeftUpper',1),('FacetedCheek_R',0),('FacetedCheek_R',6),
('FacetedCheek_R',5),('FacetedJaw_R',0),('FacetedJaw_R',3),('FacetedJaw_R',2)]
error=max(math.dist(body.data.vertices[i*c['edge_subdivisions']].co,baseline.objects[name].data.vertices[v].co)
          for i,(name,v) in enumerate(positions))
assert error<1e-7
bpy.ops.wm.open_mainfile(filepath=str(ROOT/c['source_blend']))
expected={name:{o.name:snapshot(o) for o in bpy.data.scenes[name].objects} for name in actual}
assert actual==expected,'Original comparison scenes changed'
assert protected==expected['After_Face3D'],'Protected facial/legacy objects changed'
bpy.ops.wm.open_mainfile(filepath=str(target))
trial=bpy.data.scenes['Integrated_Helmet_Trial'];baseline=bpy.data.scenes['After_Face3D']
body=bpy.data.objects['Continuous_Helmet_Envelope']
assert all(o.hide_render for o in trial.objects if o.get('source_object_name')=='FullHead_Exterior_Surface')
vertices=[tuple(v.co) for v in body.data.vertices]
tree=KDTree(len(vertices))
for i,p in enumerate(vertices):tree.insert(p,i)
tree.balance()
mirror=lambda p:(-p[0],p[1],p[2])
max_error=max(tree.find(mirror(p))[2] for p in vertices)
assert max_error<1e-7
key=lambda p:tuple(round(x,7) for x in p)
faces=Counter(tuple(sorted(key(vertices[i]) for i in f.vertices)) for f in body.data.polygons)
mirrored=Counter(tuple(sorted(key(mirror(vertices[i])) for i in f.vertices)) for f in body.data.polygons)
assert faces==mirrored
# Negative control exercises the reloaded data instead of the construction helper.
point=body.data.vertices[0];saved=point.co.copy();point.co.x+=.001
try:
    assert tree.find((-point.co.x,point.co.y,point.co.z))[2]>.0001
finally:point.co=saved
edges=Counter(tuple(sorted((a,b))) for f in body.data.polygons for a,b in zip(list(f.vertices),list(f.vertices)[1:]+list(f.vertices)[:1]))
assert max(edges.values())<=2
adj={i:set() for i in range(len(vertices))}
for a,b in edges:adj[a].add(b);adj[b].add(a)
seen={0};todo=[0]
while todo:
    for v in adj[todo.pop()]-seen:seen.add(v);todo.append(v)
assert len(seen)==len(vertices)
visible=[]
for obj in trial.objects:
    if obj.hide_render or obj.type not in ('MESH','CURVE'):continue
    if obj.type=='MESH':visible.extend(tuple(v.co) for v in obj.data.vertices)
    else:visible.extend(tuple(p.co[:3]) for s in obj.data.splines for p in s.points)
kd=KDTree(len(visible))
for i,p in enumerate(visible):kd.insert(p,i)
kd.balance()
visible_error=max(kd.find(mirror(p))[2] for p in visible)
assert visible_error<1e-7
# Preserve source lighting and cameras for matched before/trial views.
for view,old in [(v,'MatchedAfter_'+v) for v in ('front','left','right','oblique','rear')]+[
        ('oblique-left','HelmetReview_oblique-left'),('top','HelmetReview_top')]:
    assert snapshot(trial.objects['TrialReview_'+view])==snapshot(baseline.objects[old])
body_tree=BVHTree.FromPolygons(vertices,[tuple(f.vertices) for f in body.data.polygons])
contacts=[]
for obj in trial.objects:
    if obj.hide_render or obj.type!='MESH' or not obj.get('category'):continue
    mesh_tree=BVHTree.FromPolygons([tuple(v.co) for v in obj.data.vertices],[tuple(f.vertices) for f in obj.data.polygons])
    hits=body_tree.overlap(mesh_tree)
    if hits:contacts.append({'part':obj.get('trial_source_object',obj.name),'candidate_triangle_pairs':len(hits)})
scale=trial.unit_settings.scale_length*1000
head=next(o for o in trial.objects if o.get('source_object_name')=='Study_Head_Envelope_UNMEASURED')
transform=Matrix.LocRotScale(head.location,head.rotation_euler.to_quaternion(),head.scale)
head_points=[transform@v.co for v in head.data.vertices]
head_rear=max(p.y for p in head_points)
rear_excess=max(0,head_rear-max(p[1] for p in vertices))*scale
bounds={a:[min(p[i] for p in vertices)*scale,max(p[i] for p in vertices)*scale]
        for i,a in enumerate(('x','y','z'))}
report={
 'source_sha256':c['source_sha256'],'protected_previous_scenes':list(expected),
 'protected_after_objects':len(protected),'matched_camera_pairs':7,
 'helmet_vertices':len(vertices),'helmet_faces':len(body.data.polygons),
 'front_anchors':13,'max_face_anchor_distance_units':error,
 'max_helmet_mirror_distance_units':max_error,'visible_geometry_points':len(visible),
 'max_visible_mirror_distance_units':visible_error,'tolerance_units':1e-7,
 'mirror_negative_control':'detected','connected_helmet_surface':True,
 'open_boundary_edges':sum(n==1 for n in edges.values()),'helmet_bounds_provisional_mm':bounds,
 'rear_max_y_vertex_count':sum(abs(p[1]-max(v[1] for v in vertices))<1e-7 for p in vertices),
 'helmet_to_face_surface_contact_candidates':contacts,
 'old_unmeasured_head_guide_rear_excess_mm':rear_excess,
 'head_guide_warning':'Original unmeasured guide is preserved, not resized to fit. Extent test only, not continuous collision or anatomical fitting.',
 'limitations':'Coincident front boundary and appearance return faces only; source parts unmodified. Open underside, zero thickness, unjoined meshes. BVH surface candidates are not signed collision or manufacturing analysis.',
 'manufacturing_ready':False}
target.with_name('validation.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS',json.dumps({k:v for k,v in report.items() if k!='helmet_to_face_surface_contact_candidates'}))

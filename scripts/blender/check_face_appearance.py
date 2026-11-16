"""Assertions and conservative intersection diagnostics on the reloaded prototype."""
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from face_appearance_geometry import config
from front_geometry import ROOT

cfg=config()
target=Path(bpy.data.filepath)
before=bpy.data.scenes['Before_Phase3']
after=bpy.data.scenes['After_Face3D']
parts=bpy.data.collections['Face3D_Appearance_Prototypes']
assert hashlib.sha256((ROOT/cfg['source_blend']).read_bytes()).hexdigest()==cfg['source_sha256']

def snapshot(obj):
    assert obj.parent is None and not obj.constraints
    # Inactive-scene matrix_world caches may be identity after reload. Compare stored
    # transform channels directly (all source objects are unparented/unconstrained).
    d={'type':obj.type,'location':list(obj.location),'rotation_mode':obj.rotation_mode,
       'rotation_euler':list(obj.rotation_euler),'rotation_quaternion':list(obj.rotation_quaternion),
       'scale':list(obj.scale)}
    if obj.type=='MESH':
        d.update(vertices=[list(v.co) for v in obj.data.vertices],faces=[list(f.vertices) for f in obj.data.polygons])
    if obj.type=='CURVE':
        d.update(bevel=obj.data.bevel_depth,resolution=obj.data.bevel_resolution,
                 splines=[{'points':[list(p.co) for p in s.points],'cyclic':s.use_cyclic_u} for s in obj.data.splines])
    if obj.type=='CAMERA':d.update(projection=obj.data.type,ortho_scale=obj.data.ortho_scale)
    if hasattr(obj.data,'materials'):
        d['materials']=[{'diffuse':list(m.diffuse_color),'nodes':[
            {'type':n.type,'inputs':{i.name:list(i.default_value) if hasattr(i.default_value,'__len__') else i.default_value
                                   for i in n.inputs if hasattr(i,'default_value') and isinstance(i.default_value,(int,float)) or
                                   hasattr(i,'default_value') and type(i.default_value).__name__ in ('bpy_prop_array','Vector','Color')}}
            for n in m.node_tree.nodes]} for m in obj.data.materials]
    return d

# Compare independently against source file, rather than trusting a saved checksum of a modified scene.
bpy.context.window.scene=before
bpy.context.view_layer.update()
actual={o.name:snapshot(o) for o in before.objects if o.name!='Matched_Left'}
bpy.context.window.scene=after
bpy.context.view_layer.update()
preserved={o['source_object_name']:snapshot(o) for o in after.objects if 'source_object_name' in o}
bpy.ops.wm.open_mainfile(filepath=str(ROOT/cfg['source_blend']))
bpy.context.view_layer.update()
expected={o.name:snapshot(o) for o in bpy.context.scene.objects}
if actual!=expected:
    print('BEFORE EXTRA',sorted(actual.keys()-expected.keys()),'MISSING',sorted(expected.keys()-actual.keys()))
    print('BEFORE DIFFERENCES',[(n,[k for k in expected[n] if actual[n].get(k)!=expected[n][k]]) for n in actual.keys()&expected.keys() if actual[n]!=expected[n]])
assert actual==expected,'Before geometry/material/camera differs from source'
assert preserved==expected,'Preserved After objects differ from source'
bpy.ops.wm.open_mainfile(filepath=str(target))
before=bpy.data.scenes['Before_Phase3'];after=bpy.data.scenes['After_Face3D']
parts=bpy.data.collections['Face3D_Appearance_Prototypes']
bpy.context.window.scene=after
bpy.context.view_layer.update()

for view,source_camera in [('front','FrontOrthographic_UNCALIBRATED'),('left','Matched_Left'),
                           ('right','Phase3_side'),('oblique','Phase3_oblique'),('rear','Phase3_rear')]:
    assert snapshot(after.objects['MatchedAfter_'+view])==snapshot(before.objects[source_camera]),'Mismatched view camera '+view

def symmetry():
    errors=[]
    for obj in parts.objects:
        if obj['side']!='L':continue
        other=parts.objects[obj.name[:-1]+'R']
        assert len(obj.data.vertices)==len(other.data.vertices)
        for a,b in zip(obj.data.vertices,other.data.vertices):
            p=obj.matrix_world@a.co;q=other.matrix_world@b.co
            errors.append(math.dist((-p.x,p.y,p.z),q))
        keys=lambda o:Counter(tuple(sorted(f.vertices)) for f in o.data.polygons)
        assert keys(obj)==keys(other),'Asymmetric face connectivity'
    assert max(errors)<1e-7,('Asymmetric prototypes',max(errors))
    return max(errors),len(errors)*2

maximum,count=symmetry()
obj=parts.objects['EyeOuterRing_R']
v=obj.data.vertices[0];original=v.co.copy()
v.co.x+=.001
try:
    try:symmetry()
    except AssertionError:negative=True
    else:raise RuntimeError('Checker accepted asymmetric edit')
finally:v.co=original
symmetry()
assert sum(o['category']=='spike' for o in parts.objects)==6
assert sum(o.name.startswith('EyeInnerSegment') for o in parts.objects)==2*cfg['eye']['segments']
# Projection invariants are taken from stored old guide vertices, independently of generator math.
projection={}
for side,source in [('L','image-left'),('R','image-right')]:
    old=before.objects['EyeGuide_'+source].data.splines[0].points
    new=parts.objects['EyeOuterRing_'+side].data.vertices[:96]
    error=max(math.hypot(a.co.x-b.co.x,a.co.z-b.co.z) for a,b in zip(old,new))
    assert error<1e-7
    projection['eye_'+side]=error
    for level in ('upper','middle','lower'):
        old=before.objects['SpikeGuide_'+source+'-'+level].data.splines[0].points
        new=parts.objects['Spike_'+level+'_'+side].data.vertices[:3]
        error=max(math.hypot(a.co.x-b.co.x,a.co.z-b.co.z) for a,b in zip(old,new))
        assert error<1e-7
        projection['spike_'+side+'_'+level]=error

for side,source in [('L','Left'),('R','Right')]:
    frame=parts.objects['MouthFrame_'+side].data.vertices
    seam=before.objects['Mouth'+source+'Seam'].data.vertices
    triangle=before.objects['Mouth'+source+'Placeholder'].data.vertices
    anchors=[(0,seam[0]),(1,seam[1]),(8,triangle[2]),(9,triangle[0])]
    error=max(math.hypot(frame[i].co.x-v.co.x,frame[i].co.z-v.co.z) for i,v in anchors)
    assert error<1e-7
    projection['mouth_frame_'+side]=error

# All visible old geometry also participates; no physical light/eye electronics created.
visible=[]
for o in after.objects:
    if o.hide_render or o.type not in ('MESH','CURVE'):continue
    if o.type=='MESH':visible.extend(tuple(o.matrix_world@v.co) for v in o.data.vertices)
    else:visible.extend(tuple(o.matrix_world@Vector(p.co[:3])) for s in o.data.splines for p in s.points)
tree=KDTree(len(visible))
for i,p in enumerate(visible):tree.insert(p,i)
tree.balance()
full_error=max(tree.find((-p[0],p[1],p[2]))[2] for p in visible)
assert full_error<1e-7
for o in parts.objects:
    assert o.type=='MESH'
    assert all(n.type!='TEX_IMAGE' for m in o.data.materials for n in m.node_tree.nodes)
    assert all(n.type!='EMISSION' for m in o.data.materials for n in m.node_tree.nodes)
    for m in o.data.materials:
        for node in m.node_tree.nodes:
            if node.type=='BSDF_PRINCIPLED':assert node.inputs['Emission Strength'].default_value==0
    assert max(v.co.y for v in o.data.vertices)>min(v.co.y for v in o.data.vertices)

# Surface-overlap candidates. Open original shells and intentional contact mean these are
# not signed volumetric collisions or a manufacturing clearance check.
def bvh(o):
    vertices=[tuple(o.matrix_world@v.co) for v in o.data.vertices]
    return BVHTree.FromPolygons(vertices,[tuple(f.vertices) for f in o.data.polygons])
trees={o.name:bvh(o) for o in parts.objects}
overlaps=[]
items=list(parts.objects)
for i,a in enumerate(items):
    for b in items[i+1:]:
        hits=trees[a.name].overlap(trees[b.name])
        if hits:
            overlaps.append({'a':a.name,'b':b.name,'candidate_triangle_pairs':len(hits)})
surfaces=[o for o in after.objects if o.type=='MESH' and 'source_object_name' in o and
          not o['source_object_name'].startswith(('EyePlaceholder','Study_'))]
base_verts=[];base_faces=[]
for o in surfaces:
    offset=len(base_verts)
    base_verts.extend(tuple(o.matrix_world@v.co) for v in o.data.vertices)
    base_faces.extend(tuple(offset+i for i in f.vertices) for f in o.data.polygons)
baseline_tree=BVHTree.FromPolygons(base_verts,base_faces)
attachment=[]
for part in parts.objects:
    if part['side']!='L' or not (part.name.startswith('EyeHousing') or part['category']=='spike'):continue
    candidates=[]
    for base in surfaces:
        hits=trees[part.name].overlap(bvh(base))
        if hits:candidates.append({'baseline':base['source_object_name'],'triangle_pairs':len(hits)})
    distances=[baseline_tree.find_nearest(part.matrix_world@v.co)[3] for v in part.data.vertices]
    attachment.append({'part':part.name,'intersecting_baseline_surfaces':candidates,
                       'vertex_min_distance_to_baseline_units':min(distances),
                       'back_vertex_distance_to_baseline_units':distances[3] if part['category']=='spike' else None,
                       'warning':'Contact candidates only; a missing intersection may indicate a floating part'})
report={
 'baseline_objects_preserved':len(expected),'matched_camera_pairs':5,'new_mesh_objects':len(parts.objects),
 'prototype_vertices_checked':count,'prototype_max_mirror_error':maximum,
 'all_visible_points':len(visible),'all_visible_max_mirror_error':full_error,
 'tolerance_units':1e-7,'asymmetric_edit_negative_control':'detected',
 'projected_guide_xz_errors':projection,'spikes':6,'inner_ring_segments_each':cfg['eye']['segments'],
 'new_materials_emission':False,'new_source_image_textures':False,
 'new_part_surface_overlap_candidates':overlaps,
 'baseline_attachment_candidates':attachment,
 'diagnostic_limit':'BVH triangle surface tests include coplanar/edge contacts; not robust signed collisions, self-intersection or manufacturability validation',
 'manufacturing_ready':False}
target.with_name('validation.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS',json.dumps({k:v for k,v in report.items() if k not in ('new_part_surface_overlap_candidates','baseline_attachment_candidates')}))

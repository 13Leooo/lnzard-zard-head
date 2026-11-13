"""Reloaded scene checks, protected source comparison, and bounded surface contacts."""
import hashlib
import json
import math
import sys
from pathlib import Path
from collections import Counter
import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from front_geometry import ROOT

c=json.loads((ROOT/'design/surface-refinement.json').read_text())
target=Path(bpy.data.filepath)
assert hashlib.sha256((ROOT/c['source_blend']).read_bytes()).hexdigest()==c['source_sha256']


def material_snapshot(material):
    nodes=[]
    if material.use_nodes:
        for node in material.node_tree.nodes:
            inputs={}
            for socket in node.inputs:
                value=getattr(socket,'default_value',None)
                if isinstance(value,(int,float,bool,str)):
                    inputs[socket.name]=value
                elif hasattr(value,'__iter__'):
                    inputs[socket.name]=list(value)
            nodes.append((node.name,inputs))
    return {'name':material.name,'color':list(material.diffuse_color),'nodes':nodes}


def snapshot(o):
    assert not o.parent and not o.constraints
    d={'type':o.type,'location':list(o.location),'rotation':list(o.rotation_euler),'scale':list(o.scale),'rotation_mode':o.rotation_mode,'hidden':[o.hide_render,o.hide_viewport]}
    if o.type=='MESH':
        d.update(vertices=[list(v.co) for v in o.data.vertices],faces=[list(p.vertices) for p in o.data.polygons],smooth=[p.use_smooth for p in o.data.polygons])
    elif o.type=='CURVE':
        d.update(bevel=o.data.bevel_depth,points=[[list(p.co) for p in s.points] for s in o.data.splines])
    elif o.type=='CAMERA':
        d.update(projection=o.data.type,ortho=o.data.ortho_scale,lens=o.data.lens)
    if hasattr(o.data,'materials'):
        d['materials']=[material_snapshot(m) for m in o.data.materials]
    return d

old_names=('Before_Phase3','After_Face3D','Integrated_Helmet_Trial')
actual={name:{o.name:snapshot(o) for o in bpy.data.scenes[name].objects} for name in old_names}
bpy.ops.wm.open_mainfile(filepath=str(ROOT/c['source_blend']))
expected={name:{o.name:snapshot(o) for o in bpy.data.scenes[name].objects} for name in old_names}

for sn in old_names:
    for on in expected[sn]:
        if actual[sn].get(on)!=expected[sn][on]:
            print('DIFF',sn,on,[k for k in expected[sn][on] if expected[sn][on][k]!=actual[sn].get(on,{}).get(k)])
assert actual==expected,'Protected scene data changed'
bpy.ops.wm.open_mainfile(filepath=str(target))
after=bpy.data.scenes['Surface_After'];before=bpy.data.scenes['Surface_Before']
bpy.context.window.scene=after
bpy.context.view_layer.update()
modified={o['surface_source_object']:o for o in after.objects if o.get('surface_modified')}
assert len(modified)==11
preserved=0
for o in after.objects:
    name=o.get('surface_source_object')
    if name not in modified:
        assert snapshot(o)==expected['Integrated_Helmet_Trial'][name],name
        preserved+=1
for o in before.objects:
    assert snapshot(o)==expected['Integrated_Helmet_Trial'][o['surface_source_object']]
body=modified['Continuous_Helmet_Envelope']
verts=[tuple(v.co) for v in body.data.vertices]
old=expected['Integrated_Helmet_Trial']['Continuous_Helmet_Envelope']['vertices']
n=int(body['front_ring_points'])
displacements=[math.dist(a,b) for a,b in zip(verts,old)]
assert max(displacements)<=c['front_band_max_displacement_units']+1e-7
assert all(d==0 for i,d in enumerate(displacements) if i//n not in c['front_band_rows'])
assert all(math.dist(a,b)==0 for a,b in zip(verts[:n],old[:n]))
for name,o in modified.items():
    if o.get('category') in ('cheek','jaw'):
        src=expected['Integrated_Helmet_Trial'][name]
        assert [list(v.co) for v in o.data.vertices]==src['vertices'][:len(src['vertices'])//2]
        assert all(len(p.vertices)==3 for p in o.data.polygons)
    if o.get('category')=='spike':
        front=expected['Integrated_Helmet_Trial'][name]['vertices'][:3]
        assert [list(v.co) for v in o.data.vertices[:3]]==front,name
        assert any(set(poly.vertices)=={0,1,2} for poly in o.data.polygons),name


def geometry(scene):
    bpy.context.window.scene=scene
    bpy.context.view_layer.update()
    pts=[];faces=[]
    for o in scene.objects:
        if o.hide_render or o.type not in ('MESH','CURVE'): continue
        if o.type=='MESH':
            off=len(pts);pts.extend(tuple(o.matrix_world@v.co) for v in o.data.vertices)
            faces.extend(tuple(off+i for i in p.vertices) for p in o.data.polygons)
        else:pts.extend(tuple(o.matrix_world@Vector(p.co[:3])) for s in o.data.splines for p in s.points)
    return pts,faces

pts,faces=geometry(after)
kd=KDTree(len(pts))
for i,p in enumerate(pts): kd.insert(p,i)
kd.balance()
mirror=lambda p:(-p[0],p[1],p[2])
error=max(kd.find(mirror(p))[2] for p in pts)
assert error<1e-7
key=lambda p:tuple(round(x,7) for x in p)
assert Counter(tuple(sorted(key(pts[i]) for i in f)) for f in faces)==Counter(tuple(sorted(key(mirror(pts[i])) for i in f)) for f in faces)
# Negative control: an asymmetric perturbation must fail the point-distance test.
p=next(p for p in pts if p[0]<-.2)
assert kd.find((-p[0]+.001,p[1],p[2]))[2]>1e-7
for view in ('front','left','right','oblique','oblique-left','rear','top'):
    a=before.objects['SurfaceBefore_TrialReview_'+view]; b=after.objects['SurfaceAfter_TrialReview_'+view]
    assert snapshot(a)==snapshot(b)


def shell_contacts(scene, shell):
    bpy.context.window.scene=scene
    bpy.context.view_layer.update()
    vertices=[o for o in (shell.matrix_world@v.co for v in shell.data.vertices)]
    tree=BVHTree.FromPolygons(vertices,[tuple(p.vertices) for p in shell.data.polygons])
    result=[]
    for o in scene.objects:
        if o.hide_render or o.type!='MESH' or o.get('category') not in ('spike','cheek','jaw'): continue
        mesh=o.data;mesh.calc_loop_triangles()
        world=[o.matrix_world@v.co for v in mesh.vertices]
        part_tree=BVHTree.FromPolygons(world,[tuple(p.vertices) for p in mesh.polygons])
        penetration=[]
        # Barycentric samples on actual triangles. Frontal depth overlap is a
        # directional surface diagnostic, not a global inside/outside claim.
        for tri in mesh.loop_triangles:
            a,b,d=[world[i] for i in tri.vertices]
            for i in range(9):
                for j in range(9-i):
                    p=a*(i/8)+b*(j/8)+d*((8-i-j)/8)
                    # Frontal depth query avoids extrapolating an open rim's
                    # normal across the empty face opening.
                    hit,normal,idx,distance=tree.ray_cast(Vector((p.x,-1,p.z)),Vector((0,1,0)))
                    if hit is not None and abs(normal.y)>.05:
                        penetration.append(max(0,p.y-hit.y))
        entry={'part':o.get('surface_source_object',o.name),'category':o['category'],'candidate_triangle_pairs':len(tree.overlap(part_tree)),
               'triangle_surface_samples':len(penetration),'max_sampled_frontal_depth_overlap_units':max(penetration,default=0)}
        if o.get('category')=='spike':
            old_front=expected['Integrated_Helmet_Trial'][o.get('surface_source_object',o.name)]['vertices'][:3]
            ids=[i for i,p in enumerate(world) if not any(math.dist(p,q)<1e-7 for q in old_front)]
            entry['root_vertex_surface_distances_units']=[tree.find_nearest(world[i])[3] for i in ids]
        result.append(entry)
    return result

contacts_before=shell_contacts(before,before.objects['SurfaceBefore_Continuous_Helmet_Envelope'])
contacts_after=shell_contacts(after,body)
root_max=max(d for e in contacts_after if e['category']=='spike' for d in e['root_vertex_surface_distances_units'])
assert root_max<1e-6
report={'baseline_commit':c['baseline_commit'],'source_sha256':c['source_sha256'],
 'protected_previous_scenes':list(old_names),'preserved_after_objects':preserved,'modified_objects':sorted(modified),
 'front_panel_vertices_exact':True,'front_panels_left_tessellation_retained_right_reflected':True,'spike_front_triangles_exact':True,'unchanged_front_rim_vertices':n,
 'max_shell_displacement_units':max(displacements),'fixed_crown_rear_outside_front_band':True,
 'visible_world_points':len(pts),'max_world_mirror_distance_units':error,'mirror_face_connectivity':True,
 'symmetry_tolerance_units':1e-7,'negative_control':'detected','matched_camera_pairs':7,
 'max_spike_root_surface_distance_units':root_max,'contacts_before':contacts_before,'contacts_after':contacts_after,
 'limitations':'Concealed rear spike apex replaced with an open shell-seated root. BVH pairs include intended contact. Frontal ray samples measure depth behind the first shell hit, excluding grazing normals; not continuous or solid collision proof. Straight seam edges can cut across the curved shell locally. Open zero-thickness appearance surfaces; no manufacturing joints or fit approval.',
 'manufacturing_ready':False}
(target.parent/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS: protected scenes, exact front design, bounded local fairing, mirrored topology, seated roots')
print('MAX sampled frontal depth overlaps',[(e['part'],e['max_sampled_frontal_depth_overlap_units']) for e in contacts_after])

"""Reloaded side/front reconstruction checks with retained posterior data and eye visibility."""
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path
import bpy
from mathutils import Vector, Matrix
from mathutils.kdtree import KDTree
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).resolve().parent))
from front_geometry import ROOT
from side_oblique_geometry import config

c=config();target=Path(bpy.data.filepath);meta=json.loads((target.parent/'build-report.json').read_text())
assert hashlib.sha256((ROOT/c['source_blend']).read_bytes()).hexdigest()==c['source_sha256']


def material(m):
    nodes=[]
    if m.use_nodes:
        for n in m.node_tree.nodes:
            inputs={}
            for s in n.inputs:
                v=getattr(s,'default_value',None)
                if isinstance(v,(int,float,bool,str)):inputs[s.name]=v
                elif hasattr(v,'__iter__'):inputs[s.name]=list(v)
            nodes.append((n.name,inputs))
    return {'name':m.name,'nodes':nodes,'color':list(m.diffuse_color)}


def snap(o):
    assert not o.parent and not o.constraints
    d={'type':o.type,'location':list(o.location),'rotation':list(o.rotation_euler),'scale':list(o.scale),'rotation_mode':o.rotation_mode,'hidden':[o.hide_render,o.hide_viewport]}
    if o.type=='MESH':d.update(vertices=[list(v.co) for v in o.data.vertices],faces=[list(p.vertices) for p in o.data.polygons],smooth=[p.use_smooth for p in o.data.polygons])
    elif o.type=='CURVE':d.update(bevel=o.data.bevel_depth,resolution=o.data.bevel_resolution,splines=[{'points':[list(p.co) for p in s.points],'cyclic':s.use_cyclic_u} for s in o.data.splines])
    elif o.type=='CAMERA':d.update(projection=o.data.type,ortho=o.data.ortho_scale,lens=o.data.lens,sensor=o.data.sensor_width)
    elif o.type=='LIGHT':d.update(energy=o.data.energy,color=list(o.data.color))
    if hasattr(o.data,'materials'):d['materials']=[material(m) for m in o.data.materials]
    return d


def scene_snap(s):
    return {'objects':{o.name:snap(o) for o in s.objects},'camera':s.camera.name,'render':[s.render.engine,s.render.resolution_x,s.render.resolution_y,s.cycles.samples,s.cycles.use_denoising]}

names=('Before_Phase3','After_Face3D','Integrated_Helmet_Trial','Surface_Before','Surface_After','Reconstruction_Before','MultiReference_Face_Trial')
actual={n:scene_snap(bpy.data.scenes[n]) for n in names}
bpy.ops.wm.open_mainfile(filepath=str(ROOT/c['source_blend']))
expected={n:scene_snap(bpy.data.scenes[n]) for n in names}
assert actual==expected,'A protected source scene changed'
source=expected['MultiReference_Face_Trial']['objects']
bpy.ops.wm.open_mainfile(filepath=str(target));before=bpy.data.scenes['SideOblique_Before'];after=bpy.data.scenes['SideOblique_Trial']
bpy.context.window.scene=after;bpy.context.view_layer.update()
inherited={o['side_source_object']:o for o in after.objects if 'side_source_object' in o}
for o in before.objects:
    if 'side_source_object' in o:assert snap(o)==source[o['side_source_object']]
changed=[];preserved=0;max_xz=0
for key,obj in inherited.items():
    value=snap(obj);prior=source[key]
    if obj.get('side_replaced'):value['hidden']=prior['hidden']
    if obj.get('side_modified'):
        if obj.type=='CURVE':
            for spline,old_spline in zip(value['splines'],prior['splines']):
                assert len(spline['points'])==len(old_spline['points'])
                assert all(a[0]==b[0] and a[2]==b[2] for a,b in zip(spline['points'],old_spline['points']))
            value['splines']=prior['splines'];assert value==prior,key;changed.append(key)
            continue
        assert value['faces']==prior['faces'],key
        assert len(value['vertices'])==len(prior['vertices'])
        if obj.get('category')!='spike':
            error=max(math.hypot(a[0]-b[0],a[2]-b[2]) for a,b in zip(value['vertices'],prior['vertices']))
            assert error==0;max_xz=max(max_xz,error)
        else:assert value['vertices'][:3]==prior['vertices'][:3],key
        value['vertices']=prior['vertices'];assert value==prior,key;changed.append(key)
    else:assert value==prior,key;preserved+=1
body=bpy.data.objects['SideOblique_Integrated_Exterior'];v=[tuple(p.co) for p in body.data.vertices];f=[tuple(p.vertices) for p in body.data.polygons]
oldbody=source['ReconSource_SurfaceAfter_Continuous_Helmet_Envelope']
rear_map={int(i):j for i,j in meta['topology']['rear_vertex_map'].items()}
for i,j in rear_map.items():assert list(v[j])==oldbody['vertices'][i],i
rear_faces=Counter(tuple(sorted(rear_map[i] for i in face)) for face in meta['topology']['preserved_rear_faces'])
actual_faces=Counter(tuple(sorted(face)) for face in f if all(i in set(rear_map.values()) for i in face))
assert actual_faces==rear_faces
edges=Counter(tuple(sorted((a,b))) for face in f for a,b in zip(face,face[1:]+face[:1]));assert max(edges.values())<=2
adj={i:set() for i in range(len(v))}
for a,b in edges:adj[a].add(b);adj[b].add(a)
seen={0};todo=[0]
while todo:
    for i in adj[todo.pop()]-seen:seen.add(i);todo.append(i)
assert len(seen)==len(v)
# The new body's front rim coincides with the inherited facial outer edges.
old_return=source['Recon_TempleAndJawReturn']['vertices'][:49]
assert all(v[i][0]==old_return[i][0] and v[i][2]==old_return[i][2] for i in range(49))
assert abs(v[16][1]-(-c['temple_front_depth']+c['upper_face_rake_per_z']*max(0,v[16][2]-c['upper_face_rake_pivot_z'])))<1e-7
# Direct support checks from retained front-panel edge samples, not the generator.
face_anchors=[('Recon_Jaw_L',2,0),('Recon_Jaw_L',3,4),('Recon_Jaw_L',0,8),('Recon_MouthSeam_L',0,12),('Recon_ForeheadUpper_L',0,20),('Recon_ForeheadUpper_L',1,24)]
errors=[math.dist(inherited[key].data.vertices[index].co,v[rim]) for key,index,rim in face_anchors]
cheek_ids=json.loads((ROOT/c['source_blend']).with_name('build-report.json').read_text())['new_landmark_geometry']['CheekSocket']['landmark_vertex_indices']
errors.append(math.dist(inherited['Recon_CheekSocket_L'].data.vertices[cheek_ids['temple_left']].co,v[16]));assert max(errors)<1e-7
# Check every subdivided rim point against actual inherited facial edges.
left=[inherited[key].data.vertices[index].co.copy() for key,index,rim in face_anchors[:4]]
left.extend([inherited['Recon_CheekSocket_L'].data.vertices[cheek_ids['temple_left']].co.copy(),inherited['Recon_ForeheadUpper_L'].data.vertices[0].co.copy(),inherited['Recon_ForeheadUpper_L'].data.vertices[1].co.copy()])
arch=left+[Vector((-p.x,p.y,p.z)) for p in reversed(left[:-1])]
expected_rim=[a*(1-j/4)+b*(j/4) for a,b in zip(arch,arch[1:]) for j in range(4)]+[arch[-1]]
rim_error=max(math.dist(p,q) for p,q in zip(expected_rim,v[:49]));assert rim_error<1e-7
join_ids=[rear_map[i] for i in sorted(rear_map)[:49]]
assert all(edges[tuple(sorted((a,b)))]==2 for a,b in zip(join_ids,join_ids[1:]))
pts=[];faces=[]
for o in after.objects:
    if o.hide_render or o.type not in ('MESH','CURVE'):continue
    if o.type=='MESH':
        off=len(pts);pts.extend(tuple(o.matrix_world@p.co) for p in o.data.vertices);faces.extend(tuple(off+i for i in p.vertices) for p in o.data.polygons)
    else:pts.extend(tuple(o.matrix_world@Vector(p.co[:3])) for s in o.data.splines for p in s.points)
kd=KDTree(len(pts))
for i,p in enumerate(pts):kd.insert(p,i)
kd.balance();mirror=lambda p:(-p[0],p[1],p[2]);key=lambda p:tuple(round(x,7) for x in p)
maximum=max(kd.find(mirror(p))[2] for p in pts);assert maximum<1e-7
assert Counter(tuple(sorted(key(pts[i]) for i in face)) for face in faces)==Counter(tuple(sorted(key(mirror(pts[i])) for i in face)) for face in faces)
p=next(p for p in pts if p[0]<-.2);assert kd.find((-p[0]+.001,p[1],p[2]))[2]>1e-7


def bvh(obj):return BVHTree.FromPolygons([obj.matrix_world@p.co for p in obj.data.vertices],[tuple(p.vertices) for p in obj.data.polygons])

tree=bvh(body);root_distances=[]
spikes=[o for o in after.objects if not o.hide_render and o.get('category')=='spike'];assert len(spikes)==6
for o in spikes:
    root_distances.extend(tree.find_nearest(o.matrix_world@p.co)[3] for p in o.data.vertices[3:])
assert max(root_distances)<1e-6
self_pairs=[(a,b) for a,b in tree.overlap(tree) if a<b and not set(f[a])&set(f[b])]
assert not self_pairs,('Nonadjacent shell triangle intersections',self_pairs[:12])
contacts=[]
for o in after.objects:
    if o.hide_render or o.type!='MESH' or o==body:continue
    hits=tree.overlap(bvh(o))
    if hits:contacts.append({'part':o.get('side_source_object',o.name),'category':o.get('category',o.get('reconstruction_region')),'candidate_triangle_pairs':len(hits),'candidate_pairs_in_first_sweep_band':sum(all(i<98 for i in f[a]) for a,b in hits),'candidate_pairs_beyond_first_sweep_band':sum(not all(i<98 for i in f[a]) for a,b in hits)})
views=('front','left','right','oblique','oblique-left','rear','top')
for view in views:
    assert snap(before.objects['SideBefore_ReconSource_SurfaceAfter_TrialReview_'+view])==snap(after.objects['SideTrial_ReconSource_SurfaceAfter_TrialReview_'+view])
for view in meta['reference_cameras']['views']:
    assert snap(before.objects['before_Ref_'+view['id']])==snap(after.objects['after_Ref_'+view['id']])


def eye_visibility(scene,role):
    bpy.context.window.scene=scene;bpy.context.view_layer.update()
    objects=[]
    for o in scene.objects:
        if not o.hide_render and o.type=='MESH' and o.get('category')!='eye':objects.append(o)
    vertices=[];polygons=[]
    for o in objects:
        offset=len(vertices);vertices.extend(o.matrix_world@p.co for p in o.data.vertices);polygons.extend(tuple(offset+i for i in p.vertices) for p in o.data.polygons)
    occluders=BVHTree.FromPolygons(vertices,polygons)
    prefix='SideBefore_' if role=='before' else 'SideTrial_'
    ring=scene.objects[prefix+'ReconSource_SurfaceAfter_Trial_EyeOuterRing_R'];n=96
    results={}
    for view in ('front','oblique','right'):
        cam=scene.objects[prefix+'ReconSource_SurfaceAfter_TrialReview_'+view];scene.camera=cam
        direction=cam.rotation_euler.to_quaternion()@Vector((0,0,-1));visible=0
        for i in range(n):
            target=ring.matrix_world@((ring.data.vertices[i].co+ring.data.vertices[n+i].co)/2)
            hit,normal,index,distance=occluders.ray_cast(target-direction*3,direction,3-1e-5)
            if hit is None:visible+=1
        inverse=cam.rotation_euler.to_quaternion().inverted()
        points=[inverse@(ring.matrix_world@p.co-cam.location) for p in ring.data.vertices[:n]]
        area=abs(sum(a.x*b.y-b.x*a.y for a,b in zip(points,points[1:]+points[:1])))/2
        results[view]={'unoccluded_blue_front_samples':visible,'sample_count':n,'orthographic_front_disk_area_camera_plane_units_squared':area}
    cheek=scene.objects[prefix+'Recon_CheekSocket_R'];center=Vector((.22,-1,.153))
    assert bvh(cheek).ray_cast(center,Vector((0,1,0)))[0] is None,'Existing aperture became covered'
    return results

visibility={'before':eye_visibility(before,'before'),'after':eye_visibility(after,'after')}
assert abs(visibility['before']['front']['orthographic_front_disk_area_camera_plane_units_squared']-visibility['after']['front']['orthographic_front_disk_area_camera_plane_units_squared'])<1e-7
assert visibility['after']['right']['unoccluded_blue_front_samples']>visibility['before']['right']['unoccluded_blue_front_samples']
# Compare saved central profile and the inherited socket seam after the rake.
old_top=source['Recon_ForeheadUpper_L']['vertices'][1];new_top=inherited['Recon_ForeheadUpper_L'].data.vertices[1].co
old_nose=source['Recon_Nose_L']['vertices'][2];new_nose=inherited['Recon_Nose_L'].data.vertices[2].co
assert list(new_nose)==old_nose
assert abs((new_top.y-old_top[1])-c['upper_face_rake_per_z']*max(0,new_top.z-c['upper_face_rake_pivot_z']))<1e-7
rake_angles={'before_degrees_from_vertical':math.degrees(math.atan2(abs(old_nose[1]-old_top[1]),abs(old_top[2]-old_nose[2]))),'after_degrees_from_vertical':math.degrees(math.atan2(abs(new_nose.y-new_top.y),abs(new_top.z-new_nose.z))),'note':'Actual model centerline angle, not a measured reference camera or recovered source dimension.'}
assert rake_angles['after_degrees_from_vertical']>rake_angles['before_degrees_from_vertical']
aperture=json.loads((ROOT/c['source_blend']).with_name('build-report.json').read_text())['new_landmark_geometry']['CheekSocket']['aperture_vertex_indices']
socket_error=0
for side in ('L','R'):
    cheek=inherited['Recon_CheekSocket_'+side];well=inherited['Recon_EyeWell_'+side]
    error=max(min(math.dist(cheek.data.vertices[i].co,p.co) for i in aperture) for p in well.data.vertices[:96])
    socket_error=max(socket_error,error)
assert socket_error<1e-7
report={'baseline_commit':c['baseline_commit'],'source_sha256':c['source_sha256'],'protected_original_scenes':list(names),'preserved_inherited_objects':preserved,'modified_inherited_meshes':changed,
        'front_landmark_xz_max_error_units':max_xz,'spike_front_triangles_and_tips_exact':True,'spikes':6,
        'max_visible_mirror_distance_units':maximum,'visible_world_points':len(pts),'mirrored_face_connectivity':True,'mirror_negative_control':'detected','tolerance_units':1e-7,
        'new_exterior_vertices':len(v),'new_exterior_faces':len(f),'connected_exterior_components':1,'boundary_edges':sum(x==1 for x in edges.values()),'nonadjacent_shell_self_intersections':len(self_pairs),
        'preserved_rear_vertices':len(rear_map),'preserved_rear_faces':sum(rear_faces.values()),'rear_threshold_y_units':c['rear_join_y'],'max_preserved_rear_vertex_displacement_units':0,
        'face_to_shell_anchor_max_distance_units':max(errors),'all_49_face_rim_points_max_distance_units':rim_error,'rear_join_edges_all_incidence_two':True,'max_adjusted_root_surface_distance_units':max(root_distances),'socket_rim_to_well_max_distance_units':socket_error,'upper_face_profile_rake':rake_angles,'matched_standard_camera_pairs':7,'matched_reference_camera_pairs':4,
        'body_to_inherited_part_surface_candidates':contacts,'eye_visibility':visibility,
        'limitations':'Uncalibrated appearance surface, open underside, separate inherited facial meshes at coincident edges. Surface BVH includes intentional contact, not volumetric manufacturing clearance. Camera hypotheses and projected-eye visibility are diagnostics, not reference agreement or appearance approval.',
        'manufacturing_ready':False}
# Actual camera matrices and bounds for matched context/detail crops.
view_matrices={};bounds={}
for scene,role,prefix in [(before,'before','SideBefore_'),(after,'after','SideTrial_')]:
    bpy.context.window.scene=scene;bpy.context.view_layer.update();bounds[role]={}
    for view in ('front','oblique','right'):
        cam=scene.objects[prefix+'ReconSource_SurfaceAfter_TrialReview_'+view]
        w,h=(1195,1536) if view=='front' else (960,960)
        camera_world=Matrix.LocRotScale(cam.location,cam.rotation_euler.to_quaternion(),cam.scale)
        projection=cam.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(),x=w,y=h,scale_x=1,scale_y=1)@camera_world.inverted()
        view_matrices[role+'-'+view]=[list(row) for row in camera_world]
        boxes={}
        for region in ('forehead-temple','eye-temple','jaw-return','spike-roots'):
            points=[]
            for obj in scene.objects:
                if obj.hide_render or obj.type!='MESH':continue
                body_part=obj.name.endswith(('Continuous_Helmet_Envelope','TempleAndJawReturn')) or obj==body
                for vert in obj.data.vertices:
                    p=obj.matrix_world@vert.co
                    if p.x<-.00001:continue
                    if region=='forehead-temple':include=(body_part and p.y<.24 and p.z>.23) or 'ForeheadUpper_R' in obj.name
                    elif region=='eye-temple':include=(body_part and p.y<.20 and -.01<p.z<.3) or (obj.get('side')=='R' and (obj.get('category')=='eye' or obj.get('reconstruction_region')=='cheek'))
                    elif region=='jaw-return':include=(body_part and p.y<.24 and p.z<-.005) or (obj.get('side')=='R' and obj.get('reconstruction_region')=='jaw')
                    else:include=obj.get('category')=='spike' and obj.get('side')=='R'
                    if include:
                        clip=projection@p.to_4d();points.append(((clip.x/clip.w+1)*w/2,(1-clip.y/clip.w)*h/2))
            if points:boxes[region]=[max(0,int(min(p[0] for p in points))-20),max(0,int(min(p[1] for p in points))-20),min(w,int(max(p[0] for p in points))+21),min(h,int(max(p[1] for p in points))+21)]
        bounds[role][view]=boxes
camera_report={'hypotheses':meta['reference_cameras'],'standard_pair_world_matrices':view_matrices,'reference_pairs':{}}
for view in meta['reference_cameras']['views']:
    cam=after.objects['after_Ref_'+view['id']]
    matrix=Matrix.LocRotScale(cam.location,cam.rotation_euler.to_quaternion(),cam.scale)
    camera_report['reference_pairs'][view['id']]={'world_matrix':[list(row) for row in matrix],'lens_mm':cam.data.lens,'sensor_width_mm':cam.data.sensor_width,'horizontal_fov_degrees':math.degrees(2*math.atan(cam.data.sensor_width/(2*cam.data.lens))),'resolution':[768,768],'samples':16}
changes=[]
for key in changed:
    obj=inherited[key]
    if obj.type=='MESH':
        prior=source[key]['vertices'];points=[p.co for p in obj.data.vertices]
    else:
        prior=[p for s in source[key]['splines'] for p in s['points']];points=[p.co for s in obj.data.splines for p in s.points]
    deltas=[(j,[v[i]-p[i] for i in range(3)]) for j,(v,p) in enumerate(zip(points,prior))]
    moved=[(i,d) for i,d in deltas if any(abs(x)>1e-9 for x in d)]
    changes.append({'source_object':key,'changed_vertex_count':len(moved),'changed_indices': [i for i,d in moved] if len(moved)<110 else {'first':min(i for i,d in moved),'last':max(i for i,d in moved),'all_in_range':True},'max_abs_displacement_xyz_units':[max(abs(d[i]) for j,d in deltas) for i in range(3)]})
(target.parent/'geometry-changes.json').write_text(json.dumps({'changed_inherited_meshes':changes,'new_shell_parameters':c,'old_shell_vertices':len(oldbody['vertices']),'old_shell_faces':len(oldbody['faces']),'old_return_vertices':len(source['Recon_TempleAndJawReturn']['vertices']),'new_shell_vertices':len(v),'new_shell_faces':len(f),'retained_rear_vertices':len(rear_map),'retained_rear_faces':sum(rear_faces.values()),'note':'New front shell replaces old return and old anterior shell as one connected surface; no one-to-one index map exists for the rebuilt region. Rear map is in build-report.'},indent=2)+'\n')
(target.parent/'camera-validation.json').write_text(json.dumps(camera_report,indent=2)+'\n')
(target.parent/'detail-bounds.json').write_text(json.dumps(bounds,indent=2)+'\n')
(target.parent/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS: retained rear, changed front-shell topology, inherited apertures, front design, symmetry and matched cameras')
print('EYE',visibility,'ROOT',max(root_distances),'CONTACTS',contacts)

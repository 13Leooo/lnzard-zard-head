"""Independent reload checks for reconstructed depth, real eye holes and protected shell."""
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
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).resolve().parent))
from front_geometry import ROOT
from multireference_face_geometry import config

c=config();target=Path(bpy.data.filepath)
assert hashlib.sha256((ROOT/c['source_blend']).read_bytes()).hexdigest()==c['source_sha256']


def material(m):
    nodes=[]
    if m.use_nodes:
        for n in m.node_tree.nodes:
            inputs={}
            for socket in n.inputs:
                value=getattr(socket,'default_value',None)
                if isinstance(value,(int,float,bool,str)):inputs[socket.name]=value
                elif hasattr(value,'__iter__'):inputs[socket.name]=list(value)
            nodes.append((n.name,inputs))
    return {'name':m.name,'color':list(m.diffuse_color),'nodes':nodes}


def snapshot(o):
    assert not o.parent and not o.constraints
    d={'type':o.type,'location':list(o.location),'rotation':list(o.rotation_euler),'scale':list(o.scale),
       'rotation_mode':o.rotation_mode,'hidden':[o.hide_render,o.hide_viewport]}
    if o.type=='MESH':d.update(vertices=[list(v.co) for v in o.data.vertices],faces=[list(p.vertices) for p in o.data.polygons],smooth=[p.use_smooth for p in o.data.polygons])
    elif o.type=='CURVE':d.update(bevel=o.data.bevel_depth,resolution=o.data.bevel_resolution,splines=[{'points':[list(p.co) for p in s.points],'cyclic':s.use_cyclic_u} for s in o.data.splines])
    elif o.type=='CAMERA':d.update(projection=o.data.type,ortho=o.data.ortho_scale,lens=o.data.lens)
    elif o.type=='LIGHT':d.update(energy=o.data.energy,color=list(o.data.color))
    if hasattr(o.data,'materials'):d['materials']=[material(m) for m in o.data.materials]
    return d


def scene_snapshot(scene):
    return {'objects':{o.name:snapshot(o) for o in scene.objects},'camera':scene.camera.name,
            'render':[scene.render.engine,scene.render.resolution_x,scene.render.resolution_y,scene.render.resolution_percentage,scene.cycles.samples,scene.cycles.use_denoising]}

names=('Before_Phase3','After_Face3D','Integrated_Helmet_Trial','Surface_Before','Surface_After')
actual={n:scene_snapshot(bpy.data.scenes[n]) for n in names}
bpy.ops.wm.open_mainfile(filepath=str(ROOT/c['source_blend']))
expected={n:scene_snapshot(bpy.data.scenes[n]) for n in names}
assert actual==expected,'A protected original scene changed'
old=expected['Surface_After']['objects']
bpy.ops.wm.open_mainfile(filepath=str(target))
after=bpy.data.scenes['MultiReference_Face_Trial'];before=bpy.data.scenes['Reconstruction_Before']
bpy.context.window.scene=after;bpy.context.view_layer.update()
clones={o['reconstruction_source']:o for o in after.objects if 'reconstruction_source' in o}
for o in before.objects:assert snapshot(o)==old[o['reconstruction_source']]
protected=0;modified=0;hidden=[];xz_error=0
for name,obj in clones.items():
    snap=snapshot(obj);prior=old[name]
    if obj.get('reconstruction_hidden'):
        hidden.append(name);snap['hidden']=prior['hidden']
    if obj.get('reconstruction_modified'):
        assert obj.get('category') in ('eye','mouth')
        assert snap['faces']==prior['faces']
        assert len(snap['vertices'])==len(prior['vertices'])
        err=max(math.hypot(a[0]-b[0],a[2]-b[2]) for a,b in zip(snap['vertices'],prior['vertices']))
        xz_error=max(xz_error,err);assert err==0
        # Except depth, saved transforms, material and visibility remain identical.
        snap['vertices']=prior['vertices'];assert snap==prior
        modified+=1
    else:
        assert snap==prior,name;protected+=1
shell=clones['SurfaceAfter_Continuous_Helmet_Envelope']
assert snapshot(shell)==old['SurfaceAfter_Continuous_Helmet_Envelope']
spikes=[o for o in after.objects if not o.hide_render and o.get('category')=='spike']
assert len(spikes)==6
for o in spikes:assert snapshot(o)==old[o['reconstruction_source']]
parts=bpy.data.collections['Reconstructed_Face_Depth_Hypothesis']
pts=[];faces=[]
for o in after.objects:
    if o.hide_render or o.type not in ('MESH','CURVE'):continue
    if o.type=='MESH':
        offset=len(pts);pts.extend(tuple(o.matrix_world@v.co) for v in o.data.vertices)
        faces.extend(tuple(offset+i for i in p.vertices) for p in o.data.polygons)
    else:pts.extend(tuple(o.matrix_world@Vector(p.co[:3])) for s in o.data.splines for p in s.points)
kd=KDTree(len(pts))
for i,p in enumerate(pts):kd.insert(p,i)
kd.balance();mirror=lambda p:(-p[0],p[1],p[2])
max_error=max(kd.find(mirror(p))[2] for p in pts);assert max_error<1e-7
key=lambda p:tuple(round(a,7) for a in p)
assert Counter(tuple(sorted(key(pts[i]) for i in f)) for f in faces)==Counter(tuple(sorted(key(mirror(pts[i])) for i in f)) for f in faces)
p=next(p for p in pts if p[0]<-.2);assert kd.find((-p[0]+.001,p[1],p[2]))[2]>1e-7
for view in ('front','left','right','oblique','oblique-left','rear','top'):
    assert snapshot(before.objects['ReconBefore_SurfaceAfter_TrialReview_'+view])==snapshot(after.objects['ReconSource_SurfaceAfter_TrialReview_'+view])


def bvh(obj):return BVHTree.FromPolygons([obj.matrix_world@v.co for v in obj.data.vertices],[tuple(p.vertices) for p in obj.data.polygons])

# A ray through the eye center must MISS the cheek and pass through its real hole.
eye_checks=[]
for side in ('L','R'):
    cheek=parts.objects['Recon_CheekSocket_'+side]
    ring=clones['SurfaceAfter_Trial_EyeOuterRing_'+side]
    eye=clones['SurfaceAfter_Trial_EyeDarkDish_'+side]
    front=ring.data.vertices[:96]
    center=sum((v.co for v in front),Vector())/96
    hole_ray=bvh(cheek).ray_cast(Vector((center.x,-1,center.z)),Vector((0,1,0)))
    assert hole_ray[0] is None,'Eye aperture is covered by cheek geometry'
    # A negative control over the old filled cheek must hit.
    legacy=clones['SurfaceAfter_Trial_FacetedCheek_'+side]
    assert bvh(legacy).ray_cast(Vector((center.x,-1,center.z)),Vector((0,1,0)))[0] is not None
    lip=-cheek.data.vertices[-1].co.y
    lip_depths=[-v.co.y for v in cheek.data.vertices if abs(-v.co.y-c['eye']['opening_depth'])<1e-7]
    assert len(lip_depths)>=96
    front_depth=max(-v.co.y for v in front)
    recess=c['eye']['opening_depth']-front_depth
    assert recess>.01
    eye_checks.append({'side':side,'center_cheek_ray':'miss','old_filled_cheek_negative_control':'hit','eye_front_depth':front_depth,'armor_lip_depth':c['eye']['opening_depth'],'recess_units':recess})
# Compare actual stored mesh X/Z positions to the protected input, not a regenerated trace.
front_errors={};vertex_changes=[]
for region,suffix in [('ForeheadUpper','ForeheadLeftUpper'),('ForeheadLower','ForeheadLeftLower'),('Nose','NoseLeft'),('MouthSeam','MouthLeftSeam'),('Jaw','FacetedJaw_L')]:
    prior=next(v for name,v in old.items() if name.endswith(suffix) and not v['hidden'][0])
    obj=parts.objects['Recon_'+region+'_L']
    err=max(math.hypot(v.co.x-p[0],v.co.z-p[2]) for v,p in zip(obj.data.vertices,prior['vertices']))
    assert err<1e-7
    front_errors[region]=err
    vertex_changes.extend({'region':region,'side':'L (R is exact reflection)','vertex_index':i,'old_xyz':p,'new_xyz':list(v.co),'depth_delta_units':-v.co.y+p[1]} for i,(v,p) in enumerate(zip(obj.data.vertices,prior['vertices'])))
prior=old['SurfaceAfter_Trial_FacetedCheek_L']['vertices']
obj=parts.objects['Recon_CheekSocket_L']
err=max(min(math.hypot(v.co.x-p[0],v.co.z-p[2]) for v in obj.data.vertices) for p in prior)
assert err<1e-7;front_errors['Cheek']=err
for i,p in enumerate(prior):
    v=min(obj.data.vertices,key=lambda v:math.hypot(v.co.x-p[0],v.co.z-p[2]))
    vertex_changes.append({'region':'CheekSocket','side':'L (R is exact reflection)','source_vertex_index':i,'new_vertex_index':v.index,'old_xyz':p,'new_xyz':list(v.co),'depth_delta_units':-v.co.y+p[1]})
(target.parent/'geometry-diff.json').write_text(json.dumps({'landmark_vertex_changes':vertex_changes,'eye_and_mouth_xz_preserved':True,'eye_and_mouth_per_object_depth_changes':json.loads((target.parent/'build-report.json').read_text())['eye_depth_changes'],'note':'New socket ring vertices, cavity walls and temple return have no old one-to-one mesh counterpart; see build-report landmark indices and parameters.'},indent=2)+'\n')
# Actual new landmark depth is taken from meshes, not merely saved configuration.
profile={}
for name,index,landmark in [('ForeheadUpper',1,'top_center'),('ForeheadUpper',2,'brow_center'),('ForeheadLower',2,'cheek_center'),('Nose',2,'nose'),('Jaw',1,'v_tip')]:
    obj=parts.objects['Recon_'+name+'_L'];p=obj.data.vertices[index].co
    assert abs(-p.y-c['depths'][landmark])<1e-7
    profile[landmark]=float(-p.y)
assert profile['nose']>profile['brow_center']>profile['top_center']
# Return surface front edge follows the new face; rear edge reaches the unchanged shell.
ret=parts.objects['Recon_TempleAndJawReturn'];m=int(shell['front_ring_points'])
rear=[v.co for v in ret.data.vertices[-m:]]
return_error=max(math.dist(p,q.co) for p,q in zip(rear,shell.data.vertices[:m]));assert return_error<1e-7
shell_tree=bvh(shell)
contacts=[]
for obj in list(parts.objects)+spikes:
    if obj.type!='MESH':continue
    hits=shell_tree.overlap(bvh(obj))
    if hits:contacts.append({'part':obj.name,'candidate_triangle_pairs':len(hits)})
# Face-return to spike candidates are new; original spike-shell diagnostics remain inherited.
spike_face_contacts=[]
faceparts=[o for o in parts.objects if o.type=='MESH']
for spike in spikes:
    st=bvh(spike)
    for part in faceparts:
        hits=st.overlap(bvh(part))
        if hits:spike_face_contacts.append({'spike':spike['reconstruction_source'],'face_part':part.name,'candidate_triangle_pairs':len(hits)})
report={'baseline_commit':c['baseline_commit'],'source_sha256':c['source_sha256'],'protected_original_scenes':list(names),
        'protected_source_copies':protected,'depth_changed_eye_mouth_copies':modified,'hidden_replaced_source_copies':hidden,
        'rounded_shell_geometry_material_transform_exact':True,'spikes_unchanged':6,'max_eye_mouth_projected_xz_error_units':xz_error,
        'visible_world_points':len(pts),'max_mirror_distance_units':max_error,'mirrored_face_connectivity':True,'mirror_negative_control':'detected','tolerance_units':1e-7,
        'matched_camera_pairs':7,'actual_front_landmark_xz_errors_units':front_errors,'eye_aperture_and_recess_checks':eye_checks,'stored_mesh_profile_depths_units':profile,
        'temple_return_to_original_shell_max_distance_units':return_error,
        'face_or_spike_to_shell_surface_candidates':contacts,'new_face_to_preserved_spike_candidates':spike_face_contacts,
        'inherited_lower_spike_issue':'Lower spike-shell seam crossings from surface refinement are retained; spike and shell geometry both unchanged. New face-to-spike contacts listed separately.',
        'limitations':'Open appearance surfaces and eye cavity walls, not assigned wall thickness. BVH candidates include intended contact and do not establish volumetric clearance or a manufacturing-ready solid. Uncalibrated depth hypotheses; no fit or final appearance approval.',
        'manufacturing_ready':False}
# Project actual before/after features for union crops that retain both depth positions.
bounds={}
for scene,role,prefix in [(before,'before','ReconBefore_'),(after,'after','ReconSource_')]:
    bpy.context.window.scene=scene;bpy.context.view_layer.update()
    bounds[role]={}
    for view in ('front','oblique','right'):
        camera=scene.objects[prefix+'SurfaceAfter_TrialReview_'+view]
        w,h=(1195,1536) if view=='front' else (960,960)
        scene.camera=camera;scene.render.resolution_x=w;scene.render.resolution_y=h
        boxes={}
        for region in ('eye','nose','cheek','jaw','spike'):
            points=[]
            for obj in scene.objects:
                if obj.hide_render or obj.type!='MESH':continue
                category=obj.get('reconstruction_region',obj.get('category'))
                if category=='eye-well':category='eye'
                if obj.name.endswith('NoseRight'):category='nose'
                if category!=region:continue
                if obj.get('side') not in (None,'R'):continue
                if category=='nose' and obj.get('side') is None and not obj.name.endswith('NoseRight'):continue
                points.extend(world_to_camera_view(scene,camera,obj.matrix_world@p.co) for p in obj.data.vertices)
            if points:
                boxes[region]=[max(0,int(min(p.x for p in points)*w)-24),max(0,int((1-max(p.y for p in points))*h)-24),min(w,int(max(p.x for p in points)*w)+25),min(h,int((1-min(p.y for p in points))*h)+25)]
        bounds[role][view]=boxes
(target.parent/'detail-bounds.json').write_text(json.dumps(bounds,indent=2)+'\n')
(target.parent/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS: preserved old scenes and shell, symmetric depth reconstruction, eye apertures and recessed rings, matched cameras')
print('PROFILE',profile,'RETURN',return_error,'CONTACTS',spike_face_contacts)

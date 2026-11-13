"""Rebuild temple/front shell topology around the inherited face and eye apertures."""
import argparse
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from front_geometry import ROOT
from side_oblique_geometry import config,swept_shell
from side_reference_views import config as view_config,camera as reference_camera

p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--skip-render',action='store_true')
args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);out=args.output_dir.resolve()
if not out.is_relative_to(ROOT/'outputs') or (out.exists() and any(out.iterdir())):raise ValueError('New empty outputs/ required')
out.mkdir(parents=True,exist_ok=True);c=config();source=ROOT/c['source_blend']
assert hashlib.sha256(source.read_bytes()).hexdigest()==c['source_sha256']
manifest=json.loads((ROOT/'references/manifest.json').read_text())
for ref in manifest['references']:assert hashlib.sha256((ROOT/'references'/ref['path']).read_bytes()).hexdigest()==ref['sha256']
hashes=json.loads((source.parent/'artifact-hashes.json').read_text())['files'];assert hashes[source.name]==c['source_sha256']
bpy.ops.wm.open_mainfile(filepath=str(source));base=bpy.data.scenes['MultiReference_Face_Trial']
for s in bpy.data.scenes:s.use_fake_user=True


def clone_scene(name,prefix):
    scene=base.copy();scene.name=name;scene.use_fake_user=True
    for o in list(scene.collection.objects):scene.collection.objects.unlink(o)
    for col in list(scene.collection.children):scene.collection.children.unlink(col)
    col=bpy.data.collections.new(name+'_Inherited');scene.collection.children.link(col);mapping={}
    for o in base.objects:
        obj=o.copy();obj.name=prefix+o.name;obj['side_source_object']=o.name;col.objects.link(obj);mapping[o.name]=obj
    scene.camera=mapping[base.camera.name]
    return scene,mapping

before,old=clone_scene('SideOblique_Before','SideBefore_');after,parts=clone_scene('SideOblique_Trial','SideTrial_')
bpy.context.window.scene=after;bpy.context.view_layer.update()
col=bpy.data.collections.new('SideOblique_NewFrontShell');after.collection.children.link(col)
shell_key='ReconSource_SurfaceAfter_Continuous_Helmet_Envelope';return_key='Recon_TempleAndJawReturn'
oldbody=base.objects[shell_key];front=[tuple(v.co) for v in base.objects[return_key].data.vertices[:49]]
# Evaluate the NEW endpoint positions, then interpolate each actual facial edge.
# Raking each old subdivision independently would kink the edge crossing nose height.
anchors=[front[i] for i in range(0,49,4)]
for index in (4,8):
    x,y,z=anchors[index];anchors[index]=(x,-c['temple_front_depth'],z)
anchors=[(x,y+c['upper_face_rake_per_z']*max(0,z-c['upper_face_rake_pivot_z']),z) for x,y,z in anchors]
for segment in range(12):
    a,b=anchors[segment],anchors[segment+1]
    for j in range(4):
        index=segment*4+j;x,_,z=front[index]
        front[index]=(x,a[1]*(1-j/4)+b[1]*(j/4),z)
x,_,z=front[-1];front[-1]=(x,anchors[-1][1],z)
for j in range(24):front[48-j]=(-front[j][0],front[j][1],front[j][2])
vertices,faces,topology=swept_shell([tuple(v.co) for v in oldbody.data.vertices],[tuple(f.vertices) for f in oldbody.data.polygons],front)
mesh=bpy.data.meshes.new('Swept_Front_And_Preserved_Rear');mesh.from_pydata(vertices,[],faces);mesh.update()
bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free()
body=bpy.data.objects.new('SideOblique_Integrated_Exterior',mesh);col.objects.link(body)
for m in oldbody.data.materials:mesh.materials.append(m)
for poly in mesh.polygons:poly.use_smooth=True
# Broad reference-supported side facets, smoothed lengthwise, fade into the round rear.
mesh.update();auto=[n.vector.copy() for n in mesh.corner_normals];grouped={}
for poly,group in zip(mesh.polygons,topology['face_groups']):
    if group<0:continue
    for i in poly.vertices:grouped.setdefault((i,group),Vector()).__iadd__(poly.normal*poly.area)
normals=[]
for poly,group in zip(mesh.polygons,topology['face_groups']):
    for loop in poly.loop_indices:
        index=mesh.loops[loop].vertex_index
        if group<0:normals.append(auto[loop]);continue
        faceted=grouped[(index,group)].normalized()
        blend=max(0,min(1,(mesh.vertices[index].co.y-.13)/(.24-.13)))
        normals.append(faceted.lerp(auto[loop],blend).normalized())
mesh.normals_split_custom_set(normals)
for key in (shell_key,return_key):parts[key].hide_render=True;parts[key].hide_viewport=True;parts[key]['side_replaced']=True
body['status']=c['status'];body['rear_join_y']=c['rear_join_y'];body['front_rows']=topology['front_rows'];body['ring_points']=49

# Reuse existing cheek topology and the existing eye hole/well; locally rotate their section.
previous=json.loads((source.parent/'build-report.json').read_text())
cheek_ids=previous['new_landmark_geometry']['CheekSocket'];angle=math.tan(math.radians(c['eye_outward_degrees']))
changes=[]
for side,sign in [('L',-1),('R',1)]:
    center_x=sign*.22
    cheek=parts['Recon_CheekSocket_'+side];cheek.data=cheek.data.copy()
    for i in cheek_ids['aperture_vertex_indices']:
        v=cheek.data.vertices[i];outer=max(0,(abs(v.co.x)-.22)/.084)
        v.co.y+=sign*angle*(v.co.x-center_x)+c['outer_socket_relief_units']*min(1,outer)
    temple=cheek.data.vertices[cheek_ids['landmark_vertex_indices']['temple_left']];temple.co.y=-c['temple_front_depth']
    cheek['side_modified']=True;changes.append(cheek['side_source_object'])
    well=parts['Recon_EyeWell_'+side];well.data=well.data.copy()
    for v in well.data.vertices:
        v.co.y+=sign*angle*(v.co.x-center_x)
        if v.index<96:
            outer=max(0,(abs(v.co.x)-.22)/.084);v.co.y+=c['outer_socket_relief_units']*min(1,outer)
    well['side_modified']=True;changes.append(well['side_source_object'])
    for key,obj in parts.items():
        if obj.hide_render or obj.type!='MESH' or obj.get('category')!='eye' or obj.get('side')!=side:continue
        obj.data=obj.data.copy()
        for v in obj.data.vertices:v.co.y+=sign*angle*(v.co.x-center_x)
        obj['side_modified']=True;changes.append(key)

# Rake the inherited upper facial surfaces around nose height, retaining all X/Z anchors.
for key,obj in parts.items():
    if obj.hide_render:continue
    if obj.type=='MESH' and (obj.get('category')=='eye' or obj.get('reconstruction_region') in ('foreheadupper','foreheadlower','nose','cheek','eye-well')):
        if not obj.get('side_modified'):obj.data=obj.data.copy()
        for v in obj.data.vertices:v.co.y+=c['upper_face_rake_per_z']*max(0,v.co.z-c['upper_face_rake_pivot_z'])
        obj.data.update();obj['side_modified']=True
        if key not in changes:changes.append(key)
    elif obj.type=='CURVE' and obj.get('reconstruction_region')=='ridge':
        obj.data=obj.data.copy()
        for spline in obj.data.splines:
            for v in spline.points:v.co.y+=c['upper_face_rake_per_z']*max(0,v.co.z-c['upper_face_rake_pivot_z'])
        obj['side_modified']=True;changes.append(key)

# Only roots whose supports changed are moved; tips and front triangles remain untouched.
bpy.context.view_layer.update();tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(p.vertices) for p in mesh.polygons]);roots=[]
for level in ('upper','middle','lower'):
    left=parts['ReconSource_SurfaceAfter_Trial_Spike_'+level+'_L'];right=parts['ReconSource_SurfaceAfter_Trial_Spike_'+level+'_R']
    left.data=left.data.copy();right.data=right.data.copy()
    for i in range(3,6):
        original=left.data.vertices[i].co.copy();hit,normal,face,distance=tree.find_nearest(original)
        if distance>1e-6:left.data.vertices[i].co=hit
        p=left.data.vertices[i].co;right.data.vertices[i].co=(-p.x,p.y,p.z)
        roots.append({'level':level,'vertex':i,'before':list(original),'after':list(p),'old_root_distance_to_new_shell_units':distance})
    left['side_modified']=True;right['side_modified']=True;changes.extend([left['side_source_object'],right['side_source_object']])

meta={'baseline_commit':c['baseline_commit'],'source_sha256':c['source_sha256'],'topology':topology,'changed_inherited_meshes':changes,'spike_root_adjustments_left':roots,'reference_cameras':view_config(),'references':manifest['references'],'views':{},'before_render_reuse':{}}
for scene,role,mapping in [(before,'before',old),(after,'after',parts)]:
    bpy.context.window.scene=scene;bpy.context.view_layer.update();scene.cycles.samples=32;scene.cycles.use_denoising=False;scene.cycles.device='CPU'
    for view in ('front','left','right','oblique','oblique-left','rear','top'):
        cam=mapping['ReconSource_SurfaceAfter_TrialReview_'+view];scene.camera=cam
        w,h=(1195,1536) if view=='front' else (960,960)
        scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.resolution_percentage=100
        scene.render.filepath=str(out/(role+'-'+view+'.png'))
        if not args.skip_render:
            if role=='before':
                image=source.parent/('after-'+view+'.png');sha=hashlib.sha256(image.read_bytes()).hexdigest();assert sha==hashes[image.name]
                shutil.copy2(image,out/('before-'+view+'.png'));meta['before_render_reuse'][view]={'source':str(image.relative_to(ROOT)),'sha256':sha}
            else:bpy.ops.render.render(write_still=True)
        if role=='after':meta['views'][view]={'camera_matrix':[list(row) for row in cam.matrix_world],'resolution':[w,h]}
    scene.cycles.samples=16;scene.render.resolution_x=scene.render.resolution_y=768
    for view in view_config()['views']:
        cam=reference_camera(scene,role+'_Ref_'+view['id'],view);scene.camera=cam
        scene.render.filepath=str(out/(role+'-reference-'+view['id']+'.png'))
        if not args.skip_render:bpy.ops.render.render(write_still=True)
    scene.camera=mapping['ReconSource_SurfaceAfter_TrialReview_front'];scene.render.resolution_x=1195;scene.render.resolution_y=1536;scene.cycles.samples=32
bpy.context.window.scene=after;after.render.filepath='//after-front.png';after['status']=c['status']
bpy.ops.wm.save_as_mainfile(filepath=str(out/'zard-side-oblique-trial.blend'))
(out/'parameters.json').write_text(json.dumps(c,indent=2)+'\n');(out/'build-report.json').write_text(json.dumps(meta,indent=2)+'\n')
print('PASS: reconstructed front shell, inherited apertures and protected rear saved')

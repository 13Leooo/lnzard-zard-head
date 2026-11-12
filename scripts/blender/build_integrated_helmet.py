"""Create a third, protected comparison scene with a continuous helmet silhouette."""
import argparse
import hashlib
import json
import sys
import shutil
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from front_geometry import ROOT
from integrated_helmet_geometry import config,helmet

p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,required=True)
p.add_argument('--reuse-before-dir',type=Path)
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
out=args.output_dir.resolve()
if not out.is_relative_to(ROOT/'outputs') or (out.exists() and any(out.iterdir())):
    raise ValueError('New empty directory under outputs/ required')
out.mkdir(parents=True,exist_ok=True)
c=config();source=ROOT/c['source_blend']
reuse=args.reuse_before_dir.resolve() if args.reuse_before_dir else None
if reuse:
    if not reuse.is_relative_to(ROOT/'outputs'):raise ValueError('Reuse only verified outputs/')
    old=json.loads((reuse/'build-report.json').read_text())
    if old['source_sha256']!=c['source_sha256']:raise ValueError('Reused baseline differs')
assert hashlib.sha256(source.read_bytes()).hexdigest()==c['source_sha256']
bpy.ops.wm.open_mainfile(filepath=str(source))
baseline=bpy.data.scenes['After_Face3D']
baseline.use_fake_user=True
bpy.data.scenes['Before_Phase3'].use_fake_user=True
trial=baseline.copy();trial.name='Integrated_Helmet_Trial';trial.use_fake_user=True
for obj in list(trial.collection.objects):trial.collection.objects.unlink(obj)
for col in list(trial.collection.children):trial.collection.children.unlink(col)
preserved=bpy.data.collections.new('Protected_Face_and_Previous_Parts')
trial.collection.children.link(preserved)
mapping={}
for obj in baseline.objects:
    clone=obj.copy();clone.name='Trial_'+obj.name;clone['trial_source_object']=obj.name
    preserved.objects.link(clone);mapping[obj.name]=clone
    if obj.get('source_object_name')=='FullHead_Exterior_Surface':
        clone.hide_render=True;clone.hide_viewport=True
trial.camera=mapping[baseline.camera.name]
col=bpy.data.collections.new('Integrated_Helmet_Envelope_Trial')
trial.collection.children.link(col)
vertices,faces,n=helmet()
mesh=bpy.data.meshes.new('Continuous_Helmet_Envelope')
mesh.from_pydata(vertices,[],faces);mesh.update()
bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(mesh);bm.free()
body=bpy.data.objects.new('Continuous_Helmet_Envelope',mesh);col.objects.link(body)
for poly in mesh.polygons:poly.use_smooth=True
mat=bpy.data.materials.new('Helmet trial red - matches facial prototype');mat.use_nodes=True
node=mat.node_tree.nodes.get('Principled BSDF')
style=c['display_material']
node.inputs['Base Color'].default_value=(*style['base_color'],1)
node.inputs['Metallic'].default_value=style['metallic']
node.inputs['Roughness'].default_value=style['roughness']
node.inputs['Specular IOR Level'].default_value=style['specular_ior_level']
mesh.materials.append(mat)
body['status']=c['status'];body['front_ring_points']=n
trial['intent']='Face contour flows through temple, crown and rounded rear; exploratory appearance only'
trial['join_status']='Coincident boundary and narrow forehead return; not welded, no thickness or final joining design'
# Camera transforms match the previous trial; add opposite oblique and crown view.
views={name:baseline.objects['MatchedAfter_'+name] for name in ('front','left','right','oblique','rear')}
for name,location,target in [
    ('oblique-left',(-1.4,-1.6,.85),(0,.25,.08)),
    ('top',(0,.18,2),(0,.18,.08))]:
    data=bpy.data.cameras.new('HelmetReview_'+name)
    cam=bpy.data.objects.new('HelmetReview_'+name,data)
    baseline.collection.objects.link(cam)
    cam.location=location
    cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
    data.type='ORTHO';data.ortho_scale=1.05
    views[name]=cam
meta={'source_sha256':c['source_sha256'],'front_ring_points':n,'views':{},'reused_before_sha256':{}}
for scene,role in [(baseline,'before'),(trial,'trial')]:
    bpy.context.window.scene=scene
    scene.cycles.samples=32;scene.cycles.use_denoising=False;scene.cycles.device='CPU'
    for name,cam in views.items():
        if role=='trial':
            camera=cam.copy();camera.name='TrialReview_'+name;scene.collection.objects.link(camera)
        else:camera=cam
        scene.camera=camera
        scene.render.resolution_x,scene.render.resolution_y=(1195,1536) if name=='front' else (960,960)
        scene.render.resolution_percentage=100
        scene.render.filepath=str(out/(role+'-'+name+'.png'))
        if role=='before' and reuse:
            old_image=reuse/('before-'+name+'.png')
            shutil.copy2(old_image,out/old_image.name)
            meta['reused_before_sha256'][old_image.name]=hashlib.sha256(old_image.read_bytes()).hexdigest()
        else:
            bpy.ops.render.render(write_still=True)
        if role=='trial':
            meta['views'][name]={'camera_location':list(camera.location),'camera_rotation_euler':list(camera.rotation_euler),
                                 'ortho_scale':camera.data.ortho_scale}
    scene.camera=views['front'] if role=='before' else bpy.data.objects['TrialReview_front']
    scene.render.resolution_x,scene.render.resolution_y=1195,1536
bpy.context.window.scene=trial
trial.render.filepath='//trial-front.png'
bpy.ops.wm.save_as_mainfile(filepath=str(out/'zard-integrated-helmet-trial.blend'))
(out/'parameters.json').write_text(json.dumps(c,indent=2)+'\n')
(out/'build-report.json').write_text(json.dumps(meta,indent=2)+'\n')
print('PASS: protected source scenes plus integrated trial, fourteen renders saved')

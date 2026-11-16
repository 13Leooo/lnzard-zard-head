"""Append a provisional exterior to an unchanged Phase 2 scene, render review views."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from front_geometry import ROOT
from full_head_geometry import config, exterior, meters_per_unit

parser = argparse.ArgumentParser()
parser.add_argument('--output-dir',type=Path,required=True)
args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
out = args.output_dir.resolve()
if not out.is_relative_to(ROOT/'outputs') or (out.exists() and any(out.iterdir())):
    raise ValueError('Use a new empty directory within outputs/')
out.mkdir(parents=True,exist_ok=True)
cfg = config()
source = ROOT/cfg['source_blend']
if hashlib.sha256(source.read_bytes()).hexdigest()!=cfg['phase2_blend_sha256']:
    raise ValueError('Phase2 source blend differs from the approved baseline')
bpy.ops.wm.open_mainfile(filepath=str(source))
scene = bpy.context.scene
for obj in scene.objects:
    obj['phase3_preserved_phase2'] = True
scene['phase'] = 'Phase 3 provisional full-head exterior; not manufacturing CAD'
scene['phase2_source_sha256'] = hashlib.sha256(source.read_bytes()).hexdigest()
scene['scale_status'] = '260mm face width hypothesis; not measured or inferred from 600mm circumference'
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=meters_per_unit()
scene.unit_settings.length_unit='MILLIMETERS'

collection=bpy.data.collections.new('Phase3_Exterior_Hypothesis')
scene.collection.children.link(collection)
verts,faces=exterior()
geometry=bpy.data.meshes.new('FullHead_Exterior_Surface')
geometry.from_pydata(verts,[],faces)
geometry.update()
bm=bmesh.new()
bm.from_mesh(geometry)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
bm.to_mesh(geometry)
bm.free()
obj=bpy.data.objects.new('FullHead_Exterior_Surface',geometry)
collection.objects.link(obj)
obj['status']=cfg['status']
obj['construction']='Symmetric arch loft, open underside, closed rear, no thickness'
# Distinct neutral red material with real shading reveals the provisional side facets.
mat=bpy.data.materials.new('Phase3 provisional red exterior')
mat.diffuse_color=(.24,.025,.035,1)
mat.use_nodes=True
bsdf=mat.node_tree.nodes.get('Principled BSDF')
bsdf.inputs['Base Color'].default_value=(.24,.025,.035,1)
bsdf.inputs['Roughness'].default_value=.65
obj.data.materials.append(mat)

study=bpy.data.collections.new('Study_Head_Envelope_NOT_INTERNAL_STRUCTURE')
scene.collection.children.link(study)
study.hide_render=True
bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,location=cfg['head_study']['center_units'])
head=bpy.context.object
head.name='Study_Head_Envelope_UNMEASURED'
for c in list(head.users_collection): c.objects.unlink(head)
study.objects.link(head)
scale=meters_per_unit()
c=cfg['head_study']
head.scale=tuple(c[k]/1000/scale/2 for k in ('width_mm','length_mm','height_mm'))
head.display_type='WIRE'
head.hide_render=True
head['status']=c['note']

if scene.world is None:
    scene.world=bpy.data.worlds.new('Phase3 review world')
scene.world.color=(.08,.08,.08)
for name,location,power,size in [
    ('Phase3_Key',(1,-1,2),90,3),
    ('Phase3_Fill',(-1,1,1),70,3),
    ('Phase3_Back',(0,2,1),80,2)]:
    light=bpy.data.lights.new(name,'AREA')
    light.energy=power
    light.shape='DISK'
    light.size=size
    lamp=bpy.data.objects.new(name,light)
    scene.collection.objects.link(lamp)
    lamp.location=location
    lamp.rotation_euler=(Vector((0,.25,.08))-lamp.location).to_track_quat('-Z','Y').to_euler()

front_camera=scene.camera
views={
    'front':front_camera,
}
for name,loc in [('side',(2,.25,.10)),('oblique',(1.4,-1.6,.85)),('rear',(0,2,.15))]:
    cam_data=bpy.data.cameras.new('Phase3_'+name)
    cam=bpy.data.objects.new('Phase3_'+name,cam_data)
    scene.collection.objects.link(cam)
    cam.location=loc
    cam.rotation_euler=(Vector((0,.25,.08))-cam.location).to_track_quat('-Z','Y').to_euler()
    cam_data.type='ORTHO'
    cam_data.ortho_scale=1.05
    views[name]=cam

scene.cycles.samples=16
scene.cycles.use_denoising=False
scene.cycles.device='CPU'
scene.render.film_transparent=True
for name,cam in views.items():
    scene.camera=cam
    scene.render.resolution_x,scene.render.resolution_y=(1195,1536) if name=='front' else (960,960)
    scene.render.resolution_percentage=100
    scene.render.filepath=str(out/(name+'.png'))
    bpy.ops.render.render(write_still=True)
scene.camera=front_camera
scene.render.resolution_x,scene.render.resolution_y=1195,1536
scene.render.filepath='//front.png'
bpy.ops.wm.save_as_mainfile(filepath=str(out/'zard-full-head-initial.blend'))
(out/'parameters.json').write_text(json.dumps(cfg,indent=2)+'\n')
print('PASS: Phase3 exterior built and four views rendered')

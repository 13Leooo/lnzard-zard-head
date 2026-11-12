"""Preserve baseline scene; add replaceable facial prototypes in a separate collection."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).resolve().parent))
from front_geometry import ROOT
from face_appearance_geometry import config,reflect,annulus,dish,prism,mouth_frame,mouth_triangle,mouth_lattice,mouth_inner,inset,spike,eye_point

p=argparse.ArgumentParser()
p.add_argument('--output-dir',type=Path,required=True)
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
out=args.output_dir.resolve()
if not out.is_relative_to(ROOT/'outputs') or (out.exists() and any(out.iterdir())):
    raise ValueError('Use new empty output directory under outputs/')
out.mkdir(parents=True,exist_ok=True)
cfg=config()
source=ROOT/cfg['source_blend']
assert hashlib.sha256(source.read_bytes()).hexdigest()==cfg['source_sha256']
bpy.ops.wm.open_mainfile(filepath=str(source))
before=bpy.context.scene
before.name='Before_Phase3'
before.use_fake_user=True
before['appearance_role']='untouched source model'
after=before.copy()
after.name='After_Face3D'
after.use_fake_user=True
for o in list(after.collection.objects): after.collection.objects.unlink(o)
for c in list(after.collection.children): after.collection.children.unlink(c)
preserved=bpy.data.collections.new('Phase3_Preserved_Objects')
after.collection.children.link(preserved)
mapping={}
for obj in before.objects:
    clone=obj.copy()
    clone.name='Preserved_'+obj.name
    clone['source_object_name']=obj.name
    preserved.objects.link(clone)
    mapping[obj.name]=clone
after.camera=mapping[before.camera.name]
bpy.context.window.scene=after
new=bpy.data.collections.new('Face3D_Appearance_Prototypes')
after.collection.children.link(new)

def mat(name,color,metal=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    shader=m.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value=(*color,1)
    shader.inputs['Roughness'].default_value=.36
    shader.inputs['Metallic'].default_value=metal
    m.diffuse_color=(*color,1)
    return m

red=mat('Prototype red',(.28,.018,.026),.18)
dark=mat('Prototype dark center',(.008,.012,.02),.12)
blue=mat('Prototype blue ring - non-emissive',(.02,.35,.8),.25)
orange=mat('Prototype orange insert - non-emissive',(.9,.18,.018),.1)
gridmat=mat('Prototype mesh strands',(.055,.06,.068),.35)

def pair(name,vertices,faces,material,category):
    for mirrored in (False,True):
        v,f=reflect(vertices,faces) if mirrored else (vertices,faces)
        label='R' if mirrored else 'L'
        mesh=bpy.data.meshes.new(name+'_'+label)
        mesh.from_pydata(v,[],f);mesh.update()
        bm=bmesh.new();bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        bm.to_mesh(mesh);bm.free()
        obj=bpy.data.objects.new(name+'_'+label,mesh)
        new.objects.link(obj);mesh.materials.append(material)
        obj['category']=category;obj['prototype_pair']=name;obj['side']=label
        obj['status']='Unapproved appearance prototype; no electronic or manufacturing implementation'

c=cfg['eye']
pair('EyeOuterRing',*annulus(1,c['outer_inner_ratio'],c['outer_front_depth'],c['outer_back_depth']),blue,'eye')
pair('EyeDarkDish',*dish(),dark,'eye')
for i in range(c['segments']):
    t=2*math.pi*i/c['segments'];width=2*math.pi/c['segments']*c['segment_fill']
    pair('EyeInnerSegment_%02d'%i,*annulus(c['inner_ring_outer_ratio'],c['inner_ring_inner_ratio'],
            c['inner_ring_depth'],c['inner_ring_back_depth'],t,t+width,6,False),orange,'eye')
# Seat the housing against actual preserved cheek surfaces by ray casting.
base_vertices=[];base_faces=[]
for obj in before.objects:
    if obj.type!='MESH' or obj.name.startswith(('EyePlaceholder','Study_')):continue
    offset=len(base_vertices)
    base_vertices.extend(tuple(obj.matrix_world@v.co) for v in obj.data.vertices)
    base_faces.extend(tuple(offset+i for i in f.vertices) for f in obj.data.polygons)
tree=BVHTree.FromPolygons(base_vertices,base_faces)
front=[];back=[];mount=[]
for i in range(96):
    point=eye_point(2*math.pi*i/96,1,c['outer_back_depth'])
    hit,normal,index,distance=tree.ray_cast(Vector((point[0],-.5,point[2])),Vector((0,1,0)))
    if hit is None:raise ValueError('Eye housing has no supporting face at sample '+str(i))
    front.append(point);back.append((point[0],hit.y+c['mount_embed'],point[2]))
    mount.append({'sample':i,'surface_y':hit.y,'back_y':back[-1][1]})
pair('EyeHousing',*prism(front,back),red,'eye')

c=cfg['mouth']
pair('MouthFrame',*mouth_frame(),orange,'mouth')
points=mouth_inner()
front=[(x,y-c['backing_offset'],z) for x,y,z in points]
pair('MouthDarkBacking',*prism(front,[(x,y+.002,z) for x,y,z in front]),dark,'mouth')
pair('MouthLattice',*mouth_lattice(),gridmat,'mouth')
for name in ('CheekLeft','JawLeft'):
    original=before.objects[name]
    pts=[tuple(original.matrix_world@v.co) for v in original.data.vertices]
    front=[(x,y-cfg['panels']['front_offset'],z) for x,y,z in pts]
    back=[(x,y+cfg['panels']['rear_offset'],z) for x,y,z in pts]
    pair('Faceted'+name.replace('Left',''),*prism(front,back),red,'jaw' if name.startswith('Jaw') else 'cheek')
for i,level in enumerate(('upper','middle','lower')):
    pair('Spike_'+level,*spike(i),red,'spike')

hidden=[]
for name,clone in mapping.items():
    if name.startswith(('EyePlaceholder','EyeGuide','EyeCenter','SpikeGuide','MouthLeftPlaceholder','MouthRightPlaceholder')) or name in ('CheekLeft','CheekRight','JawLeft','JawRight','Ridge_04','Ridge_05','Ridge_06'):
        clone.hide_render=True;clone.hide_viewport=True;hidden.append(name)
after['appearance_role']='new parts visible; source geometry preserved but replacement placeholders hidden'
after['hidden_baseline_objects']=json.dumps(hidden)
after['source_sha256']=cfg['source_sha256']

# Five matched view cameras; before/after use the same transforms and render settings.
view_poses={
 'front':before.camera,
 'right':before.objects['Phase3_side'],
 'oblique':before.objects['Phase3_oblique'],
 'rear':before.objects['Phase3_rear']}
camdata=bpy.data.cameras.new('Matched_Left')
left=bpy.data.objects.new('Matched_Left',camdata)
before.collection.objects.link(left)
left.location=(-2,.25,.10)
left.rotation_euler=(Vector((0,.25,.08))-left.location).to_track_quat('-Z','Y').to_euler()
camdata.type='ORTHO';camdata.ortho_scale=1.05
view_poses['left']=left
meta={'source_sha256':cfg['source_sha256'],'hidden_baseline_objects':hidden,'mount_samples':mount,'views':{}}
for scene,role in [(before,'before'),(after,'after')]:
    bpy.context.window.scene=scene
    scene.cycles.samples=32;scene.cycles.device='CPU';scene.cycles.use_denoising=False
    for name,camera in view_poses.items():
        if role=='after':
            obj=camera.copy();obj.name='MatchedAfter_'+name
            scene.collection.objects.link(obj);scene.camera=obj
        else:scene.camera=camera
        scene.render.resolution_x,scene.render.resolution_y=(1195,1536) if name=='front' else (960,960)
        scene.render.resolution_percentage=100
        scene.render.filepath=str(out/(role+'-'+name+'.png'))
        bpy.ops.render.render(write_still=True)
        if role=='after':
            bounds={}
            for category in ('eye','mouth','spike'):
                pts=[world_to_camera_view(scene,scene.camera,obj.matrix_world@v.co) for obj in new.objects if obj['category']==category and obj['side']=='L' for v in obj.data.vertices]
                w,h=scene.render.resolution_x,scene.render.resolution_y
                bounds[category]=[max(0,int(min(p.x for p in pts)*w)-12),max(0,int((1-max(p.y for p in pts))*h)-12),
                                  min(w,int(max(p.x for p in pts)*w)+13),min(h,int((1-min(p.y for p in pts))*h)+13)]
            meta['views'][name]={'resolution':[scene.render.resolution_x,scene.render.resolution_y],
                                 'camera_matrix':[list(row) for row in scene.camera.matrix_world],'left_part_bounds':bounds}
    scene.camera=view_poses['front'] if role=='before' else bpy.data.objects['MatchedAfter_front']
    scene.render.resolution_x,scene.render.resolution_y=1195,1536
before.camera=view_poses['front']
bpy.context.window.scene=after
after.render.filepath='//after-front.png'
bpy.ops.wm.save_as_mainfile(filepath=str(out/'zard-face-appearance.blend'))
(out/'build-report.json').write_text(json.dumps(meta,indent=2)+'\n')
(out/'parameters.json').write_text(json.dumps(cfg,indent=2)+'\n')
print('PASS: Before/After scenes, new face collection, ten matched renders saved')

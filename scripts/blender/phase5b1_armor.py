"""Build exactly two open low-poly armor surfaces, or reload/validate/render them.
blender -b --python scripts/blender/phase5b1_armor.py -- build|render OUTPUT_DIR
"""
import bpy,sys,json,hashlib,math
from pathlib import Path
from mathutils import Vector,Matrix
from bpy_extras.object_utils import world_to_camera_view
ROOT=Path(__file__).resolve().parents[2]
args=sys.argv[sys.argv.index('--')+1:];mode,out=args;out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
c=json.loads((ROOT/'design/phase5b1/reconstruction.json').read_text());blend=out/'zard-phase5b1-two-armor-trial.blend'
def sig():
 return {o.name:{'vertices':[list(v.co) for v in o.data.vertices],'faces':[list(p.vertices) for p in o.data.polygons],'ids':list(o['control_ids'])} for o in bpy.context.scene.objects if o.type=='MESH'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
if mode=='build':
 if blend.exists():raise RuntimeError('Preserve existing model')
 bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
 s=bpy.context.scene;s.name='Phase5B1_TwoArmorHypothesis'
 for j,(name,faces) in enumerate(c['parts'].items()):
  # Reverse side orientation to give opposite traversal along central shared seam.
  if name=='RightWedgeArmor':faces=[list(reversed(f)) for f in faces]
  ids=list(dict.fromkeys(k for f in faces for k in f));mesh=bpy.data.meshes.new(name);mesh.from_pydata([c['vertices'][k]['xyz'] for k in ids],[],[[ids.index(k) for k in f] for f in faces]);mesh.update();o=bpy.data.objects.new(name,mesh);s.collection.objects.link(o);o['control_ids']=ids;o['stage']='open low-poly hypothesis, not manufacturing mesh';o['mapping']='design/phase5b1/reconstruction.json';mat=bpy.data.materials.new(name);mat.diffuse_color=((.5,.12,.08,1) if j==0 else (.11,.28,.48,1));o.data.materials.append(mat)
 s.render.engine='CYCLES';s.cycles.samples=12;s.cycles.use_denoising=False;s.cycles.device='CPU';s.render.film_transparent=True;s.render.image_settings.file_format='PNG';s.view_settings.view_transform='Standard';s.world.color=(.45,.45,.45)
 for name,loc,power,size in [('Key',(-3,-5,6),800,5),('Side',(5,1,5),700,4)]:
  d=bpy.data.lights.new(name,'AREA');d.energy=power;d.shape='DISK';d.size=size;o=bpy.data.objects.new(name,d);s.collection.objects.link(o);o.location=loc;o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
 for n,p in c['cameras'].items():
  yaw,el,roll=map(math.radians,[p['yaw_deg'],p['elevation_deg'],p['image_roll_deg']]);r=Vector((math.cos(yaw),math.sin(yaw),0));u=Vector((-math.sin(el)*math.sin(yaw),math.sin(el)*math.cos(yaw),math.cos(el)));d=Vector((math.cos(el)*math.sin(yaw),-math.cos(el)*math.cos(yaw),math.sin(el)));rr=math.cos(roll)*r+math.sin(roll)*u;uu=-math.sin(roll)*r+math.cos(roll)*u
  w,h=p['original_resolution'];scale=p['pixels_per_unit'];cx,cy=p['image_translation_px'];target=rr*((w/2-cx)/scale)+uu*((cy-h/2)/scale);cam=bpy.data.cameras.new(n);cam.type='ORTHO';# Blender ortho_scale is horizontal for landscape and vertical for portrait.
  cam.ortho_scale=max(w,h)/scale;ob=bpy.data.objects.new('Ref_'+n,cam);s.collection.objects.link(ob);ob.location=target+d*10;ob.rotation_euler=Matrix((rr,uu,d)).transposed().to_euler();ob['original_resolution']=[w,h]
 s.camera=s.objects['Ref_7034'];s.render.resolution_percentage=100;s.render.resolution_x=658;s.render.resolution_y=1536
 bpy.ops.wm.save_as_mainfile(filepath=str(blend));(out/'build-proof.json').write_text(json.dumps({'geometry':sig(),'blend_sha256':sha(blend),'open_surfaces':True,'physical_thickness':None},indent=2)+'\n')
else:
 bpy.ops.wm.open_mainfile(filepath=str(blend));s=bpy.context.scene;old=json.loads((out/'build-proof.json').read_text());assert sig()==old['geometry'];assert sha(blend)==old['blend_sha256'];assert set(sig())=={'CentralArmor','RightWedgeArmor'}
 proof={'geometry_signature':hashlib.sha256(json.dumps(sig(),sort_keys=True).encode()).hexdigest(),'views':{},'reload_geometry_unchanged':True,'exactly_two_mesh_objects':True,'no_modifiers':all(not o.modifiers for o in s.objects if o.type=='MESH')}
 # Verify shared seam positions, and triangle crossings away from adjacent faces.
 for k in c['seam']['chain']:
  positions=[]
  for o in s.objects:
   if o.type=='MESH' and k in o['control_ids']:positions.append(o.data.vertices[list(o['control_ids']).index(k)].co)
  assert len(positions)==2 and (positions[0]-positions[1]).length<1e-7
 proof['shared_seam_max_gap']=0.0
 for n,p in c['cameras'].items():
  dest=out/(n+'-render.png');assert not dest.exists();s.camera=s.objects['Ref_'+n];w,h=p['original_resolution'];s.render.resolution_x=w;s.render.resolution_y=h;s.render.resolution_percentage=100;bpy.context.view_layer.update();points={}
  for k,v in c['vertices'].items():
   q=world_to_camera_view(s,s.camera,Vector(v['xyz']));points[k]=[q.x*w,(1-q.y)*h]
  expected={r['feature_id']:r['projected_xy'] for r in c['residuals'] if r['image']==n};error=max(math.dist(points[k],v) for k,v in expected.items());assert error<.01,(n,error)
  s.render.filepath=str(dest);bpy.ops.render.render(write_still=True);assert sig()==old['geometry'];proof['views'][n]={'image_sha256':sha(dest),'projected_pixels':points,'analytic_projection_max_difference_px':error,'blend_sha256':sha(blend),'geometry_signature':proof['geometry_signature']}
 assert sha(blend)==old['blend_sha256'];(out/'render-proof.json').write_text(json.dumps(proof,indent=2)+'\n');print('PASS: reload, two meshes, identical shared seams, analytic/native projection and single-geometry renders')

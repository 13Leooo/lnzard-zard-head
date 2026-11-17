"""Three-part mouth/jaw appearance prototype; approved upper seven stay fixed."""
import argparse,hashlib,json,sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_approved_head_front import snapshot,digest,PARTS
ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,default=ROOT/'artifacts/mouth-jaw-02')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
OUT=a.output_dir.resolve();assert OUT.is_relative_to(ROOT/'artifacts') or OUT.is_relative_to(ROOT/'outputs');OUT.mkdir(parents=True,exist_ok=True)
TARGET=OUT/'zard-mouth-jaw-prototype-02.blend';assert not TARGET.exists(),'Preserve prior results; choose a fresh directory'
manifest=json.loads((ROOT/'design/approved/head-front-complete.json').read_text());SOURCE=ROOT/manifest['baseline_blend']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();assert sha(SOURCE)==manifest['baseline_sha256']
bpy.ops.wm.open_mainfile(filepath=str(SOURCE));s=bpy.context.scene;before=snapshot()
for name,g in before.items():assert digest(g)==manifest['parts'][name]['geometry_sha256']
def control(name,k):
 o=s.objects[name];return o.matrix_world@o.data.vertices[list(o['control_ids']).index(k)].co
nose=control('CentralArmor','F04');side=control('RightWedgeArmor','S04R');rear=control('RightWedgeArmor','S03R')
A=nose+Vector((0,0,-.020));U=side+Vector((-.020,0,-.020));R=side.lerp(rear,.45)+Vector((-.020,0,-.020))
M=Vector((0,-.58,-1.84));K=Vector((.65,.20,-2.00));J=Vector((0,-.18,-2.19));B=Vector((0,.25,-1.88))
mirror=lambda p:Vector((-p.x,p.y,p.z))
outer=[A,mirror(U),M,U];mid=(A+M)/2;inner=[mid+(v-mid)*.95 for v in outer]
# A,M and their inset partners stay on X=0. Each half is a genuine plane.
frame_thickness=.018
new=[]
def make(name,verts,faces,material,ids):
 assert name not in s.objects
 mesh=bpy.data.meshes.new(name+'_Mesh');mesh.from_pydata([list(v) for v in verts],[],faces);mesh.update()
 obj=bpy.data.objects.new(name,mesh);s.collection.objects.link(obj);mesh.materials.append(material)
 obj['control_ids']=ids;obj['stage']='appearance prototype02 / review pending / seven upper parts fixed';obj['mapping']='docs/mouth-jaw-02-review.md'
 for f in mesh.polygons:f.use_smooth=False
 new.append(name);return obj

def mat(name,color,metal=.15,rough=.5):
 m=bpy.data.materials.new(name);m.use_nodes=True;b=m.node_tree.nodes.get('Principled BSDF');b.inputs['Base Color'].default_value=color;b.inputs['Metallic'].default_value=metal;b.inputs['Roughness'].default_value=rough;m.diffuse_color=color;return m
black=mat('Mouth02_MeshLook_SHADER_ONLY',(.009,.012,.015,1),.3,.65)
nodes=black.node_tree.nodes;links=black.node_tree.links;bsdf=nodes.get('Principled BSDF');geo=nodes.new('ShaderNodeNewGeometry');sep=nodes.new('ShaderNodeSeparateXYZ');links.new(geo.outputs['Position'],sep.inputs[0]);wires=[]
for axis in ['X','Z']:
 mul=nodes.new('ShaderNodeMath');mul.operation='MULTIPLY';mul.inputs[1].default_value=400;links.new(sep.outputs[axis],mul.inputs[0])
 sn=nodes.new('ShaderNodeMath');sn.operation='SINE';links.new(mul.outputs[0],sn.inputs[0]);ab=nodes.new('ShaderNodeMath');ab.operation='ABSOLUTE';links.new(sn.outputs[0],ab.inputs[0]);th=nodes.new('ShaderNodeMath');th.operation='GREATER_THAN';th.inputs[1].default_value=.88;links.new(ab.outputs[0],th.inputs[0]);wires.append(th)
mx=nodes.new('ShaderNodeMath');mx.operation='MAXIMUM';links.new(wires[0].outputs[0],mx.inputs[0]);links.new(wires[1].outputs[0],mx.inputs[1]);mix=nodes.new('ShaderNodeMixRGB');mix.inputs[1].default_value=(.004,.006,.008,1);mix.inputs[2].default_value=(.050,.057,.064,1);links.new(mx.outputs[0],mix.inputs[0]);links.new(mix.outputs[0],bsdf.inputs['Base Color'])
bump=nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.18;bump.inputs['Distance'].default_value=.0012;links.new(mx.outputs[0],bump.inputs['Height']);links.new(bump.outputs[0],bsdf.inputs['Normal'])
orange=mat('Mouth02_OrangeTemporary_NO_LED',(.95,.22,.025,1),.15,.42)
burgundy=mat('Chin02_Burgundy',(.16,.035,.045,1),.15,.50)
# Independent opaque mesh-look insert: shader only, no real perforations or wires.
verts=inner+[v+Vector((0,frame_thickness,0)) for v in inner];faces=[[0,1,2],[0,2,3],[6,5,4],[7,6,4]]
for i,j in [(0,1),(1,2),(2,3),(3,0)]:faces.append([i,i+4,j+4,j])
mesh_obj=make('MouthMesh02',verts,faces,black,[p+q for p in ['Front','Back'] for q in ['UpperCenter','Left','VTip','Right']]);mesh_obj['appearance_only']='procedural grid color/bump; opaque insert; replaceable by real mesh later'
# Closed perimeter frame, no orange center stripe, no emission or LED geometry.
front=outer+inner;verts=front+[v+Vector((0,frame_thickness,0)) for v in front];ff=[]
for i in range(4):
 j=(i+1)%4;ff.append([i,j,4+j,4+i])
faces=ff+[[i+8 for i in reversed(f)] for f in ff]
for i in range(4):
 j=(i+1)%4;faces.append([i,i+8,j+8,j]);faces.append([4+j,12+j,12+i,4+i])
make('MouthFrame02',verts,faces,orange,[f'Frame_{i:02d}' for i in range(16)])
# Deep independent chin: 6 redline-driven external triangles plus hidden rear closure.
ids=['MouthV','UpperL','KneeL','RearL','ChinTip','UpperR','KneeR','RearR','BackClosure']
jaw_M=M+Vector((0,frame_thickness,0));jaw_U=U+Vector((0,frame_thickness,0))
cv=[jaw_M,mirror(jaw_U),mirror(K),mirror(R),J,jaw_U,K,R,B]
front_faces=[[0,6,5],[5,6,7],[0,4,6],[0,1,2],[1,3,2],[0,2,4]]
edges={}
for f in front_faces:
 for i,j in zip(f,f[1:]+f[:1]):edges.setdefault(tuple(sorted((i,j))),[]).append((i,j))
boundary=[es[0] for es in edges.values() if len(es)==1]
faces=front_faces+[[i,8,j] for i,j in boundary]
chin=make('ChinArmor02',cv,faces,burgundy,ids);chin['reference_faces']='external 0..5: large side, small rear triangle, lower fold; rear closure 6..13 is not decoration';chin['reference_priority']='four user redline images; red lines interpreted as actual mesh edges'
assert snapshot()==before
# Keep original cameras intact; add review cameras to frame the deeper chin.
for view in ['front','right','oblique-right']:
 src=s.objects['Sym_'+view];cam=src.copy();cam.data=src.data.copy();cam.name='MouthJaw02_'+view;s.collection.objects.link(cam);cam.location.z-=.50;cam.data.ortho_scale=4.8
s.name='MouthJaw02_REVIEW';s.camera=s.objects['MouthJaw02_front'];s.render.resolution_x=s.render.resolution_y=1000;s.render.resolution_percentage=100;s.cycles.samples=32;s.cycles.use_denoising=False;s.cycles.device='CPU'
bpy.ops.wm.save_as_mainfile(filepath=str(TARGET));assert sha(SOURCE)==manifest['baseline_sha256'];bpy.ops.wm.open_mainfile(filepath=str(TARGET));assert snapshot()==before
geometry={}
for name in new:
 o=bpy.context.scene.objects[name];geometry[name]={'vertices':[list(v.co) for v in o.data.vertices],'faces':[list(f.vertices) for f in o.data.polygons],'ids':list(o['control_ids'])}
report={'base_commit':'5afa2807fa52d6a181ed0c1c7a3f651067358ce7','source_sha256':sha(SOURCE),'prototype_sha256':sha(TARGET),'new_mesh_objects':new,'approved_parts_unchanged':PARTS,'geometry':geometry,'outer_mouth_points':[list(v) for v in outer],'inner_mouth_points':[list(v) for v in inner],'parameters':{'rear_connection_fraction_on_S04_S03':.45,'under_approved_boundary_offset':.020,'frame_inset_scale':.95,'insert_and_frame_backward_Y_thickness':frame_thickness,'jaw_join_Y_offset_from_frame_front':frame_thickness,'chin_M':list(jaw_M),'chin_K_R':list(K),'chin_J':list(J),'chin_hidden_closure':list(B),'framing_Z_shift':-.50,'ortho_scale':4.8},'views':{}}
(OUT/'build-proof.json').write_text(json.dumps(report,indent=2)+'\n')
for view in ['front','right','oblique-right']:
 s=bpy.context.scene;s.camera=s.objects['MouthJaw02_'+view];s.render.image_settings.file_format='PNG';s.render.filepath=str(OUT/(view+'.png'));assert not Path(s.render.filepath).exists();bpy.ops.render.render(write_still=True);assert snapshot()==before
 report['views'][view]={'camera_matrix':[list(row) for row in s.camera.matrix_world],'ortho_scale':s.camera.data.ortho_scale,'resolution':[1000,1000],'png_sha256':sha(OUT/(view+'.png'))}
# Isolated actual renders for the part-composition diagram; restore visibility, no save.
s=bpy.context.scene;s.camera=s.objects['MouthJaw02_oblique-right'];hidden={o.name:o.hide_render for o in s.objects if o.type=='MESH'}
for name in new:
 for o in s.objects:
  if o.type=='MESH':o.hide_render=o.name!=name
 s.render.filepath=str(OUT/('part-'+name+'.png'));assert not Path(s.render.filepath).exists();bpy.ops.render.render(write_still=True)
for name,value in hidden.items():s.objects[name].hide_render=value
assert snapshot()==before and sha(TARGET)==report['prototype_sha256'];(OUT/'build-proof.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS: three independent mouth/frame/deep-chin parts; seven approved shapes and original files unchanged')

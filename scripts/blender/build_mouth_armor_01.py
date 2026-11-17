"""Mouth armor only, in a separate file; all seven approved parts immutable."""
import argparse,hashlib,json,sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_approved_head_front import snapshot,digest,PARTS
ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,default=ROOT/'artifacts/mouth-armor-01')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
OUT=a.output_dir.resolve();assert OUT.is_relative_to(ROOT/'artifacts') or OUT.is_relative_to(ROOT/'outputs');OUT.mkdir(parents=True,exist_ok=True)
TARGET=OUT/'zard-mouth-armor-prototype-01.blend';assert not TARGET.exists(),'Existing results are protected; select fresh output'
manifest=json.loads((ROOT/'design/approved/head-front-complete.json').read_text());SOURCE=ROOT/manifest['baseline_blend']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();assert sha(SOURCE)==manifest['baseline_sha256']
bpy.ops.wm.open_mainfile(filepath=str(SOURCE));s=bpy.context.scene;before=snapshot()
for name,g in before.items():assert digest(g)==manifest['parts'][name]['geometry_sha256']
def control(name,k):
 o=s.objects[name];return o.matrix_world@o.data.vertices[list(o['control_ids']).index(k)].co
nose=control('CentralArmor','F04');right=control('RightWedgeArmor','S04R');left=control('LeftWedgeArmor','S04L')
assert nose.x==0 and (Vector((-right.x,right.y,right.z))-left).length==0
chin=Vector((0,nose.y+.40,nose.z-.90));thickness=.025
front=[nose,left,chin,right];verts=[list(v) for v in front]+[list(v+Vector((0,thickness,0))) for v in front]
faces=[[0,1,2],[0,2,3],[6,5,4],[7,6,4]]
for i,j in [(0,1),(1,2),(2,3),(3,0)]:faces.append([i,i+4,j+4,j])
mesh=bpy.data.meshes.new('MouthArmor01_FacetedShell');mesh.from_pydata(verts,[],faces);mesh.update()
assert 'MouthArmor01' not in s.objects
mouth=bpy.data.objects.new('MouthArmor01',mesh);s.collection.objects.link(mouth)
mouth['control_ids']=['UpperCenter','UpperL','ChinTip','UpperR','BackUpperCenter','BackUpperL','BackChinTip','BackUpperR']
mouth['stage']='mouth armor prototype01 / approval pending / upper seven parts fixed'
mouth['reference']='existing user videos 7210.mp4 at 0.6s; 7209.mp4 at 0s and 2s; uncalibrated visual estimate'
mouth['mapping']='docs/mouth-armor-01-review.md'
mat=bpy.data.materials.new('MouthArmor01_DarkBurgundy');mat.use_nodes=True;bsdf=mat.node_tree.nodes.get('Principled BSDF');bsdf.inputs['Base Color'].default_value=(.16,.045,.055,1);bsdf.inputs['Metallic'].default_value=.15;bsdf.inputs['Roughness'].default_value=.50;mat.diffuse_color=(.16,.045,.055,1);mesh.materials.append(mat)
for f in mesh.polygons:f.use_smooth=False
assert snapshot()==before
for name in PARTS:assert digest(snapshot()[name])==manifest['parts'][name]['geometry_sha256']
# Separate render cameras keep every original camera untouched; only frame lower chin.
for view in ['front','right','oblique-right']:
 src=s.objects['Sym_'+view];cam=src.copy();cam.data=src.data.copy();cam.name='MouthReview_'+view;s.collection.objects.link(cam);cam.location.z-=.35
s.name='MouthArmor01_REVIEW';s.camera=s.objects['MouthReview_front'];s.render.resolution_x=s.render.resolution_y=1000;s.render.resolution_percentage=100;s.cycles.samples=32;s.cycles.use_denoising=False;s.cycles.device='CPU'
bpy.ops.wm.save_as_mainfile(filepath=str(TARGET));assert sha(SOURCE)==manifest['baseline_sha256']
bpy.ops.wm.open_mainfile(filepath=str(TARGET));assert snapshot()==before
m=bpy.context.scene.objects['MouthArmor01'];assert [list(v.co) for v in m.data.vertices]==verts
report={'base_commit':'090983b9838f897bbf731ec8f7b18a6af4b9d13b','source':str(SOURCE.relative_to(ROOT)),'source_sha256':sha(SOURCE),'prototype_sha256':sha(TARGET),'new_mesh_objects':['MouthArmor01'],'approved_parts_unchanged':PARTS,'approved_geometry_hashes':{k:digest(v) for k,v in before.items()},'mouth_vertices':verts,'mouth_faces':faces,'mouth_controls':list(m['control_ids']),'upper_interface_anchors':{'F04':list(nose),'S04L':list(left),'S04R':list(right)},'parameters':{'chin_depth_recession_from_upper_center':.40,'chin_drop_from_upper_center':.90,'backward_Y_extrusion':thickness,'framing_Z_shift':-.35},'views':{}}
(OUT/'build-proof.json').write_text(json.dumps(report,indent=2)+'\n')
for view in ['front','right','oblique-right']:
 s=bpy.context.scene;s.camera=s.objects['MouthReview_'+view];s.render.image_settings.file_format='PNG';s.render.filepath=str(OUT/(view+'.png'));assert not Path(s.render.filepath).exists()
 bpy.ops.render.render(write_still=True);assert snapshot()==before
 report['views'][view]={'camera_matrix':[list(r) for r in s.camera.matrix_world],'ortho_scale':s.camera.data.ortho_scale,'resolution':[1000,1000],'png_sha256':sha(OUT/(view+'.png'))}
assert sha(TARGET)==report['prototype_sha256'];(OUT/'build-proof.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS: new mouth armor only; all seven approved shapes unchanged; original blend not saved')

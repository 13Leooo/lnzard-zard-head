"""New bilateral prototype from approved C master. Never alter any existing mesh."""
import argparse,hashlib,json,sys
from pathlib import Path
import bpy
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_approved_right_eye import snapshot,digest
ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,default=ROOT/'artifacts/bilateral-eye-fit')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
OUT=a.output_dir.resolve();assert OUT.is_relative_to(ROOT/'artifacts') or OUT.is_relative_to(ROOT/'outputs');OUT.mkdir(parents=True,exist_ok=True)
SOURCE=ROOT/'artifacts/right-eye-fit-prototype-c/zard-right-eye-fit-prototype-c.blend';TARGET=OUT/'zard-bilateral-eye-fit.blend'
assert not TARGET.exists(),'Protect existing result; choose fresh output directory'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def state():
 return {o.name:{'vertices':[list(v.co) for v in o.data.vertices],'faces':[list(f.vertices) for f in o.data.polygons],'matrix':[list(row) for row in o.matrix_world],'normals':[list(f.normal) for f in o.data.polygons],'materials':[m.name for m in o.data.materials],'modifiers':[(m.name,m.type) for m in o.modifiers]} for o in bpy.context.scene.objects if o.type=='MESH'}
approved=json.loads((ROOT/'design/approved/right-eye-fit-c.json').read_text());assert sha(SOURCE)==approved['source_sha256']
bpy.ops.wm.open_mainfile(filepath=str(SOURCE));s=bpy.context.scene;before=state()
for name,value in snapshot().items():assert digest(value)==approved['geometry_sha256'][name]
for right,left in [('EyeR_OuterRing','EyeL_OuterRing'),('EyeR_AnnularSupport','EyeL_AnnularSupport')]:
 assert left not in s.objects
 src=s.objects[right];world=[src.matrix_world@v.co for v in src.data.vertices]
 mesh=bpy.data.meshes.new(left+'_MirroredApprovedC');mesh.from_pydata([(-v.x,v.y,v.z) for v in world],[],[list(reversed(f.vertices)) for f in src.data.polygons]);mesh.update()
 for m in src.data.materials:mesh.materials.append(m)
 obj=bpy.data.objects.new(left,mesh);s.collection.objects.link(obj);obj.matrix_world=Matrix.Identity(4)
 obj['control_ids']=[str(k).replace('EyeR','EyeL') for k in src['control_ids']]
 obj['mirror_source']=right;obj['mirror_plane']='world X=0';obj['source_approval_commit']=approved['approved_commit']
 obj['fit_stage']='left mirror trial / right C approved and unchanged';obj['mapping']='docs/bilateral-eye-fit-review.md'
 for a,b in zip(src.data.polygons,obj.data.polygons):b.use_smooth=a.use_smooth;b.material_index=a.material_index
 after=state();assert all(after[k]==value for k,value in before.items())
s.name='Bilateral_Eye_Fit_REVIEW';s.camera=s.objects['Sym_front'];s.render.resolution_x=s.render.resolution_y=1000;s.render.resolution_percentage=100;s.cycles.samples=32;s.cycles.use_denoising=False;s.cycles.device='CPU'
after=state();assert set(after)-set(before)=={'EyeL_OuterRing','EyeL_AnnularSupport'}
bpy.ops.wm.save_as_mainfile(filepath=str(TARGET));assert sha(SOURCE)==approved['source_sha256']
bpy.ops.wm.open_mainfile(filepath=str(TARGET));assert state()==after
for name,value in snapshot().items():assert digest(value)==approved['geometry_sha256'][name]
report={'source':str(SOURCE.relative_to(ROOT)),'source_sha256':sha(SOURCE),'prototype_sha256':sha(TARGET),'mirror_plane':'world X=0','new_objects':['EyeL_OuterRing','EyeL_AnnularSupport'],'existing_objects_unchanged':list(before),'source_state':before,'prototype_state':after,'reload_identical':True,'views':{}}
(OUT/'build-proof.json').write_text(json.dumps(report,indent=2)+'\n')
for view in ['front','left','right','oblique-left','oblique-right']:
 s=bpy.context.scene;s.camera=s.objects['Sym_'+view];bpy.context.view_layer.update();s.render.image_settings.file_format='PNG';s.render.filepath=str(OUT/(view+'.png'));assert not Path(s.render.filepath).exists()
 bpy.ops.render.render(write_still=True);assert state()==after
 report['views'][view]={'camera_matrix':[list(row) for row in s.camera.matrix_world],'ortho_scale':s.camera.data.ortho_scale,'resolution':[1000,1000],'png_sha256':sha(OUT/(view+'.png'))}
assert sha(TARGET)==report['prototype_sha256'];(OUT/'build-proof.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS: two left meshes added by world-X reflection; all existing meshes and approved masters unchanged')

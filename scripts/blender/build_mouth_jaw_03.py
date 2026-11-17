"""Extend only the rear chin; preserve nine other meshes and all front chin facets."""
import argparse,hashlib,json,sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_approved_head_front import snapshot,digest,PARTS
ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,default=ROOT/'artifacts/mouth-jaw-03')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
OUT=a.output_dir.resolve();assert OUT.is_relative_to(ROOT/'artifacts') or OUT.is_relative_to(ROOT/'outputs');OUT.mkdir(parents=True,exist_ok=True)
SOURCE=ROOT/'artifacts/mouth-jaw-02/zard-mouth-jaw-prototype-02.blend';TARGET=OUT/'zard-mouth-jaw-prototype-03.blend';assert not TARGET.exists(),'Preserve existing results'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def mesh_state():
 return {o.name:{'vertices':[list(v.co) for v in o.data.vertices],'faces':[list(f.vertices) for f in o.data.polygons],'matrix':[list(row) for row in o.matrix_world],'normals':[list(f.normal) for f in o.data.polygons],'materials':[m.name for m in o.data.materials],'modifiers':[(m.name,m.type) for m in o.modifiers]} for o in bpy.context.scene.objects if o.type=='MESH'}
source_hash=sha(SOURCE);assert source_hash==json.loads((SOURCE.parent/'artifact-hashes.json').read_text())['sha256'][SOURCE.name]
bpy.ops.wm.open_mainfile(filepath=str(SOURCE));s=bpy.context.scene;before=mesh_state();protected=snapshot()
manifest=json.loads((ROOT/'design/approved/head-front-complete.json').read_text())
for name,g in protected.items():assert digest(g)==manifest['parts'][name]['geometry_sha256']
o=s.objects['ChinArmor02'];verts=[v.co.copy() for v in o.data.vertices];ids=list(o['control_ids']);old_front={i:list(o.data.polygons[i].vertices) for i in [0,2,3,5]}
side=s.objects['RightWedgeArmor'];S03=side.matrix_world@side.data.vertices[list(side['control_ids']).index('S03R')].co
R=S03+Vector((-.020,0,-.020));U,K=verts[5],verts[6]
N=(K-U).cross(R-U)
# New lower rear knot rises from the unchanged K and lies in the rear plane.
Dy,Dz=.38,-1.99
Dx=U.x-(N.y*(Dy-U.y)+N.z*(Dz-U.z))/N.x
D=Vector((Dx,Dy,Dz))
verts[3]=Vector((-R.x,R.y,R.z));verts[7]=R
verts.extend([Vector((-D.x,D.y,D.z)),D]);ids.extend(['RearLowerL','RearLowerR'])
front=[[0,6,5],[5,6,10,7],[0,4,6],[0,1,2],[1,3,9,2],[0,2,4]]
edgeuses={}
for f in front:
 for i,j in zip(f,f[1:]+f[:1]):edgeuses.setdefault(tuple(sorted((i,j))),[]).append((i,j))
boundary=[es[0] for es in edgeuses.values() if len(es)==1]
faces=front+[[i,8,j] for i,j in boundary]
mesh=bpy.data.meshes.new('ChinArmor03_RearExtension');mesh.from_pydata([list(v) for v in verts],[],faces);mesh.update()
for mat in o.data.materials:mesh.materials.append(mat)
o.data=mesh;o.name='ChinArmor03';o['control_ids']=ids;o['stage']='prototype03 / rear chin extension only / review pending';o['mapping']='docs/mouth-jaw-03-review.md';o['reference_faces']='front polygons 0,2,3,5 unchanged; rear quads 1,4 extended; remaining faces close rear volume';o['reference_priority']='current user redline SIDE image; front shape fixed'
for f in mesh.polygons:f.use_smooth=False
# Check each preserved front position and each of the four front-facing facets.
for i in [0,1,2,4,5,6,8]:assert list(verts[i])==before['ChinArmor02']['vertices'][i]
for i,f in old_front.items():assert list(mesh.polygons[i].vertices)==f
now=mesh_state()
for name,g in before.items():
 if name!='ChinArmor02':assert now[name]==g
assert snapshot()==protected
s.name='MouthJaw03_REVIEW';s.camera=s.objects['MouthJaw02_front']
bpy.ops.wm.save_as_mainfile(filepath=str(TARGET));assert sha(SOURCE)==source_hash
bpy.ops.wm.open_mainfile(filepath=str(TARGET));assert mesh_state()==now and snapshot()==protected
report={'base_commit':'e62c90e8701d9304ede8cd05d8aacbb17e8e7bcf','source_sha256':source_hash,'prototype_sha256':sha(TARGET),'changed_mesh_only':'ChinArmor03 (from ChinArmor02)','locked_meshes':[n for n in before if n!='ChinArmor02'],'old_geometry':before['ChinArmor02'],'new_geometry':now['ChinArmor03'],'control_ids':ids,'fixed_old_vertex_indices':[0,1,2,4,5,6,8],'fixed_front_polygon_indices':[0,2,3,5],'rear_upper_right':list(R),'rear_lower_right':list(D),'parameters':{'rear_upper_offset_from_frozen_S03':[-.020,0,-.020],'rear_lower_Y':Dy,'rear_lower_Z':Dz,'rear_lower_X':'solved on unchanged-U/K/new-R plane','original_cameras_and_render_settings_preserved':True},'views':{}}
(OUT/'build-proof.json').write_text(json.dumps(report,indent=2)+'\n')
for view in ['front','right','oblique-right']:
 s=bpy.context.scene;s.camera=s.objects['MouthJaw02_'+view];s.render.filepath=str(OUT/(view+'.png'));s.render.image_settings.file_format='PNG';assert not Path(s.render.filepath).exists();bpy.ops.render.render(write_still=True);assert mesh_state()==now and snapshot()==protected
 report['views'][view]={'camera_matrix':[list(row) for row in s.camera.matrix_world],'ortho_scale':s.camera.data.ortho_scale,'resolution':[s.render.resolution_x,s.render.resolution_y],'png_sha256':sha(OUT/(view+'.png'))}
assert sha(TARGET)==report['prototype_sha256'];(OUT/'build-proof.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS: rear extension only; four front facets, insert/frame, and all seven approved parts fixed')

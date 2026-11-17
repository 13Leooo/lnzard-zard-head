"""Independent C-fit prototype. Change ONLY ring/support, never approved armor.
blender -b --disable-autoexec --threads 2 --python-exit-code 1 --python scripts/blender/build_right_eye_fit_prototype.py
"""
import argparse,hashlib,importlib.util,json,math,sys
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).resolve().parent))
from right_eye_fit_geometry import area,conform_cells,clip,bbox,overlaps
ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,default=ROOT/'artifacts/right-eye-fit-prototype-c')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
OUT=a.output_dir.resolve();assert OUT.is_relative_to(ROOT/'artifacts') or OUT.is_relative_to(ROOT/'outputs')
OUT.mkdir(parents=True,exist_ok=True)
TARGET=OUT/'zard-right-eye-fit-prototype-c.blend';assert not TARGET.exists(),'Existing prototype protected'
SOURCE=ROOT/'artifacts/face-armor-prototype-v3/zard-face-armor-prototype-03.blend'
HW=['EyeR_OuterRing','EyeR_AnnularSupport'];ARMOR=['CentralArmor','RightWedgeArmor','LeftWedgeArmor']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def state():
 return {o.name:{'vertices':[list(v.co) for v in o.data.vertices],'faces':[list(f.vertices) for f in o.data.polygons],'matrix':[list(r) for r in o.matrix_world],'normals':[list(f.normal) for f in o.data.polygons],'materials':[m.name for m in o.data.materials],'modifiers':[(m.name,m.type) for m in o.modifiers]} for o in bpy.context.scene.objects if o.type=='MESH'}
bpy.ops.wm.open_mainfile(filepath=str(SOURCE));s=bpy.context.scene;before=state();source_hash=sha(SOURCE)
n=Vector(json.loads((ROOT/'design/phase5b3/eye-placement.json').read_text())['support_facet']['normal']).normalized()
u=Vector((-n.y,n.x,0)).normalized();v=n.cross(u).normalized()
def uv(p):return (float(p.dot(u)),float(p.dot(v)))
av=[];af=[];tri_meta=[];patches=[]
for name in ARMOR:
 o=s.objects[name];o.data.calc_loop_triangles();off=len(av);av.extend([o.matrix_world@x.co for x in o.data.vertices])
 for t in o.data.loop_triangles:
  ids=[off+i for i in t.vertices];af.append(ids);tri_meta.append((name,t.polygon_index))
armor=BVHTree.FromPolygons(av,af,all_triangles=True)
raw={name:[s.objects[name].matrix_world@x.co for x in s.objects[name].data.vertices] for name in HW}
# Use whole source armor polygons reached by the original hardware footprint.
hit_polys=set()
for vs in raw.values():
 for x in vs:
  h,no,i,d=armor.ray_cast(x+n*3,-n,6);assert h is not None;hit_polys.add(tri_meta[i])
for index,ids in enumerate(af):
 if tri_meta[index] not in hit_polys:continue
 p0,p1,p2=[av[i] for i in ids];normal=(p1-p0).cross(p2-p0);den=normal.dot(n);assert den>0
 polygon=[uv(p0),uv(p1),uv(p2)]
 if area(polygon)<0:polygon.reverse()
 patches.append({'index':index,'uv':polygon,'height_coeff':[-normal.dot(u)/den,-normal.dot(v)/den,normal.dot(p0)/den],'armor':list(tri_meta[index])})
patch_by_id={p['index']:p for p in patches}
def height(x,y,index):
 aa,bb,cc=patch_by_id[index]['height_coeff'];return aa*x+bb*y+cc
surfaces={};parts={}
for name in HW:
 vs=raw[name];cells=[]
 for row in range(8):
  for j in range(96):
   k=(j+1)%96;cells.append([uv(vs[row*96+j]),uv(vs[row*96+k]),uv(vs[(row+1)*96+k]),uv(vs[(row+1)*96+j])])
 surface=conform_cells(cells,patches);surfaces[name]=surface
 # Assign one height per shared UV vertex, consistent across adjacent facets.
 heights=[None]*len(surface['uv'])
 for face,owner in zip(surface['faces'],surface['owners']):
  for i in face:
   h=height(*surface['uv'][i],owner)
   if heights[i] is not None:assert abs(heights[i]-h)<2e-6
   else:heights[i]=h
 top_offset=.045 if name==HW[0] else .020
 base_offset=.020 if name==HW[0] else 0.0
 verts=[]
 for offset in [top_offset,base_offset]:
  verts += [list(u*x+v*y+n*(h+offset)) for (x,y),h in zip(surface['uv'],heights)]
 count=len(heights);faces=[];regions=[];owners=[]
 for region,offset in [('top',0),('base',count)]:
  for f,owner in zip(surface['faces'],surface['owners']):
   faces.append([i+offset for i in (f if region=='top' else list(reversed(f)))]);regions.append(region);owners.append(owner)
 for x,y in surface['boundary']:
  faces.append([x,x+count,y+count,y]);regions.append('wall');owners.append(-1)
 mesh=bpy.data.meshes.new(name+'_ConformingFitC');mesh.from_pydata(verts,[],faces);mesh.update()
 o=s.objects[name]
 for mat in o.data.materials:mesh.materials.append(mat)
 o.data=mesh;o['fit_stage']='C fit prototype / armor fixed / conforming seat and ring-support contact'
 o['control_ids']=[f'FIT_C_{name}_{layer}_{i:04d}' for layer in ['TOP','BASE'] for i in range(count)]
 o['mapping']='docs/right-eye-fit-prototype-c-review.md'
 if 'radial_subdivisions' in o:del o['radial_subdivisions']
 o['source_footprint_radial_rows']=9
 o['topology']='armor-facet-clipped annulus; not the old uniform radial grid'
 for poly in mesh.polygons:poly.use_smooth=False
 parts[name]={'regions':regions,'owner_armor_triangle':owners,'surface_uv':surface['uv'],'surface_faces':surface['faces'],'surface_owners':surface['owners'],'top_offset':top_offset,'base_offset':base_offset,'max_cell_area_error':surface['max_cell_area_error']}
 # Closed oriented torus: all edges 2-sided, no gaps or T junctions.
 edgeuses={}
 for face in faces:
  for x,y in zip(face,face[1:]+face[:1]):edgeuses.setdefault(tuple(sorted((x,y))),[]).append((x,y))
 assert all(len(es)==2 and es[0]==tuple(reversed(es[1])) for es in edgeuses.values()),name
 assert len(verts)-len(edgeuses)+len(faces)==0
 parts[name]['topology']={'vertices':len(verts),'edges':len(edgeuses),'polygons':len(faces),'boundary_edges':0,'nonmanifold_edges':0,'Euler':0}
# Continuous UV coverage: the support top must cover all ring bottom area.
r=surfaces[HW[0]];q=surfaces[HW[1]];support_faces=[([q['uv'][i] for i in f],bbox([q['uv'][i] for i in f])) for f in q['faces']]
ring_area=0;covered=0;max_area_error=0
for f in r['faces']:
 polygon=[r['uv'][i] for i in f];bounds=bbox(polygon);ar=abs(area(polygon));total=0
 for other,bb in support_faces:
  if overlaps(bounds,bb):
   cut=clip(polygon,other)
   if len(cut)>=3:total+=abs(area(cut))
 assert abs(total-ar)<2e-9,(ar,total,'ring contact footprint not covered')
 ring_area+=ar;covered+=total;max_area_error=max(max_area_error,abs(total-ar))
after=state();assert set(before)==set(after)
assert all(before[k]==after[k] for k in before if k not in HW)
s.name='RightEye_Fit_C_REVIEW';s.camera=s.objects['Sym_oblique-right'];s.render.resolution_x=s.render.resolution_y=1000;s.render.resolution_percentage=100;s.cycles.samples=32;s.cycles.use_denoising=False;s.cycles.device='CPU'
bpy.ops.wm.save_as_mainfile(filepath=str(TARGET));assert sha(SOURCE)==source_hash
bpy.ops.wm.open_mainfile(filepath=str(TARGET));assert state()==after
report={'source_sha256':source_hash,'prototype_sha256':sha(TARGET),'source':str(SOURCE.relative_to(ROOT)),'only_modified_objects':HW,'approved_armor_unchanged':True,'source_state':before,'prototype_state':after,'normal':list(n),'basis_u':list(u),'basis_v':list(v),'armor_patches':patches,'parts':parts,'contact_uv_area':ring_area,'contact_uv_area_covered':covered,'contact_uv_max_area_error':max_area_error,'views':{}}
# Output metadata before renders so independent verification can inspect the saved mesh.
(OUT/'build-proof.json').write_text(json.dumps(report,indent=2)+'\n')
for view in ['front','right','oblique-right']:
 s=bpy.context.scene;s.camera=s.objects['Sym_'+view];s.render.image_settings.file_format='PNG';s.render.filepath=str(OUT/(view+'.png'));assert not Path(s.render.filepath).exists()
 bpy.ops.render.render(write_still=True);assert state()==after
 report['views'][view]={'camera_matrix':[list(row) for row in s.camera.matrix_world],'ortho_scale':s.camera.data.ortho_scale,'resolution':[1000,1000],'png_sha256':sha(OUT/(view+'.png'))}
assert sha(TARGET)==report['prototype_sha256'];(OUT/'build-proof.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS: independent C-fit file, conforming closed hardware, 100% UV contact footprint, armor unchanged')

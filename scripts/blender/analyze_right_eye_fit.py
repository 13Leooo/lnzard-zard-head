"""Read-only fit study. Numerical arrays only; no Blender object edits or saves."""
import hashlib,json,math,subprocess
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'artifacts/right-eye-fit-study'
SOURCE=ROOT/'artifacts/face-armor-prototype-v3/zard-face-armor-prototype-03.blend'
BASE='0fed4a1d244522e3df4e3ef09f42207ca6470ffd'
ARMOR=['CentralArmor','RightWedgeArmor','LeftWedgeArmor'];HW=['EyeR_OuterRing','EyeR_AnnularSupport']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def state():
 return {o.name:{'vertices':[list(v.co) for v in o.data.vertices],'faces':[list(p.vertices) for p in o.data.polygons],'matrix':[list(r) for r in o.matrix_world]} for o in bpy.context.scene.objects if o.type=='MESH'}
def data(name):
 o=bpy.context.scene.objects[name];o.data.calc_loop_triangles()
 return [o.matrix_world@v.co for v in o.data.vertices],[list(t.vertices) for t in o.data.loop_triangles]
def make(vs,fs):return BVHTree.FromPolygons(vs,fs,all_triangles=True)
bpy.ops.wm.open_mainfile(filepath=str(SOURCE));s=bpy.context.scene;before=state();source_hash=sha(SOURCE)
av,af,owners,polygons=[],[],[],[]
for name in ARMOR:
 vs,fs=data(name);off=len(av);av+=vs;af += [[i+off for i in f] for f in fs]
 owners += [name]*len(fs)
 polygons += [t.polygon_index for t in bpy.context.scene.objects[name].data.loop_triangles]
armor=make(av,af);nf=Vector(json.loads((ROOT/'design/phase5b3/eye-placement.json').read_text())['support_facet']['normal'])
raw={name:data(name) for name in HW}
def gap(p):
 hit,n,idx,d=armor.ray_cast(p+nf*3,-nf,6)
 assert hit is not None,'Footprint leaves approved armor'
 return d-3,idx

def metrics(vs,fs):
 values=[];loc=[]
 for t in fs:
  pts=[vs[i] for i in t]
  for p in pts+[(pts[0]+pts[1])/2,(pts[1]+pts[2])/2,(pts[2]+pts[0])/2,sum(pts,Vector())/3]:
   g,idx=gap(p);values.append(g);loc.append((g,list(p),owners[idx],idx))
 pairs=armor.overlap(make(vs,fs));counts={n:0 for n in ARMOR}
 poly_counts={}
 for i,j in pairs:
  counts[owners[i]]+=1
  k=owners[i]+':polygon'+str(polygons[i]);poly_counts[k]=poly_counts.get(k,0)+1
 return {'samples':len(values),'min_signed_gap':min(values),'max_signed_gap':max(values),
         'negative_samples':sum(g<0 for g in values),'negative_over_0_002_samples':sum(g<-.002 for g in values),
         'triangle_intersection_pairs':len(pairs),'intersections_by_armor':counts,
         'intersections_by_polygon':poly_counts,'deepest_sample':min(loc,key=lambda a:a[0])}
base_metrics={n:metrics(*raw[n]) for n in HW}
# Separate top and base to test whether support-only change could clear the visible ring.
vertex_info={};points={}
for name,(vs,fs) in raw.items():
 half=len(vs)//2;records=[]
 for i,v in enumerate(vs):
  g,idx=gap(v);records.append({'index':i,'xyz':list(v),'gap':g,'armor':owners[idx],
                            'layer':'top' if i<half else 'base','angular_sector':i%96})
 vertex_info[name]=records
 points[name]={'top_min_gap':min(r['gap'] for r in records[:half]),
               'base_min_gap':min(r['gap'] for r in records[half:]),
               'top_negative_vertices':sum(r['gap']<0 for r in records[:half]),
               'base_negative_vertices':sum(r['gap']<0 for r in records[half:]),
               'affected_sector_indices':sorted({r['angular_sector'] for r in records if r['gap']<-.002}),
               'penetrating_vertex_bbox':[[min(r['xyz'][k] for r in records if r['gap']<-.002),max(r['xyz'][k] for r in records if r['gap']<-.002)] for k in range(3)]}
# A: move both existing parts as one rigid pair. Provisional relative clearance 0.005.
tA=max(-v['min_signed_gap'] for v in base_metrics.values())+.005
# B: move ring only enough for provisional 0.015 ring clearance; support not redesigned here.
tB=-base_metrics[HW[0]]['min_signed_gap']+.015
candidates={
 'A_rigid_pair':{n:[v+nf*tA for v in raw[n][0]] for n in HW},
 'B_ring_lift_support_pending':{HW[0]:[v+nf*tB for v in raw[HW[0]][0]],HW[1]:raw[HW[1]][0]},
 'C_local_surface_following':{}
}
# C: same UV footprint, numerical lift only where approved surface differs.
# Ring offsets restored over CURRENT armor. Support top targets ring-base
# height 0.020 (nominal contact), not the old intentional 0.002 overlap.
# Support bottom uses exploratory 0.002 clearance. No mesh datablock touched.
for name,(vs,fs) in raw.items():
 half=len(vs)//2;target=[]
 for i,v in enumerate(vs):
  g,_=gap(v)
  target_gap=(.045 if i<half else .020) if name==HW[0] else (.020 if i<half else .002)
  target.append(v+nf*(target_gap-g))
 candidates['C_local_surface_following'][name]=target
# Contact-only sensitivity test: remove C's provisional underside clearance.
# This tests whether vertex projection alone can seat the support on a crease.
candidates['C0_zero_clearance_seat']={}
for name,vs in candidates['C_local_surface_following'].items():
 half=len(vs)//2
 candidates['C0_zero_clearance_seat'][name]=[v-nf*.002 if name==HW[1] and i>=half else v.copy() for i,v in enumerate(vs)]
results={}
for label,arrays in candidates.items():
 result={'parts':{},'projection_max_change_px':{},'numerical_only':True}
 for name,vs in arrays.items():
  old,fs=raw[name];ds=[(v-w).length for v,w in zip(vs,old)]
  half=len(vs)//2
  axial=[(vs[i]-old[i]).dot(nf) for i in range(len(vs))]
  tangent=max(((v-w)-nf*((v-w).dot(nf))).length for v,w in zip(vs,old))
  assert tangent<1e-6
  thickness=[(vs[i]-vs[i+half]).dot(nf) for i in range(half)]
  result['parts'][name]={'tangential_max_change':tangent,'axial_min_change':min(axial),'axial_max_change':max(axial),'top_base_axial_thickness_min':min(thickness),'top_base_axial_thickness_max':max(thickness),'vertices_moved_over_1e_5':sum(d>1e-5 for d in ds),'max_vertex_displacement':max(ds),'mean_vertex_displacement':sum(ds)/len(ds),'metrics':metrics(vs,fs)}
 # Ring-to-support bottom sample gaps, using unchanged part topology in numerical arrays.
 support=make(arrays[HW[1]],raw[HW[1]][1]);vals=[];missing=0
 ring=arrays[HW[0]];half=len(ring)//2
 for q in ring[half:]:
  h,n,i,d=support.ray_cast(q+nf*3,-nf,6)
  if h is None:missing+=1
  else:vals.append(d-3)
 result['ring_base_to_support']={'vertex_samples':half,'missing':missing,'min_gap':min(vals) if vals else None,'max_gap':max(vals) if vals else None,'negative_means_overlap':True}
 for view in ['front','oblique-right','right']:
  s.camera=s.objects['Sym_'+view];bpy.context.view_layer.update();changes=[]
  for v,w in zip(arrays[HW[0]],raw[HW[0]][0]):
   p=world_to_camera_view(s,s.camera,v);q=world_to_camera_view(s,s.camera,w);changes.append(math.hypot(p.x-q.x,p.y-q.y)*1000)
  result['projection_max_change_px'][view]=max(changes)
 results[label]=result
# Export projections of baseline and virtual ring rims; no virtual mesh is saved.
views={}
for view in ['front','oblique-right','right']:
 s.camera=s.objects['Sym_'+view];bpy.context.view_layer.update()
 def project(v):
  q=world_to_camera_view(s,s.camera,v);return [q.x*1000,(1-q.y)*1000]
 layers={}
 for name,(vs,fs) in raw.items():
  layers[name]={'vertices':[project(v) for v in vs],
                'negative_vertex_indices':[r['index'] for r in vertex_info[name] if r['gap']<-.002],
                'top_outer_rim':[project(v) for v in vs[:96]]}
 virtual={label:{name:[project(v) for v in vs[:96]] for name,vs in parts.items()} for label,parts in candidates.items()}
 views[view]={'hardware':layers,'virtual_rims':virtual,'camera_matrix':[list(row) for row in s.camera.matrix_world],'ortho_scale':s.camera.data.ortho_scale}
assert state()==before and sha(SOURCE)==source_hash
# Check all baseline tracked files unchanged, not merely the approved file.
protected=[]
for entry in subprocess.check_output(['git','ls-tree','-r','-z',BASE],cwd=ROOT).split(b'\0'):
 if not entry:continue
 meta,rel=entry.split(b'\t',1);path=rel.decode();blob=meta.split()[2].decode();content=(ROOT/path).read_bytes()
 assert content==subprocess.check_output(['git','cat-file','blob',blob],cwd=ROOT),path
 protected.append({'path':path,'sha256':hashlib.sha256(content).hexdigest()})
report={'base_commit':BASE,'source':str(SOURCE.relative_to(ROOT)),'source_sha256':source_hash,
        'mode':'analysis only; numerical what-if arrays; no bpy mesh edits, no object transforms, no blend save, no new parts',
        'normal':list(nf),'units':'relative; all clearances exploratory, not manufacturing tolerances',
        'baseline':base_metrics,'vertex_locations':points,'rigid_translation_A':tA,'rigid_translation_B':tB,
        'candidates':results,'views':views,'all_scene_meshes_unchanged':True,'all_baseline_files_unchanged':len(protected)}
OUT.mkdir(parents=True,exist_ok=True)
(OUT/'analysis.json').write_text(json.dumps(report,indent=2)+'\n')
(OUT/'penetrating-vertices.json').write_text(json.dumps(vertex_info,indent=2)+'\n')
(OUT/'protected-baseline.json').write_text(json.dumps({'base_commit':BASE,'files':protected},indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['views']},indent=2))

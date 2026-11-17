"""Rear-only extension audit, preserving mouth/frame, front chin and approved seven."""
import hashlib,json,math,subprocess,sys
from pathlib import Path
from itertools import combinations
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_approved_head_front import verify,PARTS
from mouth_collision_geometry import *
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'artifacts/mouth-jaw-03'
SOURCE=ROOT/'artifacts/mouth-jaw-02/zard-mouth-jaw-prototype-02.blend';TARGET=OUT/'zard-mouth-jaw-prototype-03.blend'
BASE='e62c90e8701d9304ede8cd05d8aacbb17e8e7bcf';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def object_state(o):
 deps=bpy.context.evaluated_depsgraph_get();e=o.evaluated_get(deps);m=e.to_mesh()
 try:return {'vertices':[list(v.co) for v in o.data.vertices],'faces':[list(f.vertices) for f in o.data.polygons],'matrix':[list(row) for row in o.matrix_world],'normals':[list(p.normal) for p in o.data.polygons],'smooth':[p.use_smooth for p in o.data.polygons],'materials':[m.name for m in o.data.materials],'modifiers':[(m.name,m.type) for m in o.modifiers],'evaluated_vertices':[list(e.matrix_world@v.co) for v in m.vertices],'evaluated_faces':[list(p.vertices) for p in m.polygons]}
 finally:e.to_mesh_clear()
def material_state(mat):
 nodes=[]
 for node in mat.node_tree.nodes:
  values=[]
  for sock in node.inputs:
   if not hasattr(sock,'default_value'):continue
   value=sock.default_value
   try:value=list(value)
   except TypeError:pass
   if isinstance(value,(str,int,float,bool,list)):values.append([sock.name,value])
  nodes.append([node.name,node.type,values])
 return {'nodes':nodes,'links':[(l.from_node.name,l.from_socket.name,l.to_node.name,l.to_socket.name) for l in mat.node_tree.links]}
bpy.ops.wm.open_mainfile(filepath=str(SOURCE));old_scene=bpy.context.scene
locked=PARTS+['MouthMesh02','MouthFrame02'];old={n:object_state(old_scene.objects[n]) for n in locked};materials={n:material_state(old_scene.objects[n].data.materials[0]) for n in ['MouthMesh02','MouthFrame02']}
old_chin=object_state(old_scene.objects['ChinArmor02']);old_views={}
for view in ['front','right','oblique-right']:
 old_scene.camera=old_scene.objects['MouthJaw02_'+view];bpy.context.view_layer.update();pixels=[]
 for v in old_scene.objects['ChinArmor02'].data.vertices:
  q=world_to_camera_view(old_scene,old_scene.camera,v.co);pixels.append([q.x*1000,(1-q.y)*1000])
 old_views[view]=pixels
protection=verify(TARGET);(OUT/'approval-protection.json').write_text(json.dumps(protection,indent=2)+'\n');s=bpy.context.scene
for name,value in old.items():assert object_state(s.objects[name])==value,name
for name,value in materials.items():assert material_state(s.objects[name].data.materials[0])==value,name
assert {o.name for o in s.objects if o.type=='MESH'}==set(locked)|{'ChinArmor03'}
proof=json.loads((OUT/'build-proof.json').read_text());assert sha(TARGET)==proof['prototype_sha256'] and sha(SOURCE)==proof['source_sha256']
o=s.objects['ChinArmor03'];state=object_state(o)
for i in proof['fixed_old_vertex_indices']:assert state['vertices'][i]==old_chin['vertices'][i]
for i in proof['fixed_front_polygon_indices']:
 assert state['faces'][i]==old_chin['faces'][i]
 assert state['normals'][i]==old_chin['normals'][i]
assert state['matrix']==old_chin['matrix'] and state['materials']==old_chin['materials']
world=lambda name:[tuple(s.objects[name].matrix_world@v.co) for v in s.objects[name].data.vertices]
def tris(name):
 obj=s.objects[name];obj.data.calc_loop_triangles();return [[tuple(obj.matrix_world@obj.data.vertices[i].co) for i in t.vertices] for t in obj.data.loop_triangles]
def tree(ts):
 vs=[];fs=[]
 for t in ts:fs.append([len(vs),len(vs)+1,len(vs)+2]);vs.extend(t)
 return BVHTree.FromPolygons(vs,fs,all_triangles=True)
vs=world('ChinArmor03');ts=tris('ChinArmor03');fixed_tris={name:tris(name) for name in locked}
mirror=lambda p:(-p[0],p[1],p[2]);mirror_error=max(min(dist(mirror(p),q) for q in vs) for p in vs);assert mirror_error==0
face_set={cyclic([vs[i] for i in f.vertices]) for f in o.data.polygons}
assert all(cyclic([mirror(vs[i]) for i in reversed(f.vertices)]) in face_set for f in o.data.polygons)
edges={}
for f in o.data.polygons:
 ids=list(f.vertices)
 for i,j in zip(ids,ids[1:]+ids[:1]):edges.setdefault(tuple(sorted((i,j))),[]).append((i,j))
assert all(len(es)==2 and es[0]==tuple(reversed(es[1])) for es in edges.values())
assert len(vs)-len(edges)+len(o.data.polygons)==2
volume=sum(dot(t[0],cross(t[1],t[2]))/6 for t in ts);assert volume>0
self_cross=[]
for i,j in combinations(range(len(ts)),2):
 points,ar=intersection(ts[i],ts[j]);shared=[p for p in ts[i] if any(dist(p,q)<1e-7 for q in ts[j])]
 for p in points:
  if not(any(dist(p,q)<EPS for q in shared) or any(point_segment(p,x,y)<EPS for x,y in combinations(shared,2))):self_cross.append([i,j,p])
 if ar>1e-9:self_cross.append([i,j,'coplanar overlap',ar])
assert not self_cross,self_cross
# One allowed frame contact remains exactly the same back edge as prototype02.
M,UL,U=vs[0],vs[1],vs[5]
def allowed(p):return min(point_segment(p,M,UL),point_segment(p,M,U))<EPS
collisions={};errors=[];ct=tree(ts)
for name,ft in fixed_tris.items():
 pairs=ct.overlap(tree(ft));records=[];bad=[]
 # Exhaustive new-chin/frame pairs include boundary contacts ignored by BVH.
 testpairs=[(i,j) for i in range(len(ts)) for j in range(len(ft))] if name in ['MouthFrame02','MouthMesh02'] else pairs
 for i,j in testpairs:
  pts,ar=intersection(ts[i],ft[j])
  if not pts:continue
  records.append([i,j])
  for p in pts:
   if name!='MouthFrame02' or not allowed(p):bad.append([i,j,list(p)])
 if bad:errors.append([name,bad[:6]])
 collisions[name]={'raw_bvh_pairs':len(pairs),'triangle_contacts':len(records),'unexpected_intersections':len(bad),'unexpected_examples':bad[:6]}
# Volume probes rule out containment in either unchanged insert or frame.
probes={}
B=vs[8]
for i in range(6):
 ps=[vs[j] for j in o.data.polygons[i].vertices];center=tuple(sum(p[k] for p in ps)/len(ps) for k in range(3));p=add(mul(center,.75),mul(B,.25));assert inside_volume(p,ts);probes[i]=p
containment={}
for name in ['MouthMesh02','MouthFrame02']:
 ft=fixed_tris[name];count=sum(inside_volume(p,ft) for p in probes.values());containment[name]=count
 if count:errors.append([name,'jaw inside fixed volume',count])
 for t in ft[:2]:
  center=tuple(sum(p[k] for p in t)/3 for k in range(3));p=add(center,(0,.009,0))
  if inside_volume(p,ft) and inside_volume(p,ts):errors.append([name,'fixed volume inside chin'])
# The extended lower contour rises rearward from the preserved front low tip.
chain=[4,6,10,7]
assert all(vs[j][1]>vs[i][1] and vs[j][2]>vs[i][2] for i,j in zip(chain,chain[1:]))
planarity=0
for idx in [1,4]:
 f=o.data.polygons[idx];p=vs[f.vertices[0]];nn=tuple(f.normal)
 planarity=max(planarity,max(abs(dot(sub(vs[i],p),nn)) for i in f.vertices))
assert planarity<EPS
angle=math.degrees(o.data.polygons[0].normal.angle(o.data.polygons[1].normal))
views={}
for view in ['front','right','oblique-right']:
 s.camera=s.objects['MouthJaw02_'+view];bpy.context.view_layer.update();pixels=[]
 for p in vs:
  q=world_to_camera_view(s,s.camera,Vector(p));pixels.append([q.x*1000,(1-q.y)*1000])
 delta=max(math.dist(pixels[i],old_views[view][i]) for i in [0,1,2,4,5,6,8]);assert delta==0
 views[view]={'pixels':pixels,'before_pixels':old_views[view],'edges':[list(e.vertices) for e in o.data.edges],'unchanged_front_projection_delta_px':delta}
files=[]
for entry in subprocess.check_output(['git','ls-tree','-r','-z',BASE],cwd=ROOT).split(b'\0'):
 if not entry:continue
 meta,rel=entry.split(b'\t',1);name=rel.decode();data=(ROOT/name).read_bytes();blob=meta.split()[2].decode();assert data==subprocess.check_output(['git','cat-file','blob',blob],cwd=ROOT),name
 files.append({'path':name,'sha256':hashlib.sha256(data).hexdigest()})
report={'base_commit':BASE,'source_sha256':sha(SOURCE),'prototype_sha256':sha(TARGET),'approved_seven_guard':'PASS','unchanged_meshes':locked,'unchanged_insert_frame_material_nodes':True,'front_vertices_fixed':proof['fixed_old_vertex_indices'],'front_polygons_fixed':proof['fixed_front_polygon_indices'],'topology':{'vertices':len(vs),'polygons':len(o.data.polygons),'triangles':len(ts),'Euler':2,'boundary_or_nonmanifold_edges':0,'signed_volume':volume},'mirror_error':mirror_error,'self_intersections':self_cross,'part_collisions':collisions,'containment_checks':containment,'unexpected_interference':errors,'rear_quad_planarity_error':planarity,'middle_crease_angle_deg':angle,'lower_contour_rises_rearward':{'vertex_chain':chain,'points':[vs[i] for i in chain]},'rear_extension':{'upper_Y':vs[7][1]-old_chin['vertices'][7][1],'lower_knot_Y_from_old_knee':vs[10][1]-old_chin['vertices'][6][1]},'views':views,'all_baseline_files_unchanged':len(files),'epsilon_relative_units':EPS,'status':'chin prototype03 pending review; appearance only'}
(OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');(OUT/'protected-baseline.json').write_text(json.dumps({'base_commit':BASE,'all_bytes_unchanged':True,'count':len(files),'files':files},indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='views'},indent=2));assert not errors,errors

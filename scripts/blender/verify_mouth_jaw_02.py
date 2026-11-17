"""Saved-mesh symmetry, topology and complete triangle-contact classification."""
import hashlib,json,math,subprocess,sys
from pathlib import Path
from itertools import combinations
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_approved_head_front import verify,PARTS
from right_eye_fit_geometry import clip,area
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'artifacts/mouth-jaw-02';TARGET=OUT/'zard-mouth-jaw-prototype-02.blend'
BASE='5afa2807fa52d6a181ed0c1c7a3f651067358ce7';EPS=3e-6
NEW=['MouthMesh02','MouthFrame02','ChinArmor02'];sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
protection=verify(TARGET);(OUT/'approval-protection.json').write_text(json.dumps(protection,indent=2)+'\n');s=bpy.context.scene
proof=json.loads((OUT/'build-proof.json').read_text());assert sha(TARGET)==proof['prototype_sha256']
assert {o.name for o in s.objects if o.type=='MESH'}==set(PARTS)|set(NEW)
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def mul(a,t):return tuple(x*t for x in a)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def length(v):return math.sqrt(dot(v,v))
def dist(a,b):return length(sub(a,b))
def tri_normal(t):return cross(sub(t[1],t[0]),sub(t[2],t[0]))
def point_segment(p,a,b):
 d=sub(b,a);t=max(0,min(1,dot(sub(p,a),d)/dot(d,d)));return dist(p,add(a,mul(d,t)))
def tris(name):
 o=s.objects[name];o.data.calc_loop_triangles();return [[tuple(o.matrix_world@o.data.vertices[i].co) for i in t.vertices] for t in o.data.loop_triangles]
def world(name):
 o=s.objects[name];return [tuple(o.matrix_world@v.co) for v in o.data.vertices]
def tree(ts):
 vv=[];ff=[]
 for t in ts:ff.append([len(vv),len(vv)+1,len(vv)+2]);vv.extend(t)
 return BVHTree.FromPolygons(vv,ff,all_triangles=True)
def bbox(t):return [(min(p[k] for p in t),max(p[k] for p in t)) for k in range(3)]
def can_meet(a,b):return all(x[0]<=y[1]+EPS and y[0]<=x[1]+EPS for x,y in zip(bbox(a),bbox(b)))
def inside_triangle(p,t,n):
 return all(dot(cross(sub(b,a),sub(p,a)),n)>=-EPS*length(sub(b,a))*length(n) for a,b in zip(t,t[1:]+t[:1]))
def intersection(a,b):
 if not can_meet(a,b):return [],0
 na,nb=tri_normal(a),tri_normal(b);la,lb=length(na),length(nb);assert min(la,lb)>1e-12
 da=[dot(sub(p,b[0]),nb)/lb for p in a];db=[dot(sub(p,a[0]),na)/la for p in b]
 if min(da)>EPS or max(da)<-EPS or min(db)>EPS or max(db)<-EPS:return [],0
 if max(abs(x) for x in da+db)<=EPS:
  drop=max(range(3),key=lambda k:abs(na[k]));axes=[k for k in range(3) if k!=drop]
  project=lambda p:(p[axes[0]],p[axes[1]])
  pa=[project(p) for p in a];pb=[project(p) for p in b]
  if area(pa)<0:pa.reverse()
  if area(pb)<0:pb.reverse()
  polygon=clip(pa,pb);pts=[]
  for x,y in polygon:
   p=[0.,0.,0.];p[axes[0]]=x;p[axes[1]]=y;p[drop]=a[0][drop]-(na[axes[0]]*(x-a[0][axes[0]])+na[axes[1]]*(y-a[0][axes[1]]))/na[drop];pts.append(tuple(p))
  return pts,abs(area(polygon))*la/abs(na[drop]) if len(polygon)>=3 else 0
 points=[]
 for source,target,n,ln in [(a,b,nb,lb),(b,a,na,la)]:
  for p,q in zip(source,source[1:]+source[:1]):
   dp=dot(sub(p,target[0]),n)/ln;dq=dot(sub(q,target[0]),n)/ln
   if abs(dp)<=EPS and inside_triangle(p,target,n):points.append(p)
   if dp*dq<0:
    x=add(p,mul(sub(q,p),dp/(dp-dq)))
    if inside_triangle(x,target,n):points.append(x)
 unique=[]
 for p in points:
  if not any(dist(p,q)<1e-7 for q in unique):unique.append(p)
 return unique,0

def inside_volume(p,ts):
 angle=0
 for t in ts:
  a,b,c=[sub(q,p) for q in t];la,lb,lc=length(a),length(b),length(c)
  angle+=2*math.atan2(dot(a,cross(b,c)),la*lb*lc+dot(a,b)*lc+dot(b,c)*la+dot(c,a)*lb)
 return abs(angle)>2*math.pi

def cyclic(f):return min(tuple(f[i:]+f[:i]) for i in range(len(f)))
alltri={name:tris(name) for name in PARTS+NEW};alltrees={name:tree(ts) for name,ts in alltri.items()};stats={};self_errors=[]
for name in NEW:
 o=s.objects[name];vs=world(name);fset={cyclic([vs[i] for i in p.vertices]) for p in o.data.polygons}
 mirror=lambda p:(-p[0],p[1],p[2]);error=max(min(dist(mirror(p),q) for q in vs) for p in vs);assert error==0
 assert all(cyclic([mirror(vs[i]) for i in reversed(p.vertices)]) in fset for p in o.data.polygons)
 edges={}
 for f in o.data.polygons:
  ids=list(f.vertices)
  for i,j in zip(ids,ids[1:]+ids[:1]):edges.setdefault(tuple(sorted((i,j))),[]).append((i,j))
 assert all(len(es)==2 and es[0]==tuple(reversed(es[1])) for es in edges.values())
 volume=sum(dot(t[0],cross(t[1],t[2]))/6 for t in alltri[name]);assert volume>0
 assert all(length(tri_normal(t))>1e-10 for t in alltri[name])
 for i,j in combinations(range(len(alltri[name])),2):
  a,b=alltri[name][i],alltri[name][j];points,overlap=intersection(a,b)
  if not points:continue
  shared=[p for p in a if any(dist(p,q)<1e-7 for q in b)]
  for p in points:
   allowed=any(dist(p,q)<=EPS for q in shared) or any(point_segment(p,x,y)<=EPS for x,y in combinations(shared,2))
   if not allowed:self_errors.append([name,i,j,p])
  if overlap>1e-9:self_errors.append([name,i,j,'coplanar area overlap',overlap])
 stats[name]={'vertices':len(vs),'polygons':len(o.data.polygons),'triangles':len(alltri[name]),'Euler':len(vs)-len(edges)+len(o.data.polygons),'boundary_or_nonmanifold_edges':0,'signed_volume':volume,'mirror_error':error,'bbox':bbox(vs)}
assert not self_errors,self_errors
# Mesh insert and frame meet on the insert's extruded perimeter, not its front area.
inner=[tuple(v) for v in proof['inner_mouth_points']];th=.018
outer=[tuple(v) for v in proof['outer_mouth_points']];M=outer[2];U=outer[3];UL=outer[1]
def panel_frame_interface(p):
 for a,b in zip(inner,inner[1:]+inner[:1]):
  dx=b[0]-a[0];dz=b[2]-a[2];t=((p[0]-a[0])*dx+(p[2]-a[2])*dz)/(dx*dx+dz*dz)
  if -1e-6<=t<=1+1e-6:
   q=add(a,mul(sub(b,a),t))
   if abs(p[0]-q[0])<EPS and abs(p[2]-q[2])<EPS and -EPS<=p[1]-q[1]<=th+EPS:return True
 return False
def frame_chin_interface(p):
 back_M=add(M,(0,th,0));back_U=add(U,(0,th,0));back_UL=add(UL,(0,th,0))
 return min(point_segment(p,back_M,back_U),point_segment(p,back_M,back_UL))<EPS
relations={};errors=[]
for a,b in combinations(NEW,2):
 contact=0;overlap_area=0;unexpected=[]
 for i,t in enumerate(alltri[a]):
  for j,q in enumerate(alltri[b]):
   points,ar=intersection(t,q)
   if not points:continue
   contact+=1;overlap_area+=ar
   for p in points:
    allowed=panel_frame_interface(p) if {a,b}=={'MouthMesh02','MouthFrame02'} else frame_chin_interface(p) if {a,b}=={'MouthFrame02','ChinArmor02'} else False
    if not allowed:unexpected.append([i,j,list(p)])
 relations[a+'/'+b]={'triangle_contacts':contact,'coplanar_contact_area_sum':overlap_area,'unexpected_crossings':len(unexpected),'unexpected_examples':unexpected[:8]}
 if unexpected:errors.append([a,b,len(unexpected),unexpected[:3]])
# All new parts versus each immutable part. No intentional upper contact: 0.020 offset.
upper={}
for a in NEW:
 for b in PARTS:
  pairs=alltrees[a].overlap(alltrees[b]);crossings=[]
  for i,j in pairs:
   pts,ar=intersection(alltri[a][i],alltri[b][j])
   if pts:crossings.append([i,j,[list(p) for p in pts]])
  zgap=min(p[2] for p in world(b))-max(p[2] for p in world(a))
  upper[a+'/'+b]={'raw_bvh_pairs':len(pairs),'actual_triangle_crossings':len(crossings),'global_Z_clearance_lower_bound':zgap if zgap>0 else None,'examples':crossings[:5]}
  if crossings:errors.append([a,b,len(crossings),crossings[:2]])
# Interior sample checks exclude hidden containment without surface crossings.
interiors={}
for name in NEW:
 o=s.objects[name];points=[]
 for f in o.data.polygons:
  if name=='ChinArmor02' and f.index>=6:continue
  if name!='ChinArmor02' and f.index>=(2 if name=='MouthMesh02' else 4):continue
  ps=[tuple(o.matrix_world@o.data.vertices[i].co) for i in f.vertices];center=tuple(sum(p[k] for p in ps)/len(ps) for k in range(3))
  p=add(center,(0,.009,0)) if name!='ChinArmor02' else add(mul(center,.75),mul(tuple(proof['parameters']['chin_hidden_closure']),.25))
  assert inside_volume(p,alltri[name]),(name,'interior probe not inside own mesh',p)
  points.append(p)
 interiors[name]=points
containment={}
for a,b in combinations(NEW,2):
 count=sum(inside_volume(p,alltri[b]) for p in interiors[a])+sum(inside_volume(p,alltri[a]) for p in interiors[b]);containment[a+'/'+b]=count
 if count:errors.append([a,b,'interior containment samples',count])
# Depth and reference face folds must be physical, not drawn lines.
ch=s.objects['ChinArmor02'];vv=world('ChinArmor02');crease=[]
for i,j in [(0,1),(0,2),(2,5)]:crease.append({'faces':[i,j],'angle_degrees':math.degrees(ch.data.polygons[i].normal.angle(ch.data.polygons[j].normal))})
YZarea=lambda ids:abs(area([(vv[i][1],vv[i][2]) for i in ids]))
large=YZarea([0,6,5]);small=YZarea([5,6,7]);assert small<large
assert stats['ChinArmor02']['bbox'][1][1]-stats['ChinArmor02']['bbox'][1][0]>1.5
assert stats['ChinArmor02']['signed_volume']>.05
# Actual solid thickness in a Y-directed section through the large side face.
t0=alltri['ChinArmor02'][0];px=sum(p[0] for p in t0)/3;pz=sum(p[2] for p in t0)/3;ys=[]
for tri in alltri['ChinArmor02']:
 a,b,c=tri;dx1=b[0]-a[0];dz1=b[2]-a[2];dx2=c[0]-a[0];dz2=c[2]-a[2];det=dx1*dz2-dx2*dz1
 if abs(det)<1e-12:continue
 f=((px-a[0])*dz2-(pz-a[2])*dx2)/det;g=(dx1*(pz-a[2])-dz1*(px-a[0]))/det
 if f>=-1e-8 and g>=-1e-8 and f+g<=1+1e-8:
  y=a[1]+f*(b[1]-a[1])+g*(c[1]-a[1])
  if not any(abs(y-v)<1e-6 for v in ys):ys.append(y)
ys.sort();assert len(ys)==2 and ys[1]-ys[0]>.1,ys
section={'world_X':px,'world_Z':pz,'front_Y':ys[0],'back_Y':ys[1],'solid_Y_thickness':ys[1]-ys[0]}

views={}
for view in ['front','right','oblique-right']:
 s.camera=s.objects['MouthJaw02_'+view];bpy.context.view_layer.update();parts={}
 for name in NEW:
  pixels=[]
  for p in world(name):
   q=world_to_camera_view(s,s.camera,Vector(p));pixels.append([q.x*1000,(1-q.y)*1000])
  parts[name]={'pixels':pixels,'edges':[list(e.vertices) for e in s.objects[name].data.edges]}
 views[view]=parts
for name in NEW:
 ps=views['front'][name]['pixels']
 err=max(min(math.dist([1000-p[0],p[1]],q) for q in ps) for p in ps)
 assert err<.001
 stats[name]['front_projection_mirror_error_px']=err
# Color only: no emission or physical perforation modifier.
bsdf=s.objects['MouthFrame02'].data.materials[0].node_tree.nodes.get('Principled BSDF')
assert bsdf.inputs['Emission Strength'].default_value*max(bsdf.inputs['Emission Color'].default_value[:3])==0
assert not s.objects['MouthMesh02'].modifiers
# Preserve all prior tracked files, including prototype01 and all approvals.
files=[]
for entry in subprocess.check_output(['git','ls-tree','-r','-z',BASE],cwd=ROOT).split(b'\0'):
 if not entry:continue
 meta,rel=entry.split(b'\t',1);name=rel.decode();data=(ROOT/name).read_bytes();blob=meta.split()[2].decode()
 assert data==subprocess.check_output(['git','cat-file','blob',blob],cwd=ROOT),name
 files.append({'path':name,'sha256':hashlib.sha256(data).hexdigest()})
report={'base_commit':BASE,'prototype_sha256':sha(TARGET),'approved_seven_guard':'PASS','parts':stats,'self_intersections':self_errors,'new_part_contacts':relations,'upper_part_checks':upper,'interior_containment_checks':containment,'unexpected_interference':errors,'chin_crease_angles':crease,'side_projected_face_area':{'large_side':large,'small_rear_triangle':small},'chin_solid_section':section,'views':views,'orange_frame_emission_strength':float(bsdf.inputs['Emission Strength'].default_value),'epsilon_relative_units':EPS,'all_baseline_files_unchanged':len(files),'status':'review pending / appearance only; no visibility, fixing, LED, wiring or articulation implementation'}
(OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');(OUT/'protected-baseline.json').write_text(json.dumps({'base_commit':BASE,'all_bytes_unchanged':True,'count':len(files),'files':files},indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['views','upper_part_checks']},indent=2))
assert not errors,errors

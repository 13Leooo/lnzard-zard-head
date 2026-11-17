"""Read-only actual mouth geometry / boundary-contact / approved-shape audit."""
import hashlib,json,math,subprocess,sys
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_approved_head_front import verify,PARTS
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'artifacts/mouth-armor-01';TARGET=OUT/'zard-mouth-armor-prototype-01.blend'
BASE='090983b9838f897bbf731ec8f7b18a6af4b9d13b';EPS=3e-6
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
protection=verify(TARGET);(OUT/'approval-protection.json').write_text(json.dumps(protection,indent=2)+'\n')
s=bpy.context.scene;build=json.loads((OUT/'build-proof.json').read_text());assert sha(TARGET)==build['prototype_sha256']
assert {o.name for o in s.objects if o.type=='MESH'}==set(PARTS)|{'MouthArmor01'}
m=s.objects['MouthArmor01'];vs=[m.matrix_world@v.co for v in m.data.vertices]
assert len(vs)==8 and len(m.data.polygons)==8
mirror=lambda p:Vector((-p.x,p.y,p.z));cyclic=lambda p:min(tuple(p[i:]+p[:i]) for i in range(len(p)))
faces={cyclic([tuple(vs[i]) for i in p.vertices]) for p in m.data.polygons}
assert all(cyclic([tuple(mirror(vs[i])) for i in reversed(p.vertices)]) in faces for p in m.data.polygons)
mirror_error=max(min((mirror(p)-q).length for q in vs) for p in vs);assert mirror_error==0
# Closed coherently oriented shell, positive volume, no degenerate triangles.
edges={}
for p in m.data.polygons:
 ids=list(p.vertices)
 for a,b in zip(ids,ids[1:]+ids[:1]):edges.setdefault(tuple(sorted((a,b))),[]).append((a,b))
assert all(len(es)==2 and es[0]==tuple(reversed(es[1])) for es in edges.values())
assert len(vs)-len(edges)+len(m.data.polygons)==2
m.data.calc_loop_triangles();volume=0
for t in m.data.loop_triangles:
 a,b,c=[vs[i] for i in t.vertices];assert (b-a).cross(c-a).length>1e-10;volume+=a.dot(b.cross(c))/6
assert volume>0
nose=Vector(build['upper_interface_anchors']['F04']);right=Vector(build['upper_interface_anchors']['S04R']);left=Vector(build['upper_interface_anchors']['S04L'])
assert vs[0]==nose and vs[1]==left and vs[3]==right
slope=(right.z-nose.z)/right.x
def separation(p):return float(p.z-(nose.z+slope*abs(p.x)))
# Continuous separating surface: approved surfaces are above the piecewise
# linear V boundary; every mouth triangle stays below it within one X half.
assert all(separation(p)<=EPS for p in vs)
for t in m.data.loop_triangles:
 xs=[vs[i].x for i in t.vertices];assert min(xs)>=-EPS or max(xs)<=EPS
mouth_max=max(separation(p) for p in vs)
def triangles(name):
 o=s.objects[name];o.data.calc_loop_triangles()
 return [[o.matrix_world@o.data.vertices[i].co for i in t.vertices] for t in o.data.loop_triangles]
def tree(ts):
 vv=[];ff=[]
 for t in ts:ff.append([len(vv),len(vv)+1,len(vv)+2]);vv+=t
 return BVHTree.FromPolygons(vv,ff,all_triangles=True)
def hit(p,q,tri):
 a,b,c=tri;d=q-p;e1=b-a;e2=c-a;hh=d.cross(e2);det=e1.dot(hh)
 if abs(det)<1e-10:return None
 inv=1/det;ss=p-a;u=ss.dot(hh)*inv
 if u<-1e-7 or u>1+1e-7:return None
 rr=ss.cross(e1);v=d.dot(rr)*inv
 if v<-1e-7 or u+v>1+1e-7:return None
 t=e2.dot(rr)*inv
 if t<-1e-7 or t>1+1e-7:return None
 return p+d*t
seams=[(nose,left),(nose,right)]
def seam_distance(p):
 distances=[]
 for a,b in seams:
  d=b-a;t=max(0,min(1,(p-a).dot(d)/d.length_squared));distances.append((p-(a+t*d)).length)
 return min(distances)
mt=triangles('MouthArmor01');mb=tree(mt);relations={}
for name in PARTS:
 o=s.objects[name];world=[o.matrix_world@v.co for v in o.data.vertices];minsep=min(separation(p) for p in world);assert minsep>=-EPS,(name,minsep)
 tt=triangles(name);pairs=mb.overlap(tree(tt));points=[];off=[]
 for i,j in pairs:
  for source,target in [(mt[i],tt[j]),(tt[j],mt[i])]:
   for p,q in zip(source,source[1:]+source[:1]):
    h=hit(p,q,target)
    if h is not None:
     points.append(list(h))
     if seam_distance(h)>EPS:off.append(list(h))
 assert not off,(name,off)
 # No approved triangle has an area entirely in the interface boundary plane;
 # contacts are limited to existing lower edges or the central tip.
 assert all(max(separation(p) for p in t)>EPS for t in tt)
 zgap=min(p.z for p in world)-max(p.z for p in vs)
 classification='separated; no surface intersections'
 if name=='CentralArmor':
  assert any((p-nose).length==0 for p in world)
  classification='exact shared F04 tip; no interior crossing'
 if name in ['RightWedgeArmor','LeftWedgeArmor']:
  endpoint=right if name=='RightWedgeArmor' else left
  actual_edges=[(world[e.vertices[0]],world[e.vertices[1]]) for e in o.data.edges]
  assert any(((a-nose).length==0 and (b-endpoint).length==0) or ((b-nose).length==0 and (a-endpoint).length==0) for a,b in actual_edges)
  classification='exact shared lower edge; no interior crossing'
 relations[name]={'raw_surface_contact_pairs':len(pairs),'off_expected_boundary_intersections':len(off),'minimum_above_V_separator':minsep,'global_Z_clearance_lower_bound':zgap if zgap>0 else None,'classification':classification}
 # Eye assemblies are strictly separated even in Z, independent of BVH rounding.
 if name.startswith('Eye'):assert zgap>0 and len(pairs)==0
# Same actual cameras for projected real-mesh edges / review diagrams.
views={}
for view in ['front','right','oblique-right']:
 s.camera=s.objects['MouthReview_'+view];bpy.context.view_layer.update();pixels=[]
 for p in vs:
  q=world_to_camera_view(s,s.camera,p);pixels.append([q.x*1000,(1-q.y)*1000])
 views[view]={'mouth_pixels':pixels,'mouth_edges':[list(e.vertices) for e in m.data.edges]}
front=views['front']['mouth_pixels'];front_error=max(min(math.dist([1000-p[0],p[1]],q) for q in front) for p in front);assert front_error<.001
# All pre-existing tracked files, including all approval records, stay untouched.
retained=[]
for entry in subprocess.check_output(['git','ls-tree','-r','-z',BASE],cwd=ROOT).split(b'\0'):
 if not entry:continue
 meta,rel=entry.split(b'\t',1);name=rel.decode();blob=meta.split()[2].decode();data=(ROOT/name).read_bytes()
 assert data==subprocess.check_output(['git','cat-file','blob',blob],cwd=ROOT),name
 retained.append({'path':name,'sha256':hashlib.sha256(data).hexdigest()})
(OUT/'protected-baseline.json').write_text(json.dumps({'base_commit':BASE,'count':len(retained),'all_bytes_unchanged':True,'files':retained},indent=2)+'\n')
report={'source_sha256':build['source_sha256'],'prototype_sha256':sha(TARGET),'approved_seven_guard':'PASS','new_mesh_objects':['MouthArmor01'],'mouth':{'vertices':len(vs),'edges':len(edges),'polygons':len(m.data.polygons),'triangles':len(m.data.loop_triangles),'Euler':2,'nonmanifold_edges':0,'signed_volume':volume,'mirror_error':mirror_error,'front_projection_mirror_error_px':front_error,'bbox':[[min(p[i] for p in vs),max(p[i] for p in vs)] for i in range(3)]},'separator':{'description':'z = nose.z + slope*abs(x); upper surfaces above, mouth triangles below in single X half','slope':slope,'mouth_max_signed_value':mouth_max,'continuous_no_interior_crossing':True},'boundary_contacts_and_clearances':relations,'numeric_epsilon_relative_units':EPS,'all_baseline_files_byte_identical':len(retained),'views':views,'status':'mouth prototype01, review pending; expected upper-edge contacts preserved; physical fixation and manufacturing not verified'}
(OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='views'},indent=2))

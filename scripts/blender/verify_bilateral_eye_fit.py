"""Independent saved-file symmetry, bilateral contact, and baseline preservation audit."""
import hashlib,json,math,subprocess,sys
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit_eye_contact import audit_side
from verify_approved_right_eye import snapshot,digest
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'artifacts/bilateral-eye-fit'
TARGET=OUT/'zard-bilateral-eye-fit.blend';SOURCE=ROOT/'artifacts/right-eye-fit-prototype-c/zard-right-eye-fit-prototype-c.blend'
BASE='affae0d4720c45db0a69b709ac5fc80cdbf423dd'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
proof=json.loads((OUT/'build-proof.json').read_text());ref=json.loads((SOURCE.parent/'build-proof.json').read_text())
bpy.ops.wm.open_mainfile(filepath=str(TARGET));s=bpy.context.scene
assert sha(TARGET)==proof['prototype_sha256'] and sha(SOURCE)==proof['source_sha256']
approved=json.loads((ROOT/'design/approved/right-eye-fit-c.json').read_text())
for name,g in snapshot().items():assert digest(g)==approved['geometry_sha256'][name]
mirror=lambda v:Vector((-v[0],v[1],v[2]))
def world(name):
 o=s.objects[name];return [o.matrix_world@v.co for v in o.data.vertices]
symmetry={}
for r,l in [('RightWedgeArmor','LeftWedgeArmor'),('EyeR_OuterRing','EyeL_OuterRing'),('EyeR_AnnularSupport','EyeL_AnnularSupport')]:
 rv,lv=world(r),world(l);assert len(rv)==len(lv)
 error=max((mirror(a)-b).length for a,b in zip(rv,lv));assert error==0
 ro,lo=s.objects[r],s.objects[l];assert len(ro.data.polygons)==len(lo.data.polygons)
 assert all(list(reversed(a.vertices))==list(b.vertices) for a,b in zip(ro.data.polygons,lo.data.polygons))
 normals=max((mirror(a.normal)-b.normal).length for a,b in zip(ro.data.polygons,lo.data.polygons))
 spans=lambda vs:[max(v[i] for v in vs)-min(v[i] for v in vs) for i in range(3)]
 center=lambda vs:[sum(v[i] for v in vs)/len(vs) for i in range(3)]
 symmetry[r+'/'+l]={'vertices':len(rv),'maximum_mirror_error':error,'faces_reversed_exactly':True,'computed_normal_max_vector_error':normals,'right_bbox_dimensions':spans(rv),'left_bbox_dimensions':spans(lv),'right_vertex_centroid':center(rv),'left_vertex_centroid':center(lv)}
# Entire central armor surface, including all faces, is reflection invariant.
cv=world('CentralArmor');polys=s.objects['CentralArmor'].data.polygons
cyclic=lambda p:min(tuple(p[i:]+p[:i]) for i in range(len(p)))
faces={cyclic([tuple(cv[i]) for i in f.vertices]) for f in polys}
assert all(cyclic([tuple(mirror(cv[i])) for i in reversed(f.vertices)]) in faces for f in polys)
results={}
for side in ['R','L']:
 names=['Eye'+side+'_OuterRing','Eye'+side+'_AnnularSupport']
 metadata={'parts':{name:ref['parts'][name.replace('EyeL','EyeR')] for name in names},'armor_patches':ref['armor_patches']}
 vectors=[Vector(ref[k]) for k in ['normal','basis_u','basis_v']]
 if side=='L':vectors=[mirror(v) for v in vectors]
 results[side]=audit_side(names,metadata,*vectors)
 frame={'normal':list(vectors[0]),'u':list(vectors[1]),'v':list(vectors[2])}
 frame['reference_yaw_degrees']=math.degrees(math.atan2(vectors[0].x,-vectors[0].y))
 frame['reference_elevation_degrees']=math.degrees(math.asin(vectors[0].z))
 frame['dimensions']={}
 for name in names:
  vs=world(name);half=len(vs)//2
  frame['dimensions'][name]={'in_plane_u_span':max(v.dot(vectors[1]) for v in vs)-min(v.dot(vectors[1]) for v in vs),'in_plane_v_span':max(v.dot(vectors[2]) for v in vs)-min(v.dot(vectors[2]) for v in vs),'normal_thickness_min':min((vs[i]-vs[i+half]).dot(vectors[0]) for i in range(half)),'normal_thickness_max':max((vs[i]-vs[i+half]).dot(vectors[0]) for i in range(half))}
 results[side]['reference_frame_dimensions']=frame
# Distinct left and right assemblies must not collide with one another.
def tree(name):
 o=s.objects[name];o.data.calc_loop_triangles()
 return BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],[list(t.vertices) for t in o.data.loop_triangles],all_triangles=True)
cross_side={}
for r in ['EyeR_OuterRing','EyeR_AnnularSupport']:
 for l in ['EyeL_OuterRing','EyeL_AnnularSupport']:
  count=len(tree(r).overlap(tree(l)));assert count==0;cross_side[r+'/'+l]=count
# Same orthographic front camera: point-by-point reflected projection and bbox balance.
s.camera=s.objects['Sym_front'];bpy.context.view_layer.update();balance={}
for r,l in [('EyeR_OuterRing','EyeL_OuterRing'),('EyeR_AnnularSupport','EyeL_AnnularSupport')]:
 def project(v):
  q=world_to_camera_view(s,s.camera,v);return [q.x*1000,(1-q.y)*1000]
 rp=[project(p) for p in world(r)];lp=[project(p) for p in world(l)]
 error=max(math.dist([1000-a[0],a[1]],b) for a,b in zip(rp,lp));assert error<.001,error
 bounds=lambda ps:[min(p[0] for p in ps),min(p[1] for p in ps),max(p[0] for p in ps),max(p[1] for p in ps)]
 balance[r+'/'+l]={'front_mirror_error_px':error,'right_bbox_pixels':bounds(rp),'left_bbox_pixels':bounds(lp)}
# Old files remain immutable except the deliberate update to future-agent instructions.
records=[];intentional={}
for entry in subprocess.check_output(['git','ls-tree','-r','-z',BASE],cwd=ROOT).split(b'\0'):
 if not entry:continue
 meta,rel=entry.split(b'\t',1);path=rel.decode();blob=meta.split()[2].decode();old=subprocess.check_output(['git','cat-file','blob',blob],cwd=ROOT);now=(ROOT/path).read_bytes()
 if path=='AGENTS.md':
  intentional[path]={'old_sha256':hashlib.sha256(old).hexdigest(),'new_sha256':hashlib.sha256(now).hexdigest(),'reason':'Add current right-eye approval and preserve left-trial review status'}
 else:
  assert now==old,path;records.append({'path':path,'sha256':hashlib.sha256(now).hexdigest()})
report={'base_commit':BASE,'source_sha256':sha(SOURCE),'prototype_sha256':sha(TARGET),'mirror_plane':'world X=0','symmetry':symmetry,'central_surface_reflection_invariant':True,'front_balance':balance,'bilateral_contact':results,'cross_side_contact_pairs':cross_side,'right_approval_guard':'PASS','unchanged_baseline_files':len(records),'intentional_document_updates':intentional,'status':'left mirror trial; approved right and armor fixed; geometric contact verified within 3e-6 relative units; fastening/strength/tolerances unverified'}
(OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n');(OUT/'protected-baseline.json').write_text(json.dumps({'base_commit':BASE,'unchanged_files':records,'intentional_document_updates':intentional},indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['bilateral_contact']},indent=2))
for side,d in results.items():print(side,json.dumps(d['contact'],indent=2))

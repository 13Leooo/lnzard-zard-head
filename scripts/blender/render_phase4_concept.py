"""Reload one rough Concept A; certify identical geometry across every direction."""
import hashlib,json,sys
from pathlib import Path
from collections import Counter
import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree
sys.path.insert(0,str(Path(__file__).resolve().parent))
from phase4_concept_tools import ROOT,config,signature,STANDARD

s=bpy.context.scene;out=Path(bpy.data.filepath).parent;c=config();report=json.loads((out/'build-report.json').read_text())
assert len(bpy.data.scenes)==1 and s.name=='ConceptA_Blockout'
assert all(o.name.startswith('ConceptA_') for o in s.objects if o.type in ('MESH','CURVE'))
bpy.context.view_layer.update();sig=signature(s);assert sig==report['geometry_signature']
pts=[];faces=[]
for obj in s.objects:
    if obj.type=='MESH':
        offset=len(pts);pts.extend(tuple(obj.matrix_world@p.co) for p in obj.data.vertices);faces.extend(tuple(offset+i for i in p.vertices) for p in obj.data.polygons)
    elif obj.type=='CURVE':pts.extend(tuple(obj.matrix_world@Vector(p.co[:3])) for spline in obj.data.splines for p in spline.points)
kd=KDTree(len(pts))
for i,p in enumerate(pts):kd.insert(p,i)
kd.balance();mirror=lambda p:(-p[0],p[1],p[2]);key=lambda p:tuple(round(x,7) for x in p)
error=max(kd.find(mirror(p))[2] for p in pts);assert error<1e-7
assert Counter(tuple(sorted(key(pts[i]) for i in f)) for f in faces)==Counter(tuple(sorted(key(mirror(pts[i])) for i in f)) for f in faces)
assert len([o for o in s.objects if o.name.startswith('ConceptA_spike_')])==6
model=Path(bpy.data.filepath);sha=hashlib.sha256(model.read_bytes()).hexdigest();proof={}
views=list(STANDARD)+['reference-'+v['id'] for v in c['reference_views']]
for name in views:
    image=out/('concept-'+name+'.png')
    if image.exists():raise ValueError('Preserve existing concept renders')
    s.camera=s.objects['Review_'+name] if name in STANDARD else s.objects['ReviewRef_'+name[len('reference-'):]]
    assert s.camera.type=='CAMERA',name
    s.render.resolution_x=s.render.resolution_y=960;s.cycles.samples=24
    s.render.filepath=str(image);bpy.ops.render.render(write_still=True)
    assert signature(s)==sig
    proof[name]={'scene':s.name,'geometry_signature':sig,'blend_sha256':sha,'camera_location':list(s.camera.location),'camera_rotation':list(s.camera.rotation_euler),'ortho_scale':s.camera.data.ortho_scale,'image_sha256':hashlib.sha256(image.read_bytes()).hexdigest()}
assert hashlib.sha256(model.read_bytes()).hexdigest()==sha
policy=json.loads((ROOT/'design/phase4-reference-policy.json').read_text())
(out/'reference-policy.json').write_text(json.dumps(policy,indent=2)+'\n')
(out/'render-proof.json').write_text(json.dumps({'single_saved_geometry':sig,'concept_blend_sha256':sha,'views':proof,'mirror_max_distance':error,'mirrored_face_connectivity':True,'six_spikes':True,'independent_scene_only':True,'stage':'Coarse appearance review blockout only; no final modeling or manufacturing validation.'},indent=2)+'\n')
print('PASS: one saved independent concept, eleven views of identical geometry')

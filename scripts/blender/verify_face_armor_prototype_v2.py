"""Read-only geometry audit and explanatory projections of the saved prototype."""
import hashlib
import json
import math
import subprocess
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'artifacts/face-armor-prototype-v2'
TARGET=OUT/'zard-face-armor-prototype-02.blend'
SOURCE=ROOT/'artifacts/phase5b3-right-eye/zard-phase5b3-right-eye-trial.blend'
BASE='7c481d061be3878781ab73dc8c949687d764255b'
ARMOR=['CentralArmor','RightWedgeArmor','LeftWedgeArmor']
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def geometry():
    return {o.name:{'vertices':[list(v.co) for v in o.data.vertices],
                    'faces':[list(f.vertices) for f in o.data.polygons],
                    'matrix':[list(row) for row in o.matrix_world],
                    'materials':[m.name for m in o.data.materials],
                    'modifiers':[(m.name,m.type) for m in o.modifiers]}
            for o in bpy.context.scene.objects if o.type=='MESH'}

def bvh(names):
    v,f=[],[]
    for name in names:
        o=bpy.data.objects[name];o.data.calc_loop_triangles();off=len(v)
        v.extend([o.matrix_world@x.co for x in o.data.vertices])
        f.extend([[off+i for i in t.vertices] for t in o.data.loop_triangles])
    return BVHTree.FromPolygons(v,f,all_triangles=True)

def intersections():
    armor=bvh(ARMOR)
    return {name:len(armor.overlap(bvh([name]))) for name in ['EyeR_OuterRing','EyeR_AnnularSupport']}

bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
before=geometry();old_intersections=intersections()
bpy.ops.wm.open_mainfile(filepath=str(TARGET))
after=geometry()
assert set(before)==set(after)
protected=[n for n in before if n not in ARMOR]
assert all(before[n]==after[n] for n in protected)
assert all(before[n]!=after[n] for n in ARMOR)
# Count topological edge uses: each armor is an intentionally open disk.
topology={};all_edges={}
for name in ARMOR:
    o=bpy.data.objects[name];v=o.data.vertices;faces=o.data.polygons
    edges={}
    for f in faces:
        ids=list(f.vertices)
        for a,b in zip(ids,ids[1:]+ids[:1]):
            edges.setdefault(tuple(sorted((a,b))),[]).append((a,b))
            pa,pb=tuple(round(x,6) for x in v[a].co),tuple(round(x,6) for x in v[b].co)
            all_edges.setdefault(tuple(sorted((pa,pb))),[]).append((pa,pb))
    assert all(len(x)<=2 for x in edges.values())
    assert all(x[0]==tuple(reversed(x[1])) for x in edges.values() if len(x)==2)
    assert len(v)-len(edges)+len(faces)==1
    topology[name]={'vertices':len(v),'edges':len(edges),'faces':len(faces),'Euler':1,
                    'boundary_edges':sum(len(x)==1 for x in edges.values()),'nonmanifold_interior_edges':0}
assert all(len(x)<=2 for x in all_edges.values())
assert all(x[0]==tuple(reversed(x[1])) for x in all_edges.values() if len(x)==2)
# Independent mirror check in world coordinates, including polygon normals.
r,l=[bpy.data.objects[n] for n in ARMOR[1:]]
assert max((Vector((-a.co.x,a.co.y,a.co.z))-b.co).length for a,b in zip(r.data.vertices,l.data.vertices))==0
assert all(list(reversed(a.vertices))==list(b.vertices) for a,b in zip(r.data.polygons,l.data.polygons))
assert max((Vector((-a.normal.x,a.normal.y,a.normal.z))-b.normal).length for a,b in zip(r.data.polygons,l.data.polygons))<1e-6
# Orthographic wire data: every displayed line corresponds to a real mesh edge.
projections={}
s=bpy.context.scene
for view in ['front','oblique-right','right']:
    s.camera=s.objects['Sym_'+view]
    bpy.context.view_layer.update()
    def project(v):
        q=world_to_camera_view(s,s.camera,v)
        return [q.x*1000,(1-q.y)*1000]
    parts={}
    for name in ARMOR:
        o=s.objects[name]
        parts[name]={'pixels':[project(o.matrix_world@v.co) for v in o.data.vertices],
                     'edges':[list(e.vertices) for e in o.data.edges]}
    projections[view]={'parts':parts,'camera_matrix':[list(row) for row in s.camera.matrix_world],
                       'ortho_scale':s.camera.data.ortho_scale,'resolution':[1000,1000]}
# Preserve ALL files in baseline, including every old .blend and previous analysis.
records=[]
raw=subprocess.check_output(['git','ls-tree','-r','-z',BASE],cwd=ROOT)
for entry in raw.split(b'\0'):
    if not entry:continue
    meta,rel=entry.split(b'\t',1);rel=rel.decode();obj=meta.split()[2].decode()
    expected=subprocess.check_output(['git','cat-file','blob',obj],cwd=ROOT)
    actual=(ROOT/rel).read_bytes()
    assert actual==expected,rel
    records.append({'path':rel,'sha256':hashlib.sha256(actual).hexdigest()})
(OUT/'protected-baseline.json').write_text(json.dumps({'base_commit':BASE,'count':len(records),'all_bytes_unchanged':True,'files':records},indent=2)+'\n')
report={'prototype_sha256':sha(TARGET),'source_sha256':sha(SOURCE),
        'protected_objects_exactly_unchanged':protected,'modified_objects':ARMOR,
        'topology':topology,'combined_shared_edges_opposite_winding':True,
        'armor_symmetry':'exact X=0 geometry; source only has one right ring, unchanged',
        'surface_triangle_intersection_pairs':{'baseline':old_intersections,'prototype02':intersections()},
        'mounting_status':'FAIL / ring and support intersect the new side surface; do not manufacture',
        'all_baseline_files_byte_identical':len(records),'projections':projections}
repro=ROOT/'outputs/face-armor-prototype-v2-repro/validation.json'
if repro.exists():
    a=json.loads((OUT/'validation.json').read_text());b=json.loads(repro.read_text())
    assert a['geometry_after']==b['geometry_after'] and a['mounting']==b['mounting']
    report['reproduction_geometry_and_mounting_identical']=True
(OUT/'review-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='projections'},indent=2))

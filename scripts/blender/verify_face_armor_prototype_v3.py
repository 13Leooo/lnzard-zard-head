"""Independent read-only prototype03 audit; baseline files and all other parts immutable."""
import hashlib
import json
import math
import subprocess
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'artifacts/face-armor-prototype-v3'
SOURCE=ROOT/'artifacts/face-armor-prototype-v2/zard-face-armor-prototype-02.blend'
TARGET=OUT/'zard-face-armor-prototype-03.blend'
BASE='796edd7a1ec4468a56e5edc907c060554f1beed4'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def mesh_state(o):
    return {'vertices':[list(v.co) for v in o.data.vertices],
            'faces':[list(f.vertices) for f in o.data.polygons],
            'normals':[list(f.normal) for f in o.data.polygons],
            'material_indices':[f.material_index for f in o.data.polygons],
            'smooth':[f.use_smooth for f in o.data.polygons],
            'materials':[m.name for m in o.data.materials],
            'modifiers':[(m.name,m.type) for m in o.modifiers]}

def state():
    obs={}
    for o in bpy.context.scene.objects:
        d={'type':o.type,'matrix':[list(row) for row in o.matrix_world],
           'hide_render':o.hide_render,'hide_viewport':o.hide_viewport}
        if o.type=='MESH':d['mesh']=mesh_state(o)
        if o.type=='CAMERA':d['camera']=[o.data.type,o.data.ortho_scale,o.data.lens]
        if o.type=='LIGHT':d['light']=[o.data.type,o.data.energy,list(o.data.color),o.data.size]
        obs[o.name]=d
    mats={}
    for m in bpy.data.materials:
        nodes=[]
        if m.use_nodes:
            for n in m.node_tree.nodes:
                inputs=[]
                for socket in n.inputs:
                    if hasattr(socket,'default_value'):
                        value=socket.default_value
                        try:value=list(value)
                        except TypeError:pass
                        if isinstance(value,(str,int,float,bool,list)):inputs.append([socket.name,value])
                nodes.append([n.name,n.type,inputs])
        mats[m.name]={'diffuse_color':list(m.diffuse_color),'nodes':nodes}
    return {'objects':obs,'materials':mats}

def triangles(name):
    o=bpy.data.objects[name];o.data.calc_loop_triangles()
    return [[o.matrix_world@o.data.vertices[i].co for i in t.vertices] for t in o.data.loop_triangles]

def segment_hit(p,q,tri):
    a,b,c=tri;d=q-p;e1=b-a;e2=c-a;h=d.cross(e2);det=e1.dot(h)
    if abs(det)<1e-9:return None
    inv=1/det;s=p-a;u=s.dot(h)*inv
    if u < -1e-7 or u>1+1e-7:return None
    r=s.cross(e1);v=d.dot(r)*inv
    if v < -1e-7 or u+v>1+1e-7:return None
    t=e2.dot(r)*inv
    if t < -1e-7 or t>1+1e-7:return None
    return p+d*t

def improper_contacts():
    # Segment/triangle intersections away from the exact permitted common seam.
    found=[];center=triangles('CentralArmor')
    for name in ['RightWedgeArmor','LeftWedgeArmor']:
        for i,a in enumerate(center):
            for j,b in enumerate(triangles(name)):
                shared=[p for p in a if any((p-q).length<1e-6 for q in b)]
                def allowed(p):
                    if any((p-q).length<1e-5 for q in shared):return True
                    if len(shared)>=2:
                        x,y=shared[:2];v=y-x;t=(p-x).dot(v)/v.length_squared
                        return -1e-6<=t<=1+1e-6 and (p-(x+v*t)).length<1e-5
                    return False
                for source,target in [(a,b),(b,a)]:
                    for x,y in zip(source,source[1:]+source[:1]):
                        hit=segment_hit(x,y,target)
                        if hit is not None and not allowed(hit):found.append([name,i,j,list(hit)])
    return found

bpy.ops.wm.open_mainfile(filepath=str(SOURCE));before=state();old_contacts=improper_contacts()
s=bpy.context.scene
source_pixels={}
for view in ['front','right','oblique-right']:
    s.camera=s.objects['Sym_'+view];bpy.context.view_layer.update();p=[]
    for v in s.objects['CentralArmor'].data.vertices:
        q=world_to_camera_view(s,s.camera,v.co);p.append([q.x*1000,(1-q.y)*1000])
    source_pixels[view]=p
bpy.ops.wm.open_mainfile(filepath=str(TARGET));after=state()
assert set(before['objects'])==set(after['objects'])
protected=[n for n in before['objects'] if n!='CentralArmor']
assert all(before['objects'][n]==after['objects'][n] for n in protected)
assert before['materials']==after['materials']
b=before['objects']['CentralArmor']['mesh'];a=after['objects']['CentralArmor']['mesh']
assert all(v[0]==w[0] and v[2]==w[2] for v,w in zip(b['vertices'],a['vertices']))
changed=[i for i,(v,w) in enumerate(zip(b['vertices'],a['vertices'])) if v!=w]
assert changed==[0]
contacts=improper_contacts();assert contacts==old_contacts==[],contacts
s=bpy.context.scene;o=s.objects['CentralArmor'];ids=list(o['control_ids'])
# Every common boundary edge retains the same endpoints and opposite winding.
edgeuses={}
for name in ['CentralArmor','RightWedgeArmor','LeftWedgeArmor']:
    ob=s.objects[name]
    for poly in ob.data.polygons:
        seq=[tuple(round(x,6) for x in ob.data.vertices[i].co) for i in poly.vertices]
        for x,y in zip(seq,seq[1:]+seq[:1]):edgeuses.setdefault(tuple(sorted((x,y))),[]).append((x,y))
assert all(len(es)<=2 for es in edgeuses.values())
assert all(es[0]==tuple(reversed(es[1])) for es in edgeuses.values() if len(es)==2)
# Physical crease angles for all edges with two adjacent faces.
adj={}
for f in o.data.polygons:
    vs=list(f.vertices)
    for i,j in zip(vs,vs[1:]+vs[:1]):adj.setdefault(tuple(sorted((i,j))),[]).append(f.index)
creases=[]
for (i,j),fs in adj.items():
    if len(fs)==2:
        deg=math.degrees(o.data.polygons[fs[0]].normal.angle(o.data.polygons[fs[1]].normal))
        creases.append({'edge':[ids[i],ids[j]],'angle_degrees':deg})
old_y=b['vertices'][0][1];new_y=a['vertices'][0][1];corner_y=a['vertices'][5][1]
report={'source_sha256':sha(SOURCE),'prototype_sha256':sha(TARGET),'only_changed_vertex':'F01 / Y only',
        'protected_objects_exactly_unchanged':protected,'all_material_nodes_unchanged':True,
        'front_all_XZ_coordinates_identical':True,'new_central_blue_intersections_away_from_shared_boundary':len(contacts),
        'shared_boundary_positions_and_winding_valid':True,'actual_crease_angles':creases,
        'upper_forward_overhang_relative_to_blue_crown':{'prototype02':corner_y-old_y,'prototype03':corner_y-new_y},
        'retained_crown_height_above_blue':a['vertices'][0][2]-a['vertices'][5][2],
        'source_projected_vertices':source_pixels}
# Verify all prior tracked files byte-for-byte against the exact starting commit.
files=[]
for entry in subprocess.check_output(['git','ls-tree','-r','-z',BASE],cwd=ROOT).split(b'\0'):
    if not entry:continue
    meta,rel=entry.split(b'\t',1);path=rel.decode();blob=meta.split()[2].decode()
    data=(ROOT/path).read_bytes()
    assert data==subprocess.check_output(['git','cat-file','blob',blob],cwd=ROOT),path
    files.append({'path':path,'sha256':hashlib.sha256(data).hexdigest()})
(OUT/'protected-baseline.json').write_text(json.dumps({'base_commit':BASE,'count':len(files),'all_bytes_unchanged':True,'files':files},indent=2)+'\n')
report['all_baseline_files_byte_identical']=len(files)
(OUT/'review-validation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ['source_projected_vertices','protected_objects_exactly_unchanged','actual_crease_angles']},indent=2))

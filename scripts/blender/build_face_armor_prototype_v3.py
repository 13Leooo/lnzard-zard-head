"""Build CentralArmor-only prototype 03; preserve every existing artifact.
blender -b --threads 2 --python-exit-code 1 --python scripts/blender/build_face_armor_prototype_v3.py
Use -- --output-dir outputs/<unused-directory> to reproduce.
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser()
p.add_argument('--output-dir',type=Path,default=ROOT/'artifacts/face-armor-prototype-v3')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
OUT=a.output_dir.resolve()
assert OUT.is_relative_to(ROOT/'artifacts') or OUT.is_relative_to(ROOT/'outputs')
SOURCE=ROOT/'artifacts/face-armor-prototype-v2/zard-face-armor-prototype-02.blend'
TARGET=OUT/'zard-face-armor-prototype-03.blend'
assert not TARGET.exists(),'Existing result protected; use a fresh output directory'
OUT.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def snapshot():
    result={}
    for o in bpy.context.scene.objects:
        if o.type!='MESH':continue
        result[o.name]={'vertices':[list(v.co) for v in o.data.vertices],
                        'faces':[list(f.vertices) for f in o.data.polygons],
                        'matrix_world':[list(row) for row in o.matrix_world],
                        'normals':[list(f.normal) for f in o.data.polygons],
                        'smooth':[f.use_smooth for f in o.data.polygons],
                        'materials':[m.name for m in o.data.materials],
                        'modifiers':[(m.name,m.type) for m in o.modifiers],
                        'hide_render':o.hide_render}
    return result

def bvh(names):
    vs,fs=[],[]
    for name in names:
        o=bpy.data.objects[name];o.data.calc_loop_triangles();off=len(vs)
        vs.extend([o.matrix_world@v.co for v in o.data.vertices])
        fs.extend([[off+i for i in t.vertices] for t in o.data.loop_triangles])
    return BVHTree.FromPolygons(vs,fs,all_triangles=True)

def mounting():
    surface=bvh(['CentralArmor','RightWedgeArmor','LeftWedgeArmor'])
    central=bvh(['CentralArmor'])
    nf=Vector(json.loads((ROOT/'design/phase5b3/eye-placement.json').read_text())['support_facet']['normal'])
    result={}
    for name in ['EyeR_OuterRing','EyeR_AnnularSupport']:
        o=bpy.data.objects[name];o.data.calc_loop_triangles();gaps=[];missing=0
        for tri in o.data.loop_triangles:
            pts=[o.matrix_world@o.data.vertices[i].co for i in tri.vertices]
            for q in pts+[(pts[0]+pts[1])/2,(pts[1]+pts[2])/2,(pts[2]+pts[0])/2,sum(pts,Vector())/3]:
                hit,n,i,d=surface.ray_cast(q+nf*3,-nf,6)
                if hit is None:missing+=1;gaps.append(None)
                else:gaps.append(d-3)
        hw=bvh([name]);good=[x for x in gaps if x is not None]
        result[name]={'sample_count':len(gaps),'missing':missing,'signed_gap_min':min(good),
                      'signed_gap_max':max(good),'all_armor_surface_triangle_pairs':len(surface.overlap(hw)),
                      'central_only_surface_triangle_pairs':len(central.overlap(hw)),
                      'values':gaps}
    return result

source_hash=sha(SOURCE)
bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
s=bpy.context.scene
o=s.objects['CentralArmor']
ids=list(o['control_ids']);vs=[v.co.copy() for v in o.data.vertices]
before=snapshot();before_mount=mounting()
changes=[]
# Preserve all X,Z coordinates and all 7 blue-armor attachment anchors.
# F01 is aligned in depth with the blue crown corner, removing its forward horn.
for name,y in [('F01',vs[ids.index('F02R')].y)]:
    i=ids.index(name);old=list(vs[i]);vs[i].y=y
    changes.append({'control':name,'before':old,'after':list(vs[i])})
# The upper warped band cannot be represented as planar quads while preserving
# the frontal controls AND immutable blue boundaries. Mid/lower control depths
# are retained because changing them disturbed the existing support footprint.
# Deliberate mirrored triangles provide real flat facets, no hidden ngon warp.
faces=[['F01','F02L','BandC'],['F02L','BandL','BandC'],
       ['F01','BandC','F02R'],['BandC','BandR','F02R'],
       ['BandC','BandL','F03L','F03C'],
       ['BandC','F03C','F03R','BandR'],
       ['F03L','F04','F03C'],['F03C','F04','F03R']]
mesh=bpy.data.meshes.new('CentralArmor_Prototype03')
mesh.from_pydata(vs,[],[[ids.index(k) for k in f] for f in faces]);mesh.update()
for mat in o.data.materials:mesh.materials.append(mat)
o.data=mesh
o['prototype']='03 / CentralArmor depth only / front XZ and all blue attachment anchors fixed'
o['control_ids']=ids
for f in mesh.polygons:f.use_smooth=False
bpy.context.view_layer.update()
after=snapshot()
assert set(before)==set(after)
assert all(before[k]==after[k] for k in before if k!='CentralArmor')
assert all(a[0]==b[0] and a[2]==b[2] for a,b in zip(before['CentralArmor']['vertices'],after['CentralArmor']['vertices']))
protected_anchors=['F02L','F02R','BandL','BandR','F03L','F03R','F04']
assert all(before['CentralArmor']['vertices'][ids.index(k)]==after['CentralArmor']['vertices'][ids.index(k)] for k in protected_anchors)
assert all(p.normal.y<0 and p.area>1e-8 for p in mesh.polygons)
# Exact reflected vertex and polygon topology.
mirror=lambda k:k[:-1]+('L' if k[-1]=='R' else 'R') if k.endswith(('L','R')) else k
cyclic=lambda f:min(tuple(f[i:]+f[:i]) for i in range(len(f)))
face_set={cyclic(f) for f in faces}
assert all(cyclic([mirror(k) for k in reversed(f)]) in face_set for f in faces)
assert all((Vector((-v.x,v.y,v.z))-vs[ids.index(mirror(k))]).length==0 for k,v in zip(ids,vs))
# Front projection must be numerically identical with the SAME camera.
s.camera=s.objects['Sym_front'];bpy.context.view_layer.update()
front_delta=0
for v,w in zip(before['CentralArmor']['vertices'],after['CentralArmor']['vertices']):
    p=world_to_camera_view(s,s.camera,Vector(v));q=world_to_camera_view(s,s.camera,Vector(w))
    front_delta=max(front_delta,math.hypot(p.x-q.x,p.y-q.y)*1000)
assert front_delta < 0.0001, front_delta  # floating-point camera transform; XZ coordinates remain bit-identical
new_mount=mounting();mount={}
for name,m in new_mount.items():
    old=before_mount[name]
    assert old['values']==m['values'],name
    assert old['all_armor_surface_triangle_pairs']==m['all_armor_surface_triangle_pairs']
    assert m['central_only_surface_triangle_pairs']==old['central_only_surface_triangle_pairs']
    mount[name]={'before':{k:v for k,v in old.items() if k!='values'},
                 'after':{k:v for k,v in m.items() if k!='values'},
                 'sampled_signed_gaps_exactly_unchanged':True}
# Euler disk and coherent winding within the central mesh.
edges={}
for f in mesh.polygons:
    seq=list(f.vertices)
    for i,j in zip(seq,seq[1:]+seq[:1]):edges.setdefault(tuple(sorted((i,j))),[]).append((i,j))
assert all(len(v)<=2 for v in edges.values())
assert all(v[0]==tuple(reversed(v[1])) for v in edges.values() if len(v)==2)
assert len(vs)-len(edges)+len(faces)==1
s.camera=s.objects['Sym_oblique-right']
s.render.resolution_x=s.render.resolution_y=1000
s.render.resolution_percentage=100
s.cycles.samples=32;s.cycles.use_denoising=False;s.cycles.device='CPU'
# Keep every camera, light, material and noncentral object as in prototype 02.
bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
assert sha(SOURCE)==source_hash
bpy.ops.wm.open_mainfile(filepath=str(TARGET))
assert snapshot()==after
report={'source':str(SOURCE.relative_to(ROOT)),'source_sha256':source_hash,
        'prototype_sha256':sha(TARGET),'changes':changes,'only_modified_mesh':'CentralArmor',
        'protected_meshes':[k for k in before if k!='CentralArmor'],
        'fixed_attachment_controls':protected_anchors,'front_projection_change_px':front_delta,
        'mid_lower_depths_retained_to_preserve_support':True,'front_XZ_exactly_unchanged':True,'bilateral_symmetry_exact':True,'reload_geometry_identical':True,
        'central_topology':{'vertices':len(vs),'edges':len(edges),'polygons':len(faces),'evaluated_triangles':10,'Euler':1,
                            'nonmanifold_interior_edges':0,'boundary_edges':sum(len(v)==1 for v in edges.values())},
        'mounting':mount,'mounting_status':'existing prototype02 side-armor interference retained; CentralArmor/hardware surface-intersection pair counts unchanged',
        'units':'relative; not manufacturing approved','geometry_before':before,'geometry_after':after,'views':{}}
for view in ['front','right','oblique-right']:
    s=bpy.context.scene;s.camera=s.objects['Sym_'+view];bpy.context.view_layer.update()
    s.render.image_settings.file_format='PNG';s.render.filepath=str(OUT/(view+'.png'))
    assert not Path(s.render.filepath).exists()
    bpy.ops.render.render(write_still=True)
    assert snapshot()==after
    pp={}
    for name in ['CentralArmor','RightWedgeArmor','LeftWedgeArmor']:
        ob=s.objects[name];pixels=[]
        for v in ob.data.vertices:
            q=world_to_camera_view(s,s.camera,ob.matrix_world@v.co);pixels.append([q.x*1000,(1-q.y)*1000])
        pp[name]={'pixels':pixels,'edges':[list(e.vertices) for e in ob.data.edges]}
    report['views'][view]={'camera_matrix':[list(row) for row in s.camera.matrix_world],
                           'ortho_scale':s.camera.data.ortho_scale,'resolution':[1000,1000],
                           'sha256':sha(OUT/(view+'.png')),'parts':pp}
assert sha(TARGET)==report['prototype_sha256']
(OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS: central depth only, frontal controls fixed, protected meshes unchanged, ring tests unchanged')

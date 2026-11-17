"""Build a separate review prototype. Never overwrite inputs or previous results.
Run: blender -b --threads 2 --python-exit-code 1 --python scripts/blender/build_face_armor_prototype_v2.py
"""
import argparse
import sys
import hashlib
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument('--output-dir', type=Path, default=ROOT/'artifacts/face-armor-prototype-v2')
args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
OUT = args.output_dir.resolve()
assert OUT.is_relative_to(ROOT/'artifacts') or OUT.is_relative_to(ROOT/'outputs'), 'Output must stay in artifacts/ or outputs/'
SOURCE = ROOT / 'artifacts/phase5b3-right-eye/zard-phase5b3-right-eye-trial.blend'
TARGET = OUT / 'zard-face-armor-prototype-02.blend'
ARMOR = ('CentralArmor', 'RightWedgeArmor', 'LeftWedgeArmor')
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()

def snapshot():
    result = {}
    for o in bpy.context.scene.objects:
        if o.type == 'MESH':
            result[o.name] = {
                'vertices': [list(v.co) for v in o.data.vertices],
                'faces': [list(f.vertices) for f in o.data.polygons],
                'matrix_world': [list(row) for row in o.matrix_world],
                'modifiers': [(m.name, m.type) for m in o.modifiers],
                'material_slots': [m.name if m else None for m in o.data.materials],
                'hide_render': o.hide_render,
            }
    return result

def replace(name, controls, faces):
    obj = bpy.data.objects[name]
    ids = list(controls)
    mesh = bpy.data.meshes.new(name + '_Prototype02')
    mesh.from_pydata([controls[k] for k in ids], [], [[ids.index(k) for k in f] for f in faces])
    mesh.update()
    for mat in obj.data.materials:
        mesh.materials.append(mat)
    obj.data = mesh
    obj['control_ids'] = ids
    obj['prototype'] = '02 / video + user redline; relative units; not manufacturing approved'
    # Preserve original material, flat shading and explicit physical edges.
    for f in mesh.polygons:
        f.use_smooth = False
    return obj

def tree():
    vs, fs = [], []
    for name in ARMOR:
        o = bpy.data.objects[name]
        o.data.calc_loop_triangles()
        off = len(vs)
        vs.extend([o.matrix_world @ v.co for v in o.data.vertices])
        fs.extend([[off+i for i in t.vertices] for t in o.data.loop_triangles])
    return BVHTree.FromPolygons(vs, fs, all_triangles=True)

def mount_samples():
    surface = tree()
    nf = Vector(json.loads((ROOT/'design/phase5b3/eye-placement.json').read_text())['support_facet']['normal'])
    result = {}
    for name in ('EyeR_OuterRing', 'EyeR_AnnularSupport'):
        o = bpy.data.objects[name]
        o.data.calc_loop_triangles()
        gaps = []
        missing = 0
        for tri in o.data.loop_triangles:
            pts = [o.matrix_world @ o.data.vertices[i].co for i in tri.vertices]
            for p in pts + [(pts[0]+pts[1])/2, (pts[1]+pts[2])/2, (pts[2]+pts[0])/2, sum(pts, Vector())/3]:
                hit, normal, index, distance = surface.ray_cast(p + nf*3, -nf, 6)
                if hit is None:
                    missing += 1
                    gaps.append(None)
                else:
                    # Positive = hardware above armor; negative = into armor.
                    gaps.append(distance-3)
        good = [x for x in gaps if x is not None]
        result[name] = {'values': gaps, 'sample_count': len(gaps), 'missing_rays': missing,
                        'signed_gap_min': min(good), 'signed_gap_max': max(good)}
    return result

def summary_mount(before, after):
    result = {}
    for name, a in after.items():
        b = before[name]
        pairs = [(x,y) for x,y in zip(b['values'],a['values']) if x is not None and y is not None]
        result[name] = {k:v for k,v in a.items() if k != 'values'}
        result[name].update({
            'baseline_signed_gap_min': b['signed_gap_min'],
            'baseline_signed_gap_max': b['signed_gap_max'],
            'maximum_gap_change': max(abs(y-x) for x,y in pairs),
            'new_penetration_sample_count': sum(y < -.002 and x >= -.002 for x,y in pairs),
            'gap_worsened_over_0_002_samples': sum(y < x-.002 for x,y in pairs),
            'sampling': 'every triangle vertices, edge midpoints, centroid; rays along original support normal',
        })
    return result

assert not TARGET.exists(), 'Existing prototype is protected; choose a new output directory'
OUT.mkdir(parents=True, exist_ok=True)
source_hash = sha(SOURCE)
bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
s = bpy.context.scene
before = snapshot()
before_mount = mount_samples()
base = {n: dict(zip(bpy.data.objects[n]['control_ids'], [v.co.copy() for v in bpy.data.objects[n].data.vertices])) for n in ARMOR}
r = base['RightWedgeArmor']
a, b, c = [r[k] for k in ('F02R', 'S04R', 'F03R')]
n = (b-a).cross(c-a).normalized()
def on_front_plane(y, z):
    return Vector((a.x-(n.y*(y-a.y)+n.z*(z-a.z))/n.x, y, z))
# Both new ridge points stay on the old front plane. Extending that plane
# across the old rear facet DOES change the ring footprint; audit below
# intentionally reports the resulting mounting failure without moving the ring.
# B changes the upper width, J is the bent temple ridge behind the ring.
B = on_front_plane(.36, .73)
J = on_front_plane(.92, -.04)
# Forehead crown and upper band are genuinely distinct planar panels.
T = Vector((0, -.02, 1.14))
upper_n = (a-T).cross(B-T)
BC = Vector((0, T.y-upper_n.z*(.70-T.z)/upper_n.y, .70))
mid_n = (B-BC).cross(c-BC)
FC = Vector((0, BC.y-mid_n.z*(base['CentralArmor']['F03C'].z-BC.z)/mid_n.y, base['CentralArmor']['F03C'].z))
center = dict(base['CentralArmor'])
center.update(F01=T, F03C=FC, BandC=BC, BandR=B, BandL=Vector((-B.x, B.y, B.z)))
cf = [['F01','F02L','BandL','BandC'], ['F01','BandC','BandR','F02R'],
      ['BandC','BandL','F03L','F03C'], ['BandC','F03C','F03R','BandR'],
      ['F03L','F04','F03C'], ['F03C','F04','F03R']]
replace('CentralArmor', center, cf)
right = dict(r)
right.update(BandR=B, TempleJ_R=J)
rf = [['TempleJ_R','S02R','F02R'], ['S03R','S02R','TempleJ_R'],
      ['S04R','S03R','TempleJ_R'],
      ['F03R','S04R','TempleJ_R','F02R','BandR'], ['F04','S04R','F03R']]
replace('RightWedgeArmor', right, rf)
mirror_key = lambda k: k[:-1]+'L' if k.endswith('R') else k
left = {mirror_key(k): Vector((-v.x,v.y,v.z)) for k,v in right.items()}
replace('LeftWedgeArmor', left, [[mirror_key(k) for k in reversed(f)] for f in rf])
s.name = 'FaceArmor_Prototype02_REVIEW'
s.camera = s.objects['Sym_oblique-right']
s.render.resolution_x = s.render.resolution_y = 1000
s.render.resolution_percentage = 100
s.cycles.samples = 32
s.cycles.use_denoising = False
s.cycles.device = 'CPU'
for o in s.objects:
    if o.type == 'LIGHT':
        o.hide_render = not o.name.startswith('SymLight_')
for o in bpy.context.selected_objects:
    o.select_set(False)
for name in ARMOR:
    s.objects[name].select_set(True)
bpy.context.view_layer.objects.active = s.objects['CentralArmor']
bpy.context.view_layer.update()
after = snapshot()
protected = [k for k in before if k not in ARMOR]
assert all(before[k] == after[k] for k in protected)
assert set(before) == set(after), 'No new eye, mouth, spike or rear-head mesh'
# Explicit topology, planarity, symmetry and common-edge checks.
validation = {'protected_objects': protected, 'protected_objects_exactly_unchanged': True,
              'only_modified_meshes': list(ARMOR), 'new_mesh_objects': [], 'units': 'relative; no mm calibration'}
for name in ARMOR:
    o=s.objects[name]
    assert all(p.area > 1e-8 for p in o.data.polygons)
    assert all((p.normal.y < 0 if name == 'CentralArmor' else p.normal.x*(1 if name.startswith('Right') else -1) > 0) for p in o.data.polygons)
    error=0
    for p in o.data.polygons:
        origin=o.data.vertices[p.vertices[0]].co
        error=max(error,max(abs((o.data.vertices[i].co-origin).dot(p.normal)) for i in p.vertices))
    assert error < 1e-5, (name, 'nonplanar',error)
    validation[name]={'vertices':len(o.data.vertices),'faces':len(o.data.polygons),'max_planarity_error':error}
rv=after['RightWedgeArmor']['vertices']; lv=after['LeftWedgeArmor']['vertices']
mirror_error=max(math.dist([-v[0],v[1],v[2]],w) for v,w in zip(rv,lv))
assert mirror_error == 0
cv=after['CentralArmor']['vertices']
assert all(min(math.dist([-v[0],v[1],v[2]],w) for w in cv) < 1e-6 for v in cv)
validation['bilateral_armor_mirror_error']=mirror_error
validation['central_mirror_error']=0
seams=[]
for obj,controls,side in [('RightWedgeArmor',right,'R'),('LeftWedgeArmor',left,'L')]:
    for k in ['F02'+side,'Band'+side,'F03'+side,'F04']:
        assert (center[k]-controls[k]).length < 1e-6
        seams.append({'object':obj,'control':k,'gap':(center[k]-controls[k]).length})
validation['shared_boundary_gaps']=seams
validation['mounting']=summary_mount(before_mount,mount_samples())
validation['mounting_status']='FAIL: new side armor intersects unchanged right ring/support; review only'
validation['manufacturing_ready']=False
# A new file only; source and every protected object must remain unchanged.
bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
assert sha(SOURCE)==source_hash
bpy.ops.wm.open_mainfile(filepath=str(TARGET))
assert snapshot()==after
validation['saved_file_reload_exact']=True
validation['source_sha256']=source_hash
validation['prototype_sha256']=sha(TARGET)
validation['source']=str(SOURCE.relative_to(ROOT))
validation['prototype']=str(TARGET.relative_to(ROOT))
validation['parameters']={'forehead_center':list(T),'band_center':list(BC),'band_right':list(B),'V_fold_center':list(FC),'temple_junction_right':list(J)}
validation['geometry_before']=before
validation['geometry_after']=after
# Actual physical crease angles, not a drawn overlay.
crease={}
for name,pairs in [('CentralArmor',[(0,2),(2,4)]),('RightWedgeArmor',[(0,3),(1,2),(2,3)])]:
    ps=bpy.data.objects[name].data.polygons
    crease[name]=[{'faces':[a,b],'angle_deg':math.degrees(ps[a].normal.angle(ps[b].normal))} for a,b in pairs]
validation['crease_angles']=crease
(OUT/'validation.json').write_text(json.dumps(validation,indent=2)+'\n')
for view in ['front','oblique-right','right']:
    s=bpy.context.scene
    s.camera=s.objects['Sym_'+view]
    s.render.image_settings.file_format='PNG'
    s.render.filepath=str(OUT/(view+'.png'))
    assert not Path(s.render.filepath).exists()
    bpy.ops.render.render(write_still=True)
    assert snapshot()==after
assert sha(TARGET)==validation['prototype_sha256']
print('PROTOTYPE02 SAVED; protected meshes unchanged; see validation.json for mounting limitations')

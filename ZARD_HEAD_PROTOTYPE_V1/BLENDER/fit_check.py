"""Audit the installed C drafts against the A2 body and cable motion."""
from collections import Counter
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
import runpy

import bpy
from mathutils import Vector

OUT=Path(__file__).resolve().parents[1]
b=runpy.run_path(str(OUT/'BLENDER/build.py'))
p=b['p']; app=p['app']; fit=p['fit']; base=p['base']
assert Path(bpy.data.filepath).resolve()==b['OUTPUT']
with gzip.open(b['PREV']/'analysis.json.gz','rt') as f:
    history=json.load(f)
scale=history['size_reference_mm_per_BU']
ref=bpy.data.scenes['STEP 2.12 | '+p['LABELS']['A2']]
original=app.meshes(ref)
mouth_reference=p['mouth_reference']()
stock=p['q']['envelope'](original,mouth_reference)
ref_count=history['paths']['A2']['590']['selected']
recipe,seat=ref_count['recipe'],ref_count['seat']
scene=bpy.data.scenes['STEP 2.13 | C manufacturing comparison']
bpy.context.window.scene=scene
dg=bpy.context.evaluated_depsgraph_get()
g={obj.name:base.mesh_data(obj,dg) for obj in scene.objects if obj['source_component']!=p['MOUTH']}
g[p['MOUTH']]=stock[p['MOUTH']]
assert any(n.startswith('J81 ') for n in g) and any(n.startswith('J82 ') for n in g)


def certificate(geometry,size):
    person,_=fit.anatomy(scale,size)
    buds=app.prev.headset(person,scale)
    anatomy=person|{'IEM_'+side:shape for side,shape in buds.items()}
    boxes=p['local_boxes'](geometry)
    velocity=p['continuous_bound'](anatomy,recipe,seat,2)*2
    radius=p['CABLE_RADIUS_MM']/scale
    spacing=.5/scale
    cable_points=[v for side,(c,_) in buds.items() for v in fit.samples(p['cable'](c,side,scale,'closer'),spacing)]
    cable_proxy={str(i):(pt,Vector((0,0,0))) for i,pt in enumerate(cable_points)}
    cable_velocity=p['continuous_bound'](cable_proxy,recipe,seat,2)*2
    shell=base.mesh_tree(p['p']['combined'](geometry,list(geometry)))
    cache={}
    unresolved=[]
    confirmed=0

    def state(t):
        if t not in cache:
            m=p['route_matrix'](float(t),recipe,seat)
            hits,gap=p['sample_contacts'](geometry,boxes,anatomy,m)
            lead=min(shell.find_nearest(m@v)[3]-radius for v in cable_points)
            cache[t]=(hits,gap,lead)
        return cache[t]

    def inspect(a,b,depth=0):
        nonlocal confirmed
        lo,hi=state(a),state(b)
        half=float(b-a)/2
        if lo[0] or hi[0] or min(lo[2],hi[2])<0:
            unresolved.append([float(a),float(b),'contact sample'])
        elif min(lo[1],hi[1])>velocity*half and min(lo[2],hi[2])>cable_velocity*half+spacing/2:
            confirmed+=1
        elif depth==6:
            unresolved.append([float(a),float(b),'insufficient certified clearance'])
        else:
            mid=(a+b)/2
            inspect(a,mid,depth+1)
            inspect(mid,b,depth+1)

    for i in range(120):
        inspect(Fraction(i,120),Fraction(i+1,120))
    return {'checked_poses':len(cache),'certified_clear_spans':confirmed,'unresolved_spans':unresolved,
            'ordered_contact_samples':[{'t':float(t),'hits':h,'cable_margin_BU':c}
                                      for t,(h,d,c) in sorted(cache.items()) if h or c<0],
            'minimum_sampled_body_clearance_lower_BU':min(gap for _,gap,_ in cache.values()),
            'minimum_sampled_cable_point_gap_BU':min(c for _,_,c in cache.values())}


results={}
for key,geometry,size in (('A2_control',stock,590),('C_split_with_bridges',g,590),
                          ('C_split_with_bridges_600',g,600)):
    results[key]=certificate(geometry,size)
    a=results[key]
    parts=Counter(n for row in a['ordered_contact_samples'] for hh in row['hits'].values() for n in hh)
    print(key,a['checked_poses'],len(a['ordered_contact_samples']),len(a['unresolved_spans']),parts.most_common(7),flush=True)
(OUT/'VALIDATION_REPORT/A2-fit.json').write_text(json.dumps({
    'scope':'Fixed frame 1, installed C manufacturing drafts including bridge mock geometry, both IEM bodies and closer cable.',
    'excluded':'Unspecified anchors, screws, threads, joiner installation trajectory, tolerances, flexibility and clothing.',
    'ref_frame':1,'cable_spatial_samples_mm':.5,'existing_motion':recipe,'results':results},indent=2)+'\n')

# Compare the retained A2 rig against its immutable source by streaming hashes.
def tail_hash(scene):
    out=hashlib.sha256()
    bpy.context.window.scene=scene
    objects={n:o for n,o in app.physical_objects(scene).items() if n.startswith('Tail02_')}
    for frame in range(1,110):
        scene.frame_set(frame)
        out.update(json.dumps(app.prev.step2.mesh_map(objects),sort_keys=True).encode())
    return out.hexdigest()
candidate=tail_hash(ref)
bpy.ops.wm.open_mainfile(filepath=str(b['SOURCE']),load_ui=False)
source=tail_hash(bpy.data.scenes['STEP 2.12 | '+p['LABELS']['A2']])
assert candidate==source
(OUT/'VALIDATION_REPORT/tail-protection.json').write_text(json.dumps(
    {'frames':[1,109],'tail_geometry_sha256':source,'saved_A2_matches_source':True},indent=2)+'\n')

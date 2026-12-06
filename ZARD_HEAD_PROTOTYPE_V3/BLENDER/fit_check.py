"""Continuous A2 comparison for both proxy head sizes and removable chin states."""
from collections import Counter
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
import runpy

import bpy
from mathutils import Matrix,Vector

OUT=Path(__file__).resolve().parents[1]
s=runpy.run_path(str(OUT/'BLENDER/build.py'))
p=s['p']; app=p['app']; fit=p['fit']; base=p['base']; b=s['b']
assert Path(bpy.data.filepath).resolve()==s['TARGET']
with gzip.open(b['PREV']/'analysis.json.gz','rt') as f:
    history=json.load(f)
scale=history['size_reference_mm_per_BU']
ref_name='STEP 2.12 | '+p['LABELS']['A2']
ref=bpy.data.scenes[ref_name]
original=app.meshes(ref)
stock=p['q']['envelope'](original,p['mouth_reference']())
r=history['paths']['A2']['590']['selected']
recipe,seat=r['recipe'],r['seat']


def physical(label):
    g,_=s['scene_parts'](label)
    g.pop('WEAVE',None)
    g[p['MOUTH']]=stock[p['MOUTH']]
    return g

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
        elif depth==10:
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


def chin_install(geometry,size):
    # Attempt front approach after the head is seated and both sides are present.
    person,_=fit.anatomy(scale,size)
    buds=app.prev.headset(person,scale)
    anatomy=person|{'IEM_'+side:shape for side,shape in buds.items()}
    outcome={}
    for key in ('M15-a','M15-b'):
        source=geometry[key]
        fixed={n:b['tree'](x) for n,x in geometry.items() if n!=key}
        sign=-1 if key.endswith('a') else 1
        alternatives={}
        directions={'front':(0,-1,0),'below':(0,0,-1),
                    'front_below':(0,-.45,-1),'out_below':(sign*.55,0,-1),
                    'out_front_below':(sign*.55,-.45,-1)}
        for label,d in directions.items():
            axis=Vector(d).normalized()
            distance=80 if label=='front' else 220
            hits=[]
            for i in range(41):
                offset=(40-i)*distance/40
                delta=axis*offset/scale
                shifted={'v':[tuple(Vector(v)+delta) for v in source['v']],'t':source['t']}
                moving=b['tree'](shifted)
                contact,_=p['sample_contacts']({key:shifted},p['local_boxes']({key:shifted}),anatomy,Matrix.Identity(4))
                ob=[n for n,t in fixed.items() if moving.overlap(t)]
                if ob or contact:
                    hits.append({'seat_offset_mm':offset,'body':contact,'parts':ob})
            alternatives[label]={'poses':41,'obstructed':len(hits),'witnesses':hits}
        outcome[key]=alternatives
    return outcome


final=physical(s['C'])
comparison={
    'A2_control':stock,
    'C_chin_D_installed_hardware_envelopes':final,
    'C_chin_D_detached_hardware_envelopes':{n:g for n,g in final.items() if not n.startswith('M15-')},
}
hardware={n:g for n,g in final.items() if n.startswith('J15-') and len(n)>5}
for name in ('A-central-relief','B-distributed','C separate ribs'):
    comparison['Chin_'+name]=physical('STEP 2.15 | Chin '+name)|hardware

results={}
for label,geometry in comparison.items():
    results[label]={}
    for size in (590,600):
        a=results[label][str(size)]=certificate(geometry,size)
        counts=Counter(n for row in a['ordered_contact_samples'] for hh in row['hits'].values() for n in hh)
        print(label,size,a['checked_poses'],len(a['ordered_contact_samples']),len(a['unresolved_spans']),
              counts.most_common(5),flush=True)
install={str(size):chin_install(final,size) for size in (590,600)}
(OUT/'VALIDATION_REPORT/A2-fit.json').write_text(json.dumps({
    'scope':'Fixed frame 1; virtual body, bilateral IEMs and rigid closer cables. Includes screw-head envelopes, not mounted threaded fasteners.',
    'chin_front_install_after_seating':install,'results':results},indent=2)+'\n')


def tail_hash(scene):
    out=hashlib.sha256()
    bpy.context.window.scene=scene
    objects={n:o for n,o in app.physical_objects(scene).items() if n.startswith('Tail02_')}
    for frame in range(1,110):
        scene.frame_set(frame)
        out.update(json.dumps(app.prev.step2.mesh_map(objects),sort_keys=True).encode())
    return out.hexdigest()
candidate=tail_hash(ref)
bpy.ops.wm.open_mainfile(filepath=str(s['SOURCE']),load_ui=False)
source=tail_hash(bpy.data.scenes[ref_name])
assert candidate==source
(OUT/'VALIDATION_REPORT/tail-protection.json').write_text(json.dumps(
    {'frames':[1,109],'tail_geometry_sha256':source,'saved_A2_matches_STEP_2_14':True},indent=2)+'\n')

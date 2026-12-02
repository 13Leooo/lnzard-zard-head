"""Adaptively bound the nominal 590 mm A envelopes along the chosen motion."""
from fractions import Fraction
import gzip
import json
from pathlib import Path
import runpy

import bpy
from mathutils import Vector

OUT=Path(__file__).resolve().parent
s=runpy.run_path(str(OUT/'compare.py'))
app,fit,base=(s[n] for n in ('app','fit','base'))
assert Path(bpy.data.filepath).resolve()==s['TARGET']
with gzip.open(OUT/'analysis.json.gz','rt') as f:
    data=json.load(f)
scale=data['size_reference_mm_per_BU']
raw=app.meshes(bpy.data.scenes[s['REF']])
stock=s['q']['envelope'](raw,s['mouth_reference']())
stock[s['CHIN']]=s['inner_chin'](stock[s['CHIN']])
person,_=fit.anatomy(scale,590)
buds=app.prev.headset(person,scale)
anatomy=person|{'IEM_'+side:shape for side,shape in buds.items()}
route_data=data['paths']['A']['590']['selected']
recipe,seat=route_data['recipe'],route_data['seat']


def certificate(geometry):
    boxes=s['local_boxes'](geometry)
    velocity=s['continuous_bound'](anatomy,recipe,seat,2)*2
    cache={}
    unresolved=[]
    certified=0

    def sample(t):
        if t not in cache:
            m=s['route_matrix'](float(t),recipe,seat)
            cache[t]=s['sample_contacts'](geometry,boxes,anatomy,m)
        return cache[t]

    def cover(a,b,depth):
        nonlocal certified
        first,last=sample(a),sample(b)
        if first[0] or last[0]:
            unresolved.append({'span':[float(a),float(b)],'reason':'sample_contact'})
            return
        if min(first[1],last[1])>velocity*float(b-a)/2:
            certified+=1
            return
        if depth>=6:
            unresolved.append({'span':[float(a),float(b)],'reason':'motion_bound_exceeds_clearance'})
            return
        m=(a+b)/2
        cover(a,m,depth+1)
        cover(m,b,depth+1)

    for i in range(120):
        cover(Fraction(i,120),Fraction(i+1,120),0)
    return {'max_subdivision_depth':6,'distinct_poses':len(cache),'certified_intervals':certified,
            'minimum_sample_lower_margin_BU':min(v[1] for v in cache.values()),
            'unresolved_spans':unresolved,
            'sample_contacts':[{'t':float(t),'parts':r[0]} for t,r in cache.items() if r[0]]}


def cable_certificate(geometry,layout):
    radius=s['CABLE_RADIUS_MM']/scale
    step=.5/scale
    shell=base.mesh_tree(s['p']['combined'](geometry,list(geometry)))
    paths={side:fit.samples(s['cable'](pos,side,scale,layout),step) for side,(pos,_) in buds.items()}
    geometry_samples={f'{side}{i}':(v,Vector((0,0,0)))
                      for side,pts in paths.items() for i,v in enumerate(pts)}
    velocity=s['continuous_bound'](geometry_samples,recipe,seat,2)*2
    cache={}
    unresolved=[]
    covered=0

    def gap(t):
        if t not in cache:
            m=s['route_matrix'](float(t),recipe,seat)
            cache[t]=min(shell.find_nearest(m@v)[3]-radius for pts in paths.values() for v in pts)
        return cache[t]

    def cover(a,b,depth):
        nonlocal covered
        margin=min(gap(a),gap(b))
        if margin<0:
            unresolved.append({'span':[float(a),float(b)],'reason':'sample_contact'})
        elif margin>step/2+velocity*float(b-a)/2:
            covered+=1
        elif depth>=6 or max(gap(a),gap(b))<=step/2:
            unresolved.append({'span':[float(a),float(b)],'reason':'clearance_below_bound'})
        else:
            mid=(a+b)/2
            cover(a,mid,depth+1)
            cover(mid,b,depth+1)

    for i in range(120):
        cover(Fraction(i,120),Fraction(i+1,120),0)
    return {'spatial_step_mm':.5,'sampled_points':{side:len(pts) for side,pts in paths.items()},
            'distinct_poses':len(cache),'certified_intervals':covered,
            'min_point_gap_BU':min(cache.values()),'unresolved_spans':unresolved}


results={key:certificate(g) for key,g in
         (('A_ring_released',s['without'](stock,s['RING'])),('A2_ring_installed',stock))}
trials={}
for key in ('rear','closer'):
    r=s['route'](stock,person,buds,scale,recipe,cable_layout=key)
    trials[key]={'poses':len(r['samples']),'body_IEM_cable_blocked':r['body_IEM_cable_blocked'],
                 'cable_contact_poses':[{a:row[a] for a in ('t','cable')}
                         for row in r['samples'] if any(row['cable'].values())]}

out={'scope':'590 mm fixed frame-1 shell and anatomy plus IEM bodies; cables excluded from certificate',
     'certificates':results,'separate_rigid_cable_samples_A2':trials,
     'closer_layout_swept_shell_check':cable_certificate(stock,'closer')}
(OUT/'A-path-refinement.json').write_text(json.dumps(out,indent=2)+'\n')
print({k:v for k,v in out.items() if k!='closer_layout_swept_shell_check'},flush=True)
print({k:len(v) if k=='unresolved_spans' else v
       for k,v in out['closer_layout_swept_shell_check'].items()},flush=True)

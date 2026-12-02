"""Check modeled anatomy, three IEM routes per side and two removal paths."""
from collections import Counter
import json
import math
from pathlib import Path
import runpy

import bpy

OUT = Path(__file__).resolve().parent
s = runpy.run_path(str(OUT/'compare.py'))
app, base, fit, previous = (s[k] for k in ('app','base','fit','previous'))
SIZE = 590


def route_matrix(pose,t,mode):
    x,y,z,pitch,yaw = pose
    arc = math.sin(math.pi*t)
    offset, travel, bend, twist = (0,.6,22,0) if mode=='rear_pitch' else (.1,.82,12,8)
    return app.transform(x=x*t+offset*arc,y=y*t+travel*arc,z=z*t-5.45*(1-t),
                         pitch=pitch*t+bend*arc,yaw=yaw*t+twist*arc)


def removal(geo,pose,scale):
    # t=1 seated, t=0 outside. Evaluate original approach paths in reverse.
    boxes = fit.assign_bounds(geo)
    body,_ = fit.anatomy(scale,SIZE)
    buds = app.prev.headset(body,scale)
    result = {}
    for mode in ('rear_pitch','mild'):
        samples = []
        by_body, by_bud = Counter(),Counter()
        for i in range(121):
            t = (120-i)/120
            matrix = route_matrix(pose,t,mode)
            body_hits = app.contact(geo,boxes,body,matrix)
            iem_hits = app.contact(geo,boxes,buds,matrix)
            for count,hits in ((by_body,body_hits),(by_bud,iem_hits)):
                count.update(f'{anatomy}: {component}' for anatomy,components in hits.items()
                             for component in components)
            samples.append({'seated_fraction':t,'body':{k:list(v) for k,v in body_hits.items()},
                            'IEM':{k:list(v) for k,v in iem_hits.items()}})
        result[mode] = {'samples':samples,'body_blocked':sum(bool(r['body']) for r in samples),
            'body_or_IEM_blocked':sum(bool(r['body'] or r['IEM']) for r in samples),
            'body_part_counts':dict(by_body),'IEM_part_counts':dict(by_bud)}
    return result


def analyze():
    assert Path(bpy.data.filepath).resolve()==s['RESULT']
    scale = json.loads((s['s']['old']['PREV']/'comparison.json').read_text())['reference_mm_per_BU']
    labels = {'baseline':s['C_SOURCE'],**{k:v for k,v in s['LABELS'].items() if k!='ideal'}}
    original = app.meshes(bpy.data.scenes[s['s']['REFERENCE']])
    out = {}
    for key,label in labels.items():
        scene = bpy.data.scenes[label]
        geo = app.meshes(scene)
        dg = bpy.context.evaluated_depsgraph_get()
        geo.update({s['pad_name'](o):base.mesh_data(o,dg)
                    for o in scene.objects if o.name.startswith('STEP 2.10 pad ')})
        if key=='C':
            assert {n for n in geo if n.startswith('STEP 2.10 pad ')} == {
                'STEP 2.10 pad '+name for name in ('crown','L','R')}
        assembly = s['envelope'](geo,original)
        pose = s['ZERO'] if key=='baseline' else tuple(scene['pose_BU_deg'])
        entries = removal(assembly,pose,scale)
        iem = previous.iem_probe(assembly,SIZE,scale,pose)
        out[key] = {'pose':pose,'static':s['contacts'](assembly,SIZE,scale,pose),
            'IEM_routes':{side:{name:{k:v for k,v in row.items() if k!='IEM_trace'}
                          for name,row in routes.items()} for side,routes in iem.items()},
            'removal':entries}
        print(key,[(n,r['body_blocked'],r['body_or_IEM_blocked']) for n,r in entries.items()],flush=True)
    (OUT/'fit.json').write_text(json.dumps({'proxy_head_mm':SIZE,'scale_reference_mm_per_BU':scale,
        'route_score_fields':['shell_contact_samples','body_overlap_samples','body_uncertain_samples'],
        'removal_samples_per_route':121,'results':out},indent=2)+'\n')


if __name__=='__main__':
    analyze()

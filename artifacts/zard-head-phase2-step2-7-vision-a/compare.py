"""STEP 2.7 Policy A. No physical meshes are edited."""
import importlib.util
import itertools
import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

OUT=Path(__file__).resolve().parent
PREV=OUT.parent/'zard-head-phase2-step2-6-b-function'
SOURCE=PREV/'zard-head-step2-6-b-function-comparison.blend'
spec=importlib.util.spec_from_file_location('step26',PREV/'compare.py')
b=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
app,base,fit,prior=b.app,b.base,b.fit,b.prior
TRIAL='STEP 2.6 | B chin closure removed + tail 20 trial'
NOMINAL='STEP 2.7 | A fixed B nominal'
SELECTED='STEP 2.7 | A fixed B pose and support trial'
COMBO='STEP 2.7 | A entry candidate, tail +20 trial'
SIZES=b.SIZES
ZERO=(0,0,0,0,0)
VISIBLE=('front','mixer','mixer_down20','left45','right45','left90','right90')


def pose_matrix(p):
    x,y,z,pitch,yaw=p
    return app.transform(x=x,y=y,z=z,pitch=pitch,yaw=yaw)


def points(body,spec,scale,pose,geo):
    m=pose_matrix(pose)
    pivot=m@base.PIVOT
    b=spec['cranium'][1][1]
    mixer=base.CENTER+Vector((0,-536,-465))/scale
    out={}
    for side,sign in (('L',-1),('R',1)):
        e=m@(base.CENTER+Vector((sign*32,-b+19.4372188105,-15))/scale)
        ring=geo[f'Eye{side}_OuterRing']['v']
        c=Vector(tuple(sum(v[i] for v in ring)/len(ring) for i in range(3)))
        paths={}
        for k in ('front','mixer','mixer_down20','ring'):
            ends=[]
            for dx,dz in itertools.product((-.20,0,.20),(-.12,0,.12)):
                if k=='front':
                    q=base.CENTER+Vector((dx,-5,dz-.15))
                elif k=='ring':
                    aperture=c+Vector((dx*.35,0,dz*.58))
                    q=aperture+2*(aperture-e).normalized()
                else:
                    q=mixer+Vector((dx,0,dz))
                    if k=='mixer_down20':
                        q=pivot+base.rotate((20,0,0)).transposed()@(q-pivot)
                ends.append(q)
            paths[k]=ends
        for ang,label in ((-45,'left45'),(45,'right45'),(-90,'left90'),(90,'right90')):
            a=math.radians(ang)
            paths[label]=[e+5*(m.to_3x3()@Vector((math.sin(a),-math.cos(a),0)))]
        out[side]={'eye':e,'ring_delta':c-e,'paths':paths}
    return out


def first(trees,e,q):
    return base.measure_surface(trees,e,(q-e).normalized(),(q-e).length)


def search(geo,trees,scale):
    candidates=list(itertools.product((-.18,-.09,0,.09,.18),(-.22,-.11,0,.11,.22),
                                     (-.20,-.10,0,.10,.20),(-12,-6,0,6,12),(-14,-7,0,7,14)))
    boxes=fit.assign_bounds(geo)
    out={}
    for size in SIZES:
        body,spec=fit.anatomy(scale,size)
        rows=[]
        for p in candidates:
            rays=points(body,spec,scale,p,geo)
            flags={}
            for side,x in rays.items():
                flags[side]={k:((h:=first(trees,x['eye'],r[len(r)//2])) and h['part'])
                             for k,r in x['paths'].items()}
            ns=[sum(not z[key] for z in flags.values()) for key in VISIBLE]
            rows.append({'pose':p,'blockers':flags,'counts':ns})
        def ranking(r):
            n=r['counts']
            position=sum((x/.18)**2 for x in r['pose'][:3])+sum((x/12)**2 for x in r['pose'][3:])
            return (-min(n[0],n[1]),-sum(n[:2]),-n[2],-sum(n[3:]),position,r['pose'])
        shortlist=sorted(rows,key=ranking)[:32]
        if not any(r['pose']==ZERO for r in shortlist):
            shortlist.append(next(r for r in rows if r['pose']==ZERO))
        for r in shortlist:
            state=app.contact(geo,boxes,body,pose_matrix(r['pose']))
            r['body']={n:list(v) for n,v in state.items()}
        best=next(r for r in shortlist if not r['body'])
        out[str(size)]={'all':rows,'selected':best,'shortlist_count':len(shortlist)}
        print(size,best['pose'],best['counts'],flush=True)
    return out


def support_plans(original):
    return {'high':original['raised supports'],
            'posterior':{k:(v|{'center':(v['center'][0],v['center'][1]+.18,v['center'][2])})
                         for k,v in original['raised supports'].items()}}


def support_blocks(e,q,markers):
    d=q-e
    for n,p in markers.items():
        c=Vector(p['center'])
        u=max(0,min(1,(c-e).dot(d)/d.length_squared))
        if (e+u*d-c).length <=p['radius_BU']:
            return n
    return None


def audit_vision(geo,sets,scale,p,size,plans):
    body,spec=fit.anatomy(scale,size)
    rays=points(body,spec,scale,p,geo)
    out={}
    for side,record in rays.items():
        e=record['eye']
        out[side]={'eye':tuple(e),'ring_delta':tuple(record['ring_delta']),'rays':{}}
        for n,ends in record['paths'].items():
            out[side]['rays'][n]=[{'target':tuple(q),'hits':{k:first(t,e,q) for k,t in sets.items()},
                                    'support':{k:support_blocks(e,q,pads) for k,pads in plans.items()}}
                                   for q in ends]
    return out


def entry_probe(geo, size, scale, pose):
    boxes=fit.assign_bounds(geo)
    person,_=fit.anatomy(scale,size)
    out={}
    for mode in ('rear_pitch','mild'):
        rows=[]
        for i in range(121):
            t=i/120
            x,y,z,p,w=pose
            v=math.sin(math.pi*t)
            if mode=='rear_pitch':
                m=app.transform(x=x*t,y=y*t+.6*v,z=z*t-5.45*(1-t),pitch=p*t+22*v,yaw=w*t)
            else:
                m=app.transform(x=x*t+.1*v,y=y*t+.82*v,z=z*t-5.45*(1-t),pitch=p*t+12*v,yaw=w*t+8*v)
            hits=app.contact(geo,boxes,person,m)
            rows.append({'t':t,'contacts':{n:{k:q['helmet_point'] for k,q in d.items()} for n,d in hits.items()}})
        out[mode]=rows
    return out


def iem_probe(geo,size,scale,pose):
    trees=app.MeshTrees(geo)
    person,_=fit.anatomy(scale,size)
    buds=app.prev.headset(person,scale)
    m=pose_matrix(pose)
    rec={}
    for side,(c,_) in buds.items():
        sign=1 if side=='R' else -1
        def mark(x,y,z):
            return m@(c+Vector((sign*x,y,z))/scale)
        rec[side]={}
        for label,dy in (('front',-52),('rear',52),('hook',43)):
            x=42 if label=='hook' else 18
            route=((x,dy,-167),(x,dy*.7,-96),(17,dy*.3,-40),(13,0,0))
            probes={}
            for n,radius,hy,hz,pad in (('finger_front',8,-9,0,0),('finger_back',8,9,0,0),('palm',23,0,-43,10)):
                trace=prior.contact_route(trees,person,m,[mark(px+pad,py+hy,pz+hz) for px,py,pz in route],radius,scale)
                probes[n]=prior.route_score(trace)
            tissue={n:a for n,a in person.items() if n!=f'ear_{side}'}
            sphere=prior.contact_route(trees,tissue,m,[mark(0,0,0),mark(18,-6,-5),*[mark(*r) for r in reversed(route[:-1])]],7,scale)
            r=Vector((6,6.5,7))/scale
            bodyfit=fit.closest(fit.solid_readings(geo,m@c,r,m.to_3x3()))
            rec[side][label]={'hand':probes,'IEM':prior.route_score(sphere),'seated_IEM':bodyfit,
                              'IEM_trace':sphere if label=='rear' else None}
    return rec


def placement(scene,scale,size,pose,plans=None):
    for c in scene.collection.children:
        if 'candidate pose' in c.name or 'fit guides' in c.name:
            c.hide_viewport=True
    existing={c.name for c in scene.collection.children}
    person,_=fit.anatomy(scale,size)
    app.add_guides(scene,size,person,app.prev.headset(person,scale),pose_matrix(pose))
    added=[c for c in scene.collection.children if c.name not in existing]
    assert len(added)==1
    added[0].name='STEP 2.7 | 590 mm comparison pose'
    if plans:
        b.marker_scene(scene,{'raised supports':plans['high'],'posterior comparison':plans['posterior']})


def check_frames(target,labels,reference_label,trial_label):
    bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False)
    scenes={n:bpy.data.scenes[n] for n in (*labels,reference_label,trial_label)}
    objects={n:app.physical_objects(s) for n,s in scenes.items()}
    for i in range(1,110):
        data={}
        for n,scene in scenes.items():
            bpy.context.window.scene=scene
            scene.frame_set(i)
            data[n]=app.prev.step2.mesh_map(objects[n])
        for label in (NOMINAL,SELECTED):
            assert data[label]==data[reference_label]
        assert data[COMBO]==data[trial_label]


def main():
    assert Path(bpy.data.filepath).resolve()==SOURCE.resolve()
    sha=base.sha(SOURCE)
    ref_label=b.stage.LABELS['B']
    ref=bpy.data.scenes[ref_label]
    trial=bpy.data.scenes[TRIAL]
    original=app.meshes(bpy.data.scenes[app.CURRENT])
    geo=app.meshes(ref)
    with_trial=app.meshes(trial)
    previous=json.loads((PREV/'comparison.json').read_text())
    scale=previous['scale']
    plans=support_plans(previous['supports'])
    subject={n:g for n,g in geo.items() if not n.startswith('Tail02_')}
    trees={n:base.mesh_tree(g) for n,g in subject.items()}
    outer=app.prev.outer_dome(geo)
    sets={'fixed':trees,'outer_dome_only':(trees|{base.DOME:base.mesh_tree(outer)}),
          'dome_omitted_diagnostic':{n:g for n,g in trees.items() if n!=base.DOME},
          'ring_omitted_diagnostic':{n:g for n,g in trees.items() if n!=base.RING}}
    data={'source_sha256':sha,'reference_mm_per_BU':scale,'search':search(geo,trees,scale),
          'supports':plans,'results':{}}
    for key,pads in plans.items():
        for label,p in pads.items():
            distance,part,_=fit.ball_helmet(trees,Vector(p['center']),p['radius_BU'])
            p['nearest_shell_BU']=distance
            p['nearest_part']=part
    for s in SIZES:
        optimum=data['search'][str(s)]['selected']['pose']
        values={}
        for label,pose in (('nominal',ZERO),('selected',optimum)):
            values[label]={'vision':audit_vision(geo,sets,scale,pose,s,plans),
                           'entry_fixed':entry_probe(geo,s,scale,pose),
                           'entry_combo':entry_probe(with_trial,s,scale,pose),
                           'IEM':iem_probe(geo,s,scale,pose)}
        data['results'][str(s)]=values
        print('Checked routes',s,flush=True)
    for name in list(bpy.data.scenes.keys()):
        if name not in (app.CURRENT,ref_label,TRIAL):
            bpy.data.scenes.remove(bpy.data.scenes[name])
    scenes={}
    optimum=data['search']['590']['selected']['pose']
    for label,src,pose in ((NOMINAL,ref,ZERO),(SELECTED,ref,optimum),(COMBO,trial,optimum)):
        scene=prior.clone(src,label)
        placement(scene,scale,590,pose,plans if label==SELECTED else None)
        scenes[label]=scene
    bpy.context.window.scene=bpy.data.scenes[app.CURRENT]
    output=OUT/'zard-head-step2-7-vision-a-comparison.blend'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True)
    check_frames(output,scenes,ref_label,TRIAL)
    assert app.meshes(bpy.data.scenes[app.CURRENT])==original
    assert base.sha(SOURCE)==sha and base.sha(base.BASE)==base.BASE_SHA
    (OUT/'comparison.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
    print('PASS: both protected designs and the 109-frame treatment are preserved')


if __name__=='__main__':
    main()

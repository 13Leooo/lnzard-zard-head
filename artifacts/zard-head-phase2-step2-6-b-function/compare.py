"""STEP 2.6 geometric study using the saved STEP 2.5 B scene."""
import importlib.util
import itertools
import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

OUT=Path(__file__).resolve().parent
PREV=OUT.parent/'zard-head-phase2-step2-5-stage-scale'
SOURCE=PREV/'zard-head-step2-5-stage-scale-comparison.blend'
spec=importlib.util.spec_from_file_location('step25',PREV/'compare.py')
stage=importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)
prior,app,base,fit=stage.prior,stage.app,stage.base,stage.fit
CHIN,DOME='ChinArmor04',base.DOME
SIZES=stage.SIZES
SCENES={
 'fixed':'STEP 2.6 | B exterior held',
 'inside':'STEP 2.6 | B chin closure removed',
 'edge':'STEP 2.6 | unapproved chin edge relief',
 'ear':'STEP 2.6 | unapproved ear access',
 'sight':'STEP 2.6 | unapproved direct sight',
}


def nominal():
    return {'sizes':{str(s):{'best':{'pose':(0,0,0,0)}} for s in SIZES}}


def visibility_counts(trees,rays):
    return sum(base.measure_surface(trees,e,(p-e).normalized(),(p-e).length) is None for e,p in rays)


def seats(geo,trees,scale):
    boxes=fit.assign_bounds(geo)
    result={}
    for size in SIZES:
        person,_=fit.anatomy(scale,size)
        records=[]
        for y,z,p,t in itertools.product((-.12,0,.12),(-.10,0,.10),(0,7),(0,8)):
            pose=(y,z,p,t)
            m=app.transform(y=y,z=z,pitch=p,yaw=t)
            hit=app.contact(geo,boxes,person,m)
            context={'sizes':{str(s):{'best':{'pose':pose}} for s in SIZES}}
            targets=prior.look_points(context,scale)[str(size)]
            left,right=(targets[key] for key in ('L','R'))
            counts={n:visibility_counts(trees,left[n]+right[n]) for n in left}
            records.append({'pose':pose,'parts':{n:list(c) for n,c in hit.items()},'visibility':counts})
        best=min(records,key=lambda r:(sum(map(len,r['parts'].values())), -sum(r['visibility'].values()),
                                       sum(abs(x) for x in r['pose'])))
        result[str(size)]={'best':best,'records':records}
    return {'sizes':result}


def entry(geo,poses,scale):
    boxes=fit.assign_bounds(geo)
    out={}
    for s in SIZES:
        person,_=fit.anatomy(scale,s)
        results={}
        for name in ('rear_pitch','mild_neutral','mild_seated'):
            pose=poses['sizes'][str(s)]['best']['pose'] if name=='mild_seated' else (0,0,0,0)
            y,z,p,w=pose
            rows=[]
            for i in range(121):
                t=i/120
                a=math.sin(math.pi*t)
                if name=='rear_pitch':
                    m=app.transform(y=.60*a,z=-5.45*(1-t),pitch=22*a)
                else:
                    m=app.transform(x=.10*a,y=y*t+.82*a,z=-5.45*(1-t)+z*t,pitch=p*t+12*a,yaw=w*t+8*a)
                hit=app.contact(geo,boxes,person,m)
                rows.append({'t':t,'parts':{n:list(v) for n,v in hit.items()},
                            'chin_points':{n:r[CHIN]['helmet_point'] for n,r in hit.items() if CHIN in r}})
            results[name]=rows
        out[str(s)]=results
    return out


def side_boxes(scale):
    axes=[Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))]
    return [prior.planes(Vector((sgn*1.49,1.015,-.46)),axes,(.69,32/scale,38/scale)) for sgn in (-1,1)]


def sight_boxes(targets):
    boxes=[]
    for mode in ('front','mixer','mixer_down20'):
        for side in ('L','R'):
            pairs=[p for qs in targets.values() for p in qs[side][mode]]
            forward=sum(((t-e).normalized() for e,t in pairs),Vector()).normalized()
            across=forward.cross(Vector((0,0,1))).normalized()
            axes=(forward,across,across.cross(forward).normalized())
            points=[e+(t-e).normalized()*d for e,t in pairs for d in (.20,2.30)]
            lo=[min(a.dot(p) for p in points) for a in axes]
            hi=[max(a.dot(p) for p in points) for a in axes]
            boxes.append(prior.planes(sum((a*(l+h)/2 for a,l,h in zip(axes,lo,hi)),Vector()),
                         axes,[(h-l)/2+.014 for l,h in zip(lo,hi)]))
    return boxes


def supports(geo,scale):
    # Volume reservations only. Marker centers are indexed to a nominal 590 mm head.
    body,_=fit.anatomy(scale,590)
    center,radius=body['cranium']
    trees=app.MeshTrees(geo)
    plans={}
    for label,theta in (('raised supports',.53),('low lateral comparison',.05)):
        tilt=math.sin(theta)
        upper=center.z+radius.z+.065
        pts={'crown':(0,center.y,upper)}
        for side,sign in (('L',-1),('R',1)):
            pts[side]=(sign*(radius.x*math.cos(theta)+.065),center.y+.13,center.z+radius.z*tilt)
        plans[label]={}
        for n,p in pts.items():
            c=Vector(p)
            rad=.06
            shell=fit.ball_helmet(trees,c,rad)
            checks={}
            for s in SIZES:
                parts,_=fit.anatomy(scale,s)
                checks[str(s)]=fit.person_ball(parts,c,rad)
            plans[label][n]={'center':tuple(c),'radius_BU':rad,'shell_margin_BU':shell[0],
                              'shell_part':shell[1],'body':checks}
    return plans


def pad_block_count(route,pads):
    return sum(any((Vector(row['point_BU'])-Vector(p['center'])).length < p['radius_BU']+route['radius_mm']/SCALE
                   for p in pads.values()) for row in route['samples'])


def iem_metrics(raw,plans=None):
    out={}
    for s,ss in raw.items():
        out[s]={}
        for side,rs in ss.items():
            out[s][side]={}
            for mode,r in rs.items():
                fingers=[r['hand'][k] for k in ('front digit','rear digit')]
                # A reduced grasp envelope checks two fingertips at the same
                # endpoint while the palm keeps clearance. Grip force is unknown.
                ends=[f['trace']['samples'][-1] for f in fingers+[r['hand']['palm']]]
                grip_shell=sum(x['shell_margin_BU']<0 for x in ends)
                grip_body=sum(bool(x['body']) for x in ends)
                bv=r['IEM']['compact']
                trace=bv['sweep']['samples']
                inset=[v for v in trace if (Vector(v['point_BU'])-Vector(trace[0]['point_BU'])).length* SCALE<=18.01]
                local=sum(v['shell_margin_BU']<0 or 'overlap' in v['body'].values() for v in inset)
                onward=trace[len(inset):]
                outgoing=sum(v['shell_margin_BU']<0 or 'overlap' in v['body'].values() for v in onward)
                entry_path=list(reversed(trace))
                out[s][side][mode]={'hand':[v['counts'] for v in r['hand'].values()],
                    'grasp_end':{'shell':grip_shell,'body_or_uncertain':grip_body},
                    'static_compact':bv['static'],'local_withdraw_or_insert':local,
                    'carry_out_or_in':outgoing,'full_sweep':bv['counts'],'sample_count':len(entry_path),
                    'support_conflicts':{name:sum(pad_block_count(v['trace'],pads) for v in r['hand'].values())
                                         for name,pads in (plans or {}).items()}}
    return out


def marker_scene(scene,plans):
    bpy.context.window.scene=scene
    for label,pts in plans.items():
        collection=bpy.data.collections.new('STEP 2.6 | '+label)
        scene.collection.children.link(collection)
        for n,v in pts.items():
            bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=12,
                radius=v['radius_BU'],location=v['center'])
            o=bpy.context.object
            o.name=f'Support envelope | {n}'
            o.display_type='WIRE'
            o.hide_render=True
            for old in list(o.users_collection):
                old.objects.unlink(o)
            collection.objects.link(o)
        collection.hide_viewport=label!='raised supports'


def same_tail(source,scenes):
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    root=bpy.data.scenes[stage.LABELS['B']]
    names=[n for n in app.physical_objects(root) if n.startswith('Tail02_') or n.startswith('Panel')]
    for frame in range(1,110):
        original=None
        for label in (root.name,*scenes):
            scene=bpy.data.scenes[label]
            bpy.context.window.scene=scene
            scene.frame_set(frame)
            all_objects=app.physical_objects(scene)
            found=app.prev.step2.mesh_map({n:all_objects[n] for n in names})
            if original is None:
                original=found
            else:
                assert found==original


def main():
    global SCALE
    assert Path(bpy.data.filepath).resolve()==SOURCE.resolve()
    src_hash=base.sha(SOURCE)
    reference=bpy.data.scenes[stage.LABELS['B']]
    geometry=app.meshes(reference)
    current=app.meshes(bpy.data.scenes[app.CURRENT])
    SCALE=json.loads((PREV/'comparison.json').read_text())['reference_mm_per_BU']
    trees={n:base.mesh_tree(m) for n,m in geometry.items() if not n.startswith('Tail02_')}
    positions=seats(geometry,trees,SCALE)
    targets=prior.look_points(positions,SCALE)
    plans=supports(geometry,SCALE)
    inside=geometry|{CHIN:{'v':geometry[CHIN]['v'],'t':geometry[CHIN]['t'][:8]}}
    normals=[Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))]
    clip=prior.planes(Vector((0,.87,-1.97)),normals,(1.85,.90,.52))
    edge,edge_areas=prior.cut_set(inside,[clip],(CHIN,))
    ear,ear_areas=prior.cut_set(geometry,side_boxes(SCALE),(DOME,'LeftWedgeArmor','RightWedgeArmor'))
    sight,sight_areas=prior.cut_set(geometry,sight_boxes(targets),
                      (DOME,'CentralArmor','LeftWedgeArmor','RightWedgeArmor','MouthMesh02','MouthFrame02'))
    data={'scale':SCALE,'source_sha256':src_hash,'seat_search':positions,'supports':plans,
          'cut_BU2':{'edge':edge_areas,'ear':ear_areas,'sight':sight_areas},
          'variants':{},'sections':{}}
    variants={'fixed':geometry,'inside':inside,'edge':edge,'ear':ear,'sight':sight}
    for label,g in variants.items():
        scene=prior.clone(reference,SCENES[label])
        areas={'inside':{CHIN:1},'edge':edge_areas,'ear':ear_areas,'sight':sight_areas}.get(label,{})
        if areas:
            prior.display_geometry(scene,g,areas)
        for c in scene.collection.children:
            if 'candidate pose' in c.name:
                c.hide_viewport=True
        if label=='fixed':
            marker_scene(scene,plans)
        rec={}
        if label in ('fixed','inside','edge'):
            rec['entry']=entry(g,positions,SCALE)
        if label in ('fixed','ear'):
            routes=prior.ears(g,positions,SCALE,label=='ear')
            rec['iem']=iem_metrics(routes,plans if label=='fixed' else None)
            rec['iem_traces_590']=routes['590']
        if label in ('fixed','sight'):
            rec['vision']=prior.vision(g,targets,positions,SCALE)
        data['sections'][label]={n:base.section_segments(m,0,.001) for n,m in g.items()
                                 if n in (DOME,CHIN,base.RING,'CentralArmor','MouthMesh02')}
        data['variants'][label]=rec
        print('Measured',label,flush=True)
    bpy.context.window.scene=bpy.data.scenes[app.CURRENT]
    target=OUT/'zard-head-step2-6-b-function-comparison.blend'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    same_tail(target,SCENES.values())
    assert app.meshes(bpy.data.scenes[app.CURRENT])==current
    assert app.meshes(bpy.data.scenes[SCENES['fixed']])==geometry
    assert base.sha(SOURCE)==src_hash and base.sha(base.BASE)==base.BASE_SHA
    (OUT/'comparison.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
    print('PASS: original hashes, B protection and tail/spikes over 109 frames')


if __name__=='__main__':
    main()

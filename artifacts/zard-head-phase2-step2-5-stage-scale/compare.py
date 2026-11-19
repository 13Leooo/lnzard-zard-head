"""Compare uniform stage-shell scaling, with fixed-size wearer proxies."""
import importlib.util
import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

OUT=Path(__file__).resolve().parent
PREV=OUT.parent/'zard-head-phase2-step2-4-access-view'
SOURCE=PREV/'zard-head-step2-4-access-view-comparison.blend'
spec=importlib.util.spec_from_file_location('step24',PREV/'compare.py')
prior=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
app,base,fit=prior.app,prior.base,prior.fit
SIZES=prior.SIZES
PIVOT=base.CENTER.copy()
CANDIDATES={'Current':1., 'A':1.10,'B':1.20,'C':1.30}
LABELS={'Current':app.CURRENT, **{n:f'STEP 2.5 | {n} {s:.2f}x' for n,s in CANDIDATES.items() if n!='Current'}}
ROUTES=('vertical','rearward_pitch','forward_bias','compound_left','compound_right')


def mount(scene,s):
    objects=app.physical_objects(scene)
    parents=set()
    for obj in objects.values():
        top=obj
        while top.parent:
            top=top.parent
        parents.add(top)
    root=bpy.data.objects.new('STEP 2.5 | uniform shell scale',None)
    scene.collection.objects.link(root)
    for obj in parents:
        obj.parent=root
    root.matrix_basis=Matrix.Translation(PIVOT)@Matrix.Scale(s,4)@Matrix.Translation(-PIVOT)
    bpy.context.view_layer.update()


def frames_check(scenes):
    expected_keys=set(app.physical_objects(scenes['Current']))
    objects={k:app.physical_objects(s) for k,s in scenes.items()}
    max_error=0.
    for f in range(1,110):
        original=None
        for k,s in scenes.items():
            bpy.context.window.scene=s
            s.frame_set(f)
            assert set(objects[k])==expected_keys
            dg=bpy.context.evaluated_depsgraph_get()
            result={n:base.mesh_data(o,dg) for n,o in objects[k].items()}
            if original is None:
                original=result
                continue
            scale=CANDIDATES[k]
            for n,mesh in result.items():
                assert mesh['t']==original[n]['t'] and len(mesh['v'])==len(original[n]['v'])
                max_error=max(max_error,max((Vector(v)-(PIVOT+scale*(Vector(p)-PIVOT))).length
                                            for v,p in zip(mesh['v'],original[n]['v'])))
    assert max_error<5e-6,max_error
    for s in scenes.values():
        bpy.context.window.scene=s
        s.frame_set(1)
    return max_error


def entry(geo,scale):
    boxes=fit.assign_bounds(geo)
    out={}
    for size in SIZES:
        person,_=fit.anatomy(scale,size)
        routes={}
        for label in ROUTES:
            rows=[]
            for i in range(121):
                t=i/120
                m=app.path_pose(t,label,(0,0,0,0))
                # Begin a little lower to clear the floor-facing tail at 1.30.
                m.translation.z-=.65*(1-t)
                body=app.contact(geo,boxes,person,m)
                rows.append({'t':t,'hit':{n:list(p) for n,p in body.items()}})
            routes[label]=rows
        out[str(size)]=routes
    return out


def measured_opening(trees, s):
    out={}
    for label,level in (('dome_lip',-.55),('ring_center',.27)):
        center=PIVOT+s*(Vector((0,.96,level))-PIVOT)
        readings={}
        for axis,n in ((0,'width'),(1,'depth')):
            hits=[base.measure_surface(trees,center,Vector(tuple(sign*(i==axis) for i in range(3)))) for sign in (-1,1)]
            readings[n]=sum(h['distance_BU'] for h in hits) if all(hits) else None
        out[label]=readings|{'z_BU':center.z}
    return out


def internal(geo,trees,scale):
    out={}
    for size in SIZES:
        body,_=fit.anatomy(scale,size)
        c,r=body['cranium']
        hits={}
        for n,d in (('crown',(0,0,1)),('front',(0,-1,0)),('back',(0,1,0)),
                    ('left',(-1,0,0)),('right',(1,0,0))):
            direction=Vector(d)
            v=base.measure_surface({base.DOME:trees[base.DOME]},c,direction)
            h=fit.solid_ray((c,r),c,direction)
            hits[n]={'gap_BU':v['distance_BU']-h if v else None,'shell':v,'head_point':tuple(c+h*direction)}
        body_hits={n:{p:v['rho'] for p,v in h.items()} for n,h in app.contact(geo,fit.assign_bounds(geo),body,Matrix.Identity(4)).items()}
        out[str(size)]={'gaps':hits,'body_intersections':body_hits,'head_box_BU':base.vector_list((c,r))}
    return out


def vision_check(geo,trees,nominal,scale):
    targets=prior.look_points(nominal,scale)
    result=prior.vision(geo,targets,nominal,scale)
    for size,row in result.items():
        for side,r in row.items():
            eye=Vector(r['front'][4]['eye'])
            target=Vector(r['existing_eye_targets'][4]['target'])
            r['ring_relative_BU']=tuple(target-eye)
            r['safety_45']={}
            for angle in (-45,45):
                q=math.radians(angle)
                r['safety_45'][str(angle)]=base.measure_surface(trees,eye,Vector((math.sin(q),-math.cos(q),0)),5)
    return result


def summarize_ears(data):
    return {s:{side:{route:{'hand':{n:v['counts'] for n,v in r['hand'].items()},
                 'IEM':{n:{'static':v['static'],'counts':v['counts']} for n,v in r['IEM'].items()}}
                     for route,r in routes.items()} for side,routes in ears.items()} for s,ears in data.items()}


def weights(geo):
    a=0.
    first=Vector()
    for n,m in geo.items():
        if n==base.RING:
            continue
        vertices=[Vector(v) for v in m['v']]
        for i,j,k in m['t']:
            p,q,r=(vertices[t] for t in (i,j,k))
            area=(q-p).cross(r-p).length/2
            a+=area
            first+=area*(p+q+r)/3
    cg=first/a
    arm=math.hypot(cg.x-base.PIVOT.x,cg.y-base.PIVOT.y)
    return {'area_BU2':a,'area_center_BU':tuple(cg),'horizontal_arm_BU':arm,'area_arm_index':a*arm}


def guides(scene,scale):
    for size in (590,600):
        body,_=fit.anatomy(scale,size)
        app.add_guides(scene,size,body,app.prev.headset(body,scale),Matrix.Identity(4))
    for item in scene.collection.children:
        if 'candidate pose' in item.name or 'fit guides' in item.name:
            item.hide_viewport=True


def main():
    source_sha=base.sha(SOURCE)
    assert Path(bpy.data.filepath).resolve()==SOURCE.resolve()
    curr=bpy.data.scenes[app.CURRENT]
    scenes={'Current':curr}
    for key,s in CANDIDATES.items():
        if key=='Current':
            continue
        scene=prior.clone(curr,LABELS[key])
        scene['review']='STEP 2.5 scaled shell only / no adoption'
        mount(scene,s)
        scenes[key]=scene
    plus=bpy.data.scenes[prior.FIXED]
    for scene in list(bpy.data.scenes):
        if scene not in (*scenes.values(),plus):
            bpy.data.scenes.remove(scene)
    scale=json.loads((PREV/'comparison.json').read_text())['scale']
    nominal={'sizes':{str(s):{'best':{'pose':[0,0,0,0]}} for s in SIZES}}
    report={'source_sha256':source_sha,'reference_mm_per_BU':scale,'pivot_BU':tuple(PIVOT),'results':{}}
    for k,scene in scenes.items():
        geo=app.meshes(scene)
        trees={n:base.mesh_tree(m) for n,m in geo.items() if not n.startswith('Tail02_')}
        ears=prior.ears(geo,nominal,scale)
        report['results'][k]={'factor':CANDIDATES[k],
            'bounds':base.bounds([v for n,m in geo.items() if n!=base.RING for v in m['v']]),
            'opening':measured_opening(trees,CANDIDATES[k]),'internal':internal(geo,trees,scale),
            'entry':entry(geo,scale),'ears':summarize_ears(ears),'ear_trace_590R':ears['590']['R']['under_rear'],
            'vision':vision_check(geo,trees,nominal,scale),'mass_proxy':weights(geo),
            'sections':{n:base.section_segments(m,0,.001) for n,m in geo.items()}}
        if k!='Current':
            guides(scene,scale)
        print('Measured',k,flush=True)
    bpy.context.window.scene=curr
    target=OUT/'zard-head-step2-5-stage-scale-comparison.blend'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False)
    report['evaluated_109_frames_max_error_BU']=frames_check({n:bpy.data.scenes[label] for n,label in LABELS.items()})
    assert base.sha(SOURCE)==source_sha and base.sha(base.BASE)==base.BASE_SHA
    (OUT/'comparison.json').write_text(json.dumps(report,separators=(',',':'))+'\n')
    print('PASS: saved scenes match uniform scale on all 109 frames')


if __name__=='__main__':
    main()

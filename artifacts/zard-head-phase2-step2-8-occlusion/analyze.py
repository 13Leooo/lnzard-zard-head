"""Ray/eye-aperture study. Adds only guides to a separate Blender file."""
from collections import Counter, defaultdict
import importlib.util
import itertools
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT=Path(__file__).resolve().parent
PREV=OUT.parent/'zard-head-phase2-step2-7-vision-a'
SOURCE=PREV/'zard-head-step2-7-vision-a-comparison.blend'
spec=importlib.util.spec_from_file_location('step27', PREV/'compare.py')
previous=importlib.util.module_from_spec(spec)
spec.loader.exec_module(previous)
app,base,fit,b,prior=previous.app,previous.base,previous.fit,previous.b,previous.prior
LABELS={'neutral':'STEP 2.8 | A B C nominal rays','lowered':'STEP 2.8 | A B C lowered pose'}
POSES={'neutral':previous.ZERO,'forward':(0,-.15,0,0,0),'raised':(0,0,.15,0,0),
       'pitch':(0,0,0,12,0),'lowered':(0,.11,-.20,6,0)}
PROFILES=('fixed','ring_up','ring_down','ring_off')
FIELDS=('front','mixer','mixer_down20','left45','right45','left90','right90')


def vlist(vs):
    return [tuple(v) for v in vs]


def loop_mesh(geo, half, top):
    """Extract the inner boundary of the actual tessellated annulus."""
    offset=0 if top else half
    vertices=[Vector(v) for v in geo['v']]
    triangles=[t for t in geo['t'] if all(offset<=i<offset+half for i in t)]
    edges=Counter(tuple(sorted((i,j))) for t in triangles for i,j in zip(t,t[1:]+t[:1]))
    adj=defaultdict(list)
    for (i,j),count in edges.items():
        if count==1:
            adj[i].append(j)
            adj[j].append(i)
    assert adj and all(len(z)==2 for z in adj.values())
    remaining=set(adj)
    candidates=[]
    while remaining:
        start=min(remaining)
        loop=[start]
        prev,current=start,adj[start][0]
        while current!=start:
            loop.append(current)
            a,c=adj[current]
            prev,current=current,c if a==prev else a
        remaining.difference_update(loop)
        candidates.append([vertices[i] for i in loop])
    assert len(candidates)==2
    def area(vs):
        return sum((a.cross(c) for a,c in zip(vs,vs[1:]+vs[:1])),Vector()).length/2
    ring=min(candidates,key=area)
    center=sum(ring,Vector())/len(ring)
    fan=[(0,i+1,(i+1)%len(ring)+1) for i in range(len(ring))]
    return ring,center,BVHTree.FromPolygons([center,*ring],fan,all_triangles=True)


def apertures(geo):
    result={}
    for side in ('L','R'):
        result[side]={}
        for part in ('OuterRing','AnnularSupport'):
            mesh=geo[f'Eye{side}_{part}']
            assert len(mesh['v'])%2==0
            for top in (True,False):
                key=part+('_front' if top else '_back')
                rim,center,tree=loop_mesh(mesh,len(mesh['v'])//2,top)
                result[side][key]={'rim':rim,'center':center,'tree':tree}
    return result


def traces_index(meshes):
    trees={n:base.mesh_tree(m) for n,m in meshes.items() if not n.startswith('Tail02_')}
    # Preserve face provenance: the dome has separate matched inner and outer grids.
    layer=base.RINGS*base.SIDES+1
    d=meshes[base.DOME]
    for label,mask in (('dome_outer',lambda t:max(t)<layer),
                       ('dome_inner',lambda t:min(t)>=layer),
                       ('dome_rim',lambda t:min(t)<layer<=max(t))):
        trees[label]=base.mesh_tree({'v':d['v'],'t':[t for t in d['t'] if mask(t)]})
    trees.pop(base.DOME)
    return trees


def ray(trees,start,end):
    direction=(end-start).normalized()
    n=(end-start).length
    hits=[]
    for part,tree in trees.items():
        p,_,_,d=tree.ray_cast(start,direction,n)
        if p is not None:
            hits.append({'part':part,'point':tuple(p),'distance':d})
    return sorted(hits,key=lambda v:(round(v['distance'],8),v['part']))


def classify(hit):
    if not hit:
        return 'clear'
    if hit['part'] in ('dome_inner',base.RING) or hit['part'].endswith('AnnularSupport'):
        return 'A'
    return 'C'


def by_profile(trees,geo):
    out={'fixed':trees}
    for name,z in (('ring_up',.14),('ring_down',-.14),('ring_off',0)):
        group={n:t for n,t in trees.items() if n!=base.RING}
        if name!='ring_off':
            m=geo[base.RING]
            group[base.RING]=base.mesh_tree({'v':[(x,y,p+z) for x,y,p in m['v']],'t':m['t']})
        out[name]=group
    return out


def targets(geo,ap,scale,size,pose):
    body,specs=fit.anatomy(scale,size)
    previous_rays=previous.points(body,specs,scale,pose,geo)
    out={}
    for side,data in previous_rays.items():
        eye=data['eye']
        record={key:data['paths'][key] for key in FIELDS}
        port=ap[side]['OuterRing_front']
        rim=port['rim']
        # Aim within the true rim; passage is measured on both faces of both
        # annuli, so aiming at these points alone confers no pass.
        points=[port['center']]+[port['center'].lerp(rim[int(i*len(rim)/16)],.72) for i in range(16)]
        record['aperture_fan']=[q+2*(q-eye).normalized() for q in points]
        out[side]=(eye,record)
    return body,out


def measure_rays(geo,ap,profiles,scale,size,pose):
    _,sides=targets(geo,ap,scale,size,pose)
    output={}
    projected={n:{a:g['tree'] for a,g in r.items()} for n,r in ap.items()}
    gate_order=('AnnularSupport_back','AnnularSupport_front','OuterRing_back','OuterRing_front')
    for side,(eye,records) in sides.items():
        out={}
        for n,ends in records.items():
            rays=[]
            for q in ends:
                hits=ray(profiles['fixed'],eye,q)
                crossings={s:ray(t,eye,q) for s,t in projected.items()}
                count={s:len(h) for s,h in crossings.items()}
                through=[]
                for s,h in crossings.items():
                    if len(h)!=4:
                        continue
                    by_gate={v['part']:v['distance'] for v in h}
                    distances=[by_gate[n] for n in gate_order]
                    if all(a<=z+1e-5 for a,z in zip(distances,distances[1:])) and (
                            not hits or max(distances)<hits[0]['distance']-1e-5):
                        through.append(s)
                rays.append({'q':tuple(q),'first':hits[0] if hits else None,'later_object_hits':hits[1:],
                             'aperture_hits':crossings,'gates':count,'crossed_before_occlusion':through,
                             'clear_via_own_eye':side in through and not hits,
                             'ring_tests':{k:bool(ray(profiles[k],eye,q)) for k in PROFILES if k!='fixed'}})
            out[n]=rays
        output[side]={'eye':tuple(eye),'fields':out}
    return output


def closest_along_segment(e,q,position,rad):
    p=Vector(position)
    d=q-e
    t=max(0,min(1,(p-e).dot(d)/d.length_squared))
    return (e+t*d-p).length <= rad


def guide_planes(aperture,nominal):
    """Two static field stops along the nominal pupil-to-aperture axis."""
    output={}
    for side,ap in aperture.items():
        e=Vector(nominal[side]['eye'])
        d=(ap['AnnularSupport_back']['center']-e).normalized()
        output[side]={'axis':tuple(d),'radius_BU':.08,
                      'centers':vlist(e+d*s for s in (.22,.38))}
    return output


def guide_pass(eye,target,stop):
    d=(target-eye).normalized()
    axis=Vector(stop['axis'])
    factor=d.dot(axis)
    if factor<=1e-7:
        return False
    for p in stop['centers']:
        c=Vector(p)
        t=(c-eye).dot(axis)/factor
        if not 0<t<(target-eye).length or (eye+d*t-c).length>stop['radius_BU']:
            return False
    return True


def internal_options(data,geo,profiles,scale):
    out={}
    boxes=fit.assign_bounds(geo)
    plans=data['supports']
    for s in previous.SIZES:
        body,_=fit.anatomy(scale,s)
        statuses={}
        for name,pose in POSES.items():
            matrix=previous.pose_matrix(pose)
            inv=matrix.inverted()
            fixed=app.contact(geo,boxes,body,matrix)
            rings={}
            for profile,z in (('ring_up',.14),('ring_down',-.14)):
                raw=geo[base.RING]
                shifted={base.RING:{'v':[(x,y,q+z) for x,y,q in raw['v']],'t':raw['t']}}
                hits=app.contact(shifted,fit.assign_bounds(shifted),body,matrix)
                tree=profiles[profile][base.RING]
                matches={n:len(tree.overlap(t)) for n,t in profiles['fixed'].items() if n!=base.RING}
                rings[profile]={'body':{k:list(v) for k,v in hits.items()},'assembly_hits':{n:c for n,c in matches.items() if c}}
            statuses[name]={'body_fixed':{k:list(v) for k,v in fixed.items()},'ring':rings,
               'support_body':{label:{n:fit.person_ball(body,inv@Vector(p['center']),p['radius_BU']) for n,p in v.items()}
                               for label,v in plans.items()}}
        out[str(s)]=statuses
    return out


def mark_changes(data):
    for s,poses in data.items():
        for label,sides in poses.items():
            for side,values in sides.items():
                base_r=poses['neutral'][side]['fields']
                for field,records in values['fields'].items():
                    for i,r in enumerate(records):
                        origin=base_r[field][i]['first']
                        r['class']=classify(r['first'])
                        r['avoided_neutral']=origin['part'] if origin and not r['first'] else None
                        # A ray consistent across positions can still be read as
                        # an exterior constraint. Recovered rays mark B at the
                        # original contact, without changing either mesh.
                        if label!='neutral' and origin and not r['first']:
                            base_r[field][i]['position_avoidable']=True
        for side,eye in poses['neutral'].items():
            for records in eye['fields'].values():
                for r in records:
                    if r.get('position_avoidable'):
                        r['class']='B'


def markers(scene,ap,eye_data,stops):
    colors={'A':(.07,.38,.77,1),'B':(.95,.55,.07,1),'C':(.80,.08,.17,1),
            'clear':(.10,.75,.44,1),'baffle':(.12,.13,.15,1),'rim':(.60,.28,.88,1),'eye':(.1,.8,.85,1)}
    collections={}
    for label,c in colors.items():
        mat=bpy.data.materials.new('STEP 2.8 | '+label)
        mat.diffuse_color=c
        col=bpy.data.collections.new(f'STEP 2.8 | {label}')
        scene.collection.children.link(col)
        collections[label]=(col,mat)
    def line(points,label,tag,closed=False,radius=.007):
        curve=bpy.data.curves.new(tag,'CURVE')
        curve.dimensions='3D'
        curve.bevel_depth=radius
        spl=curve.splines.new('POLY')
        spl.points.add(len(points)-1)
        for p,v in zip(spl.points,points):
            p.co=(*v,1)
        spl.use_cyclic_u=closed
        obj=bpy.data.objects.new(tag,curve)
        col,mat=collections[label]
        col.objects.link(obj)
        curve.materials.append(mat)
        obj.color=colors[label]
    def dot(point,label,name,radius):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12,ring_count=8,radius=radius,location=point)
        obj=bpy.context.object
        obj.name=name
        col,mat=collections[label]
        for existing in list(obj.users_collection):
            existing.objects.unlink(obj)
        col.objects.link(obj)
        obj.data.materials.append(mat)
        obj.color=colors[label]
    for side,stop in stops.items():
        axis=Vector(stop['axis'])
        u=axis.cross(Vector((0,0,1))).normalized()
        v=axis.cross(u)
        for i,p in enumerate(stop['centers']):
            c=Vector(p)
            ring=[c+stop['radius_BU']*(math.cos(a)*u+math.sin(a)*v)
                  for a in (2*math.pi*j/48 for j in range(48))]
            line(ring,'baffle',f'{side} optional field stop {i+1}',True,.006)
    collections['baffle'][0].hide_viewport=True
    for side,info in ap.items():
        for n,r in info.items():
            line(r['rim'],'rim',f'{side} {n}',True,.004)
    for side,d in eye_data.items():
        dot(d['eye'],'eye',f'{side} pupil',.035)
        for field,values in d['fields'].items():
            ids=(0,4,8) if len(values)==9 else ((0,) if len(values)<9 else (0,4,8,12,16))
            for i in ids:
                r=values[i]
                hit=r['first']
                q=hit['point'] if hit else r['q']
                name=f'{side} {field} {i+1}: '+(hit['part'] if hit else 'clear')
                line([d['eye'],q],r['class'],name)
                if hit:
                    dot(q,r['class'],name+' witness',.013)
    for area in bpy.context.screen.areas if bpy.context.screen else ():
        if area.type=='VIEW_3D':
            area.spaces.active.shading.color_type='OBJECT'
    scene['STEP 2.8 legend']='A blue: inner; B amber: pose-specific avoidance; C red: opaque; violet: actual inner rims; green: clear; cyan: pupils'


def snapshot(scene):
    bpy.context.window.scene=scene
    scene.frame_set(1)
    return app.meshes(scene)


def main():
    assert Path(bpy.data.filepath).resolve()==SOURCE.resolve()
    sha=base.sha(SOURCE)
    ref_label=b.stage.LABELS['B']
    ref=bpy.data.scenes[ref_label]
    original=app.meshes(ref)
    current=app.meshes(bpy.data.scenes[app.CURRENT])
    previous_data=json.loads((PREV/'comparison.json').read_text())
    scale=previous_data['reference_mm_per_BU']
    ap=apertures(original)
    trees=traces_index(original)
    profiles=by_profile(trees,original)
    result={str(s):{n:measure_rays(original,ap,profiles,scale,s,p) for n,p in POSES.items()} for s in previous.SIZES}
    mark_changes(result)
    supports=previous_data['supports']
    stops=guide_planes(ap,result['590']['neutral'])
    for size,poses in result.items():
        for label,sides in poses.items():
            for side,info in sides.items():
                for values in info['fields'].values():
                    for r in values:
                        r['passes_guide']=guide_pass(Vector(info['eye']),Vector(r['q']),stops[side])
                        r['support']={n:[k for k,p in pads.items() if closest_along_segment(
                            Vector(info['eye']),Vector(r['q']),p['center'],p['radius_BU'])] for n,pads in supports.items()}
    internal=internal_options(previous_data,original,profiles,scale)
    for key,label in LABELS.items():
        scene=prior.clone(ref,label)
        markers(scene,ap,result['590'][key],stops)
    bpy.context.window.scene=bpy.data.scenes[app.CURRENT]
    path=OUT/'zard-head-step2-8-occlusion-comparison.blend'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False)
    assert snapshot(bpy.data.scenes[app.CURRENT])==current
    scenes=[bpy.data.scenes[n] for n in (ref_label,*LABELS.values())]
    objects={s.name:app.physical_objects(s) for s in scenes}
    for f in range(1,110):
        states=[]
        for s in scenes:
            bpy.context.window.scene=s
            s.frame_set(f)
            states.append(app.prev.step2.mesh_map(objects[s.name]))
        assert states.count(states[0])==len(states)
    assert base.sha(SOURCE)==sha and base.sha(base.BASE)==base.BASE_SHA
    data={'source_sha256':sha,'scale':scale,'poses':POSES,'results':result,'internal':internal,'guide_planes':stops,
          'apertures':{s:{n:{'rim':vlist(r['rim']),'center':tuple(r['center'])}
                         for n,r in v.items()} for s,v in ap.items()}}
    (OUT/'analysis.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
    print('PASS: authentic annular inner boundaries, protected B geometry across 109 frames')


if __name__=='__main__':
    main()

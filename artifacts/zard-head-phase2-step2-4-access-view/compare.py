"""Build STEP 2.4 review scenes from the STEP 2.3 comparison."""
import importlib.util
import itertools
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector

OUT=Path(__file__).resolve().parent
PREV=OUT.parent/'zard-head-phase2-step2-3-calibration'
SOURCE=PREV/'zard-head-step2-3-structure-comparison.blend'
STEP22=OUT.parent/'zard-head-phase2-step2-2-fit'
spec=importlib.util.spec_from_file_location('step22',STEP22/'compare.py')
app=importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)
fit,base=app.fit,app.base
SIZES=(560,580,590,600)
PROFILES={'standard':(10,9,11),'compact':(6,6.5,7)}
FIXED='07 STEP 2.4 protected exterior'
PORT='08 STEP 2.4 unapproved ear openings'
SIGHT='09 STEP 2.4 unapproved sight openings'
EPS=1e-7


def cut_polygon(poly, axis, bound):
    inside,outside=[],[]
    for a,b in zip(poly[-1:]+poly[:-1],poly):
        x,y=axis.dot(a)-bound,axis.dot(b)-bound
        if (x>EPS)!=(y>EPS):
            p=a.lerp(b,x/(x-y))
            inside.append(p)
            outside.append(p)
        (outside if y>EPS else inside).append(b)
    return inside,outside


def planes(center, axes, radii):
    return [(s*axis,(s*axis).dot(center)+r) for axis,r in zip(axes,radii) for s in (-1,1)]


def opened(mesh, boxes):
    """Subtract convex window envelopes from triangles, retaining exterior fragments."""
    vs=[Vector(v) for v in mesh['v']]
    polygons=[[vs[i] for i in tri] for tri in mesh['t']]
    for box in boxes:
        keep=[]
        for poly in polygons:
            # Whole polygon outside any plane cannot touch the opening.
            if any(all(axis.dot(p)>bound+EPS for p in poly) for axis,bound in box):
                keep.append(poly)
                continue
            for axis,bound in box:
                poly,extra=cut_polygon(poly,axis,bound)
                if len(extra)>=3:
                    keep.append(extra)
                if len(poly)<3:
                    break
        polygons=keep
    vertices,triangles,idx=[],[],{}
    for poly in polygons:
        ids=[]
        for p in poly:
            k=tuple(round(a,7) for a in p)
            if k not in idx:
                idx[k]=len(vertices)
                vertices.append(tuple(p))
            ids.append(idx[k])
        for i in range(1,len(ids)-1):
            tri=(ids[0],ids[i],ids[i+1])
            a,b,c=(Vector(vertices[j]) for j in tri)
            if (b-a).cross(c-a).length>1e-9:
                triangles.append(tri)
    result={'v':vertices,'t':triangles}
    def area(g):
        return sum((Vector(g['v'][b])-Vector(g['v'][a])).cross(
                   Vector(g['v'][c])-Vector(g['v'][a])).length/2 for a,b,c in g['t'])
    return result,area(mesh)-area(result)


def cut_set(geo, boxes, eligible):
    changed={}
    areas={}
    for n in eligible:
        mesh,area=opened(geo[n],boxes)
        if area>1e-6:
            changed[n]=mesh
            areas[n]=area
    return geo|changed,areas


def seat_matrix(history,size):
    y,z,pitch,yaw=history['sizes'][str(size)]['best']['pose']
    return app.transform(y=y,z=z,pitch=pitch,yaw=yaw)


def contact_route(trees, body, seat, points, radius, scale):
    route=fit.ball_route(points,radius,scale,trees)
    inv=seat.inverted()
    for row in route['samples']:
        data=fit.person_ball(body,inv@Vector(row['point_BU']),radius/scale)
        row['body']=data
    return route


def route_score(route):
    return (sum(r['shell_margin_BU']<0 for r in route['samples']),
            sum('overlap' in r['body'].values() for r in route['samples']),
            sum('uncertain' in r['body'].values() for r in route['samples']))


def ears(geo, history, scale, lateral=False):
    trees=app.MeshTrees(geo)
    out={}
    for size in SIZES:
        body,_=fit.anatomy(scale,size)
        base_buds=app.prev.headset(body,scale)
        seat=seat_matrix(history,size)
        sides={}
        templates={'under_front':((18,-63,-170),(18,-52,-95),(20,-31,-48),(13,0,0)),
                   'under_rear':((18,63,-170),(18,52,-95),(20,31,-48),(13,0,0)),
                   'under_hook':((52,42,-165),(48,35,-96),(32,31,-45),(21,17,-18),(13,0,0))}
        if lateral:
            templates={'ear_side':((120,0,0),(78,0,0),(42,0,0),(13,0,0))}
        for side,(center,_) in base_buds.items():
            sign=1 if side=='R' else -1
            def point(x,y,z):
                return seat@(center+Vector((sign*x,y,z))/scale)
            result={}
            for label,path in templates.items():
                probes={}
                targets={'front digit':(8,-9,0),'rear digit':(8,9,0),'palm':(23,0,-43)}
                if lateral:
                    # Hand stays to the side, with palm held further outward.
                    targets['palm']=(23,0,0)
                for n,(radius,dy,dz) in targets.items():
                    reach=37 if lateral and n=='palm' else 0
                    probes[n]=contact_route(trees,body,seat,[point(x+reach,y+dy,z+dz) for x,y,z in path],radius,scale)
                movers={}
                for n,radii in PROFILES.items():
                    r=Vector(radii)/scale
                    static=fit.closest(fit.solid_readings(geo,seat@center,r,seat.to_3x3()))
                    # IEM swept in a bounding sphere; intentional placement at its own ear is excluded.
                    tissue={n:p for n,p in body.items() if n!=f'ear_{side}'}
                    waypoints=[point(0,0,0),point(18,-6,-5)]
                    waypoints += [point(*xyz) for xyz in reversed(path[:-1])] if not lateral else [point(120,0,0)]
                    sweep=contact_route(trees,tissue,seat,waypoints,max(radii),scale)
                    movers[n]={'static':static,'sweep':sweep,'counts':route_score(sweep)}
                result[label]={'hand':{n:{'counts':route_score(r),'trace':r} for n,r in probes.items()},'IEM':movers}
            sides[side]=result
        out[str(size)]=sides
    return out


def look_points(history,scale):
    out={}
    for size in SIZES:
        _,specs=fit.anatomy(scale,size)
        seat=seat_matrix(history,size)
        pivot=seat@base.PIVOT
        mixer=base.CENTER+Vector((0,-536,-465))/scale
        records={}
        for side,s in (('L',-1),('R',1)):
            b=specs['cranium'][1][1]
            eye=seat@(base.CENTER+Vector((s*32,-b+19.4372188105,-15))/scale)
            targets={}
            for mode in ('front','mixer','mixer_down20'):
                rays=[]
                for x,z in itertools.product((-.20,0,.20),(-.12,0,.12)):
                    if mode=='front':
                        target=base.CENTER+Vector((x,-5,z-.15))
                    else:
                        target=mixer+Vector((x,0,z))
                        if mode=='mixer_down20':
                            target=pivot+base.rotate((20,0,0)).transposed()@(target-pivot)
                    rays.append((eye,target))
                targets[mode]=rays
            records[side]=targets
        out[str(size)]=records
    return out


def vision(geo,targets,history,scale):
    trees={n:base.mesh_tree(m) for n,m in geo.items() if not n.startswith('Tail02_')}
    out={}
    for size, sides in targets.items():
        body,specs=fit.anatomy(scale,int(size))
        sight=app.eyesight(geo,trees,scale,specs,seat_matrix(history,int(size)))
        out[size]={}
        for side,modes in sides.items():
            out[size][side]={'existing_eye_targets':sight[side]['eye_targets'],
                             'side_safety':{n:sight[side]['lines'][n] for n in ('left','right')}}
            for mode,rays in modes.items():
                out[size][side][mode]=[{'eye':tuple(e),'target':tuple(t),
                          'hit':base.measure_surface(trees,e,(t-e).normalized(),(t-e).length)} for e,t in rays]
    return out


def eye_boxes(targets,fraction):
    boxes=[]
    for mode in ('front','mixer_down20'):
        for side in ('L','R'):
            pairs=[p for rec in targets.values() for p in rec[side][mode]]
            forward=sum(((t-e).normalized() for e,t in pairs),Vector()).normalized()
            across=forward.cross(Vector((0,0,1))).normalized()
            up=across.cross(forward).normalized()
            axes=(forward,across,up)
            points=[e+(t-e).normalized()*dist for e,t in pairs for dist in (.15,1.85)]
            lo=[min(axis.dot(p) for p in points) for axis in axes]
            hi=[max(axis.dot(p) for p in points) for axis in axes]
            center=sum((a*(l+h)/2 for a,l,h in zip(axes,lo,hi)),Vector())
            sizes=[(h-l)/2+.012 for l,h in zip(lo,hi)]
            boxes.append(planes(center,axes,(sizes[0],sizes[1]*fraction,sizes[2]*fraction)))
    return boxes


def ear_boxes(scale,half_y,half_z):
    axes=[Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))]
    return [planes(Vector((s*1.45,1.01,-.45)),axes,(.70,half_y/scale,half_z/scale)) for s in (-1,1)]


def entry(geo,history,scale):
    # Existing routes replayed with body alone, plus a lower-pitch rearward
    # approach whose lateral component peaks earlier in insertion.
    boxes=fit.assign_bounds(geo)
    out={}
    for size in SIZES:
        person,_=fit.anatomy(scale,size)
        pose=history['sizes'][str(size)]['best']['pose']
        y,z,pitch,yaw=pose
        rows=[]
        for i in range(121):
            t=i/120
            crest=math.sin(math.pi*t)
            pulse=crest*(1.5-t)
            m=app.transform(x=.15*pulse,y=y*t+.77*crest,z=-4.8*(1-t)+z*t,
                            pitch=pitch*t+16*crest,yaw=yaw*t+12*pulse)
            hits=app.contact(geo,boxes,person,m)
            rows.append({'t':t,'body':hits,'head_center':tuple(m@person['cranium'][0])})
        prior={n:[{'t':r['t'],'body':r['body'],'head_center':r['head_center']} for r in rs]
               for n,rs in history['sizes'][str(size)]['paths'].items()}
        out[str(size)]=prior|{'rear_low_pitch':rows}
    return out


def clone(scene,label):
    bpy.context.window.scene=scene
    bpy.ops.scene.new(type='FULL_COPY')
    result=bpy.context.scene
    result.name=label
    result['review']='STEP 2.4. Any cut is non-approved geometry-only analysis.'
    return result


def display_geometry(scene,geo,areas):
    # Came from the rest world-space meshes. Give the clipped patches the
    # source material and preserve every untouched object.
    objects=app.physical_objects(scene)
    for n in areas:
        obj=objects[n]
        inv=obj.matrix_world.inverted()
        mesh=bpy.data.meshes.new('STEP 2.4 diagnostic cut | '+n)
        mesh.from_pydata([inv@Vector(p) for p in geo[n]['v']],[],geo[n]['t'])
        for mat in obj.data.materials:
            mesh.materials.append(mat)
        mesh.update()
        obj.data=mesh
    bpy.context.view_layer.update()
    result=app.prev.step2.mesh_map(objects)
    for n in areas:
        assert max(math.dist(a,b) for a,b in zip(result[n]['v'],geo[n]['v']))<3e-6
        assert result[n]['t']==geo[n]['t']


def main():
    assert Path(bpy.data.filepath).resolve()==SOURCE.resolve()
    source_sha=base.sha(SOURCE)
    previous=json.loads((STEP22/'comparison.json').read_text())
    scale=previous['scale']
    current=bpy.data.scenes[app.CURRENT]
    ref=bpy.data.scenes[app.STEP22]
    original=app.meshes(current)
    protected=app.meshes(ref)
    fixed=clone(ref,FIXED)
    assert app.meshes(fixed)==protected
    targets=look_points(previous,scale)
    data={'scale':scale,'source_sha':source_sha,'fixed_ears':ears(protected,previous,scale),
          'fixed_vision':vision(protected,targets,previous,scale),'entry_without_IEM':entry(protected,previous,scale),
          'ear_trials':{},'sight_trials':{}}
    ear_parts=(base.DOME,'LeftWedgeArmor','RightWedgeArmor')
    for hy,hz in ((16,21),(24,30),(32,38)):
        g,areas=cut_set(protected,ear_boxes(scale,hy,hz),ear_parts)
        tests=ears(g,previous,scale,True)
        label=f'{hy*2}x{hz*2}'
        data['ear_trials'][label]={'removed_BU2':areas,'tests':tests}
        print('Ear trial',label,areas,flush=True)
    # The smallest tested window with a complete sampled 560 mm side route.
    ear_scene=clone(fixed,PORT)
    g,areas=cut_set(protected,ear_boxes(scale,32,38),ear_parts)
    bpy.context.window.scene=ear_scene
    display_geometry(ear_scene,g,areas)
    eye_parts=(base.DOME,'MouthMesh02','CentralArmor','LeftWedgeArmor','RightWedgeArmor','MouthFrame02')
    for factor in (.45,.70,1.0):
        g,areas=cut_set(protected,eye_boxes(targets,factor),eye_parts)
        data['sight_trials'][str(factor)]={'removed_BU2':areas,'tests':vision(g,targets,previous,scale)}
        print('Sight trial',factor,areas,flush=True)
    sight_scene=clone(fixed,SIGHT)
    g,areas=cut_set(protected,eye_boxes(targets,1.0),eye_parts)
    bpy.context.window.scene=sight_scene
    display_geometry(sight_scene,g,areas)
    bpy.context.window.scene=current
    target=OUT/'zard-head-step2-4-access-view-comparison.blend'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False)
    assert app.meshes(bpy.data.scenes[app.CURRENT])==original
    assert app.meshes(bpy.data.scenes[FIXED])==protected
    untouched={n for n in protected if n.startswith('Tail02_') or n.startswith('Panel')}
    for frame in range(1,110):
        states=[]
        for name in (app.STEP22,FIXED,PORT,SIGHT):
            scene=bpy.data.scenes[name]
            bpy.context.window.scene=scene
            scene.frame_set(frame)
            objects=app.physical_objects(scene)
            states.append(app.prev.step2.mesh_map({n:objects[n] for n in sorted(untouched)}))
        assert states.count(states[0])==4
    assert base.sha(SOURCE)==source_sha and base.sha(base.BASE)==base.BASE_SHA
    (OUT/'comparison.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
    print('PASS: protected geometry, source SHA-256, spikes and tail at all 109 frames')


if __name__=='__main__':
    main()

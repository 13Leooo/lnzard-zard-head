"""Run from repository root with Blender 4.3.2 and the STEP 2.1 review blend."""
from collections import Counter
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

OUT=Path(__file__).resolve().parent
PREV=OUT.parent/'zard-head-phase2-step2-1-structure'
SOURCE=PREV/'zard-head-step2-1-structure-comparison.blend'
spec=importlib.util.spec_from_file_location('step21',PREV/'compare.py')
prev=importlib.util.module_from_spec(spec)
spec.loader.exec_module(prev)
fit,base=prev.step15,prev.step1
SIZES=(560,580,590,600)
CURRENT='01 Current approved exterior'
STEP21='03 STEP 2.1 structure candidate'
STEP22='04 STEP 2.2 seated and compound path study'
ROUTES=('vertical','rearward_pitch','forward_bias','compound_left','compound_right')
IDENTITY=Matrix.Identity(3)


def physical_objects(scene):
    return {n:o for n,o in prev.names(scene).items()
            if n not in base.GUIDES and not n.startswith('STEP2 | ')}


def meshes(scene):
    bpy.context.window.scene=scene
    scene.frame_set(1)
    result=prev.step2.mesh_map(physical_objects(scene))
    assert len(result)==33
    return result


def transform(x=0,y=0,z=0,pitch=0,roll=0,yaw=0):
    return Matrix.Translation(base.PIVOT+Vector((x,y,z))) @ base.rotate(
        (pitch,roll,yaw)).to_4x4() @ Matrix.Translation(-base.PIVOT)


def contact(geo,boxes,parts,matrix):
    rot=matrix.to_3x3()
    return {name:r for name,(c,radii) in parts.items()
            if (r:=fit.collisions(geo,boxes,matrix@c,radii,rot))}


def contact_count(body, buds):
    return (sum(map(len,body.values()))+sum(map(len,buds.values())),
            sum(1-v['rho'] for group in (body,buds) for parts in group.values() for v in parts.values()))


def seat_search(geo,boxes,person,buds):
    rows=[]
    for y,z,pitch,yaw in itertools.product((-.16,0,.16),(-.12,0,.12),(-8,0,8),(-8,0,8)):
        matrix=transform(y=y,z=z,pitch=pitch,yaw=yaw)
        body=contact(geo,boxes,person,matrix)
        iem=contact(geo,boxes,buds,matrix)
        count,depth=contact_count(body,iem)
        rows.append({'pose':(y,z,pitch,yaw),'body':body,'IEM':iem,'count':count,'normalized_overlap':depth})
    best=min(rows,key=lambda r:(r['count'],r['normalized_overlap'],sum(abs(x) for x in r['pose'])))
    return rows,best


def path_pose(t,route,seat):
    # All routes start below the assembly and interpolate to their seated datum.
    wave=math.sin(math.pi*t)
    y,z,pitch,yaw=seat
    dy=t*y
    dz=-4.8*(1-t)+t*z
    if route=='vertical':
        return transform(y=dy,z=dz,pitch=t*pitch,yaw=t*yaw)
    if route=='rearward_pitch':
        return transform(y=dy+.6*wave,z=dz,pitch=t*pitch+22*wave,yaw=t*yaw)
    if route=='forward_bias':
        return transform(y=dy-.6*wave,z=dz,pitch=t*pitch-22*wave,yaw=t*yaw)
    sign=1 if route=='compound_left' else -1
    return transform(x=sign*.22*wave,y=dy+.62*wave,z=dz,pitch=t*pitch+24*wave,
                     roll=sign*12*wave,yaw=t*yaw+sign*28*wave)


def trace_path(geo,boxes,person,buds,route,seat):
    results=[]
    for i in range(121):
        t=i/120
        matrix=path_pose(t,route,seat)
        body=contact(geo,boxes,person,matrix)
        iem=contact(geo,boxes,buds,matrix)
        results.append({'t':t,'head_center':tuple(matrix@person['cranium'][0]),'body':body,'IEM':iem})
    return results


def hand_routes(trees,person,buds,seat,scale):
    routes={
        'lower straight':((13,0,-170),(13,0,-90),(13,0,-32),(13,0,0)),
        'lower front':((18,-63,-170),(18,-52,-95),(20,-31,-48),(13,0,0)),
        'lower rear':((18,63,-170),(18,52,-95),(20,31,-48),(13,0,0)),
        'lateral hook':((52,42,-165),(48,35,-96),(32,31,-45),(21,17,-18),(13,0,0)),
    }
    inverse=seat.inverted()
    out={}
    for side,(center,radii) in buds.items():
        sign=1 if side=='R' else -1
        def point(x,y,z):
            return seat@(center+Vector((sign*x,y,z))/scale)
        out[side]={'paths':{},'withdrawal':[]}
        for label,template in routes.items():
            probes={
                'finger anterior':([point(x,y-9,z) for x,y,z in template],8),
                'finger posterior':([point(x,y+9,z) for x,y,z in template],8),
                'palm':([point(x+10,y,z-43) for x,y,z in template],23),
            }
            for probe,(waypoints,radius) in probes.items():
                route=fit.ball_route(waypoints,radius,scale,trees)
                for item in route['samples']:
                    item['anatomy']=fit.person_ball(person,inverse@Vector(item['point_BU']),radius/scale)
                out[side]['paths'].setdefault(label,{})[probe]=route
        for mode in ('outward','forward_twist'):
            track=[]
            for mm in range(0,19,2):
                k=mm/18
                loc=point(mm,-8*k if mode=='forward_twist' else 0,-6*k if mode=='forward_twist' else 0)
                rot=seat.to_3x3()@base.rotate((0,sign*25*k if mode=='forward_twist' else 0,0))
                rows=fit.solid_readings(trees.meshes,loc,radii,rot)
                track.append({'stroke_mm':mm,'center':tuple(loc),'shell':fit.closest(rows)})
            out[side]['withdrawal'].append({'mode':mode,'samples':track})
    return out


class MeshTrees(dict):
    def __init__(self,geo):
        super().__init__((n,base.mesh_tree(m)) for n,m in geo.items())
        self.meshes=geo


def eyesight(geo,trees,scale,specs,seat):
    out={}
    pivot=seat@base.PIVOT
    target=base.CENTER+Vector((0,-536,-465))/scale
    for side,sign in (('L',-1),('R',1)):
        b=specs['cranium'][1][1]
        eye=seat@(base.CENTER+Vector((sign*32,-b+19.4372188105,-15))/scale)
        lines={}
        for label,world in (('front',(0,-1,0)),('left',(-1,0,0)),('right',(1,0,0))):
            direction=seat.to_3x3()@Vector(world)
            lines[label]={'direction':tuple(direction),'hit':base.measure_surface(trees,eye,direction,5)}
        for label,angle in (('mixer',0),('mixer_down20',20)):
            p=pivot+base.rotate((angle,0,0)).transposed()@(target-pivot)
            direction=p-eye
            lines[label]={'target':tuple(p),'hit':base.measure_surface(trees,eye,direction.normalized(),direction.length)}
        ring=geo[f'Eye{side}_OuterRing']['v']
        center=Vector(tuple(sum(p[i] for p in ring)/len(ring) for i in range(3)))
        aimed=[]
        for x,z in itertools.product((-.07,0,.07),repeat=2):
            aim=center+Vector((x,0,z))
            q=aim-eye
            aimed.append({'target':tuple(aim),'hit':base.measure_surface(trees,eye,q.normalized(),q.length)})
        rays=[]
        for yaw in range(-90,91,5):
            for elev in range(-60,31,5):
                y,e=map(math.radians,(yaw,elev))
                normal=Vector((math.sin(y)*math.cos(e),-math.cos(y)*math.cos(e),math.sin(e)))
                direction=seat.to_3x3()@normal
                h=base.measure_surface(trees,eye,direction,5)
                rays.append((yaw,elev,h['part'] if h else None))
        out[side]={'eye':tuple(eye),'ring_target':tuple(center),'eye_targets':aimed,'lines':lines,'rays':rays}
    return out


def tail_dj(geo,person,seat):
    # At frame 1, rotate the helmet about the seated neck datum while
    # shoulders and back remain fixed in their seated position.
    tail={n:m for n,m in geo.items() if n.startswith('Tail02_')}
    pivot=seat@base.PIVOT
    out={}
    for label,a in base.ANGLES.items():
        undo=base.rotate(a).transposed()
        rows={}
        for n in ('neck','shoulders','upper_back'):
            c,r=person[n]
            rows[n]=fit.closest(fit.solid_readings(tail,pivot+undo@(seat@c-pivot),r,undo@seat.to_3x3()))
        out[label]=rows
    return out


def animated_check(reference,candidate):
    digests={}
    for scene in (reference,candidate):
        bpy.context.window.scene=scene
        objs=physical_objects(scene)
        accepted={}
        self_material={}
        for frame in range(1,110):
            scene.frame_set(frame)
            dg=bpy.context.evaluated_depsgraph_get()
            data={n:base.mesh_data(o,dg) for n,o in objs.items()}
            if scene==candidate:
                overlap=prev.tail_assembly(data)
                accepted[str(frame)]={n:v for n,v in overlap.items()}
            if frame==1:
                self_material={n:[s.material.name.split('.')[0] if s.material else None for s in o.material_slots]
                               for n,o in objs.items()}
            digests.setdefault(scene.name,[]).append(hashlib.sha256(repr(data).encode()).hexdigest())
        scene.frame_set(1)
        if scene==reference:
            reference_material=self_material
        else:
            assert reference_material==self_material
    assert digests[reference.name]==digests[candidate.name]
    return accepted


def add_guides(scene, size, person, buds, seat):
    bpy.context.window.scene=scene
    collection=bpy.data.collections.new(f'STEP 2.2 | {size} mm candidate pose')
    scene.collection.children.link(collection)
    for name,(c,r) in (person|{f'IEM {s}':p for s,p in buds.items()}).items():
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=24)
        obj=bpy.context.object
        obj.name=f'STEP 2.2 | {size} | {name}'
        obj.matrix_world=seat @ Matrix.Translation(c) @ Matrix.Diagonal((*r,1))
        obj.hide_render=True
        obj.display_type='WIRE'
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        collection.objects.link(obj)
    collection.hide_viewport=size!=590


def main():
    assert Path(bpy.data.filepath).resolve()==SOURCE.resolve()
    original_hash=base.sha(SOURCE)
    assert base.sha(base.BASE)==base.BASE_SHA
    current=bpy.data.scenes[CURRENT]
    reference=bpy.data.scenes[STEP21]
    original=meshes(current)
    geometry=meshes(reference)
    bpy.ops.scene.new(type='FULL_COPY')
    candidate=bpy.context.scene
    candidate.name=STEP22
    assert meshes(candidate)==geometry
    for scene in list(bpy.data.scenes):
        if scene not in (current,reference,candidate):
            bpy.data.scenes.remove(scene)
    for c in candidate.collection.children:
        if 'fit guides' in c.name or 'fit evidence' in c.name:
            c.hide_viewport=True
    scale=json.loads((PREV/'comparison.json').read_text())['scale_mm_per_BU']
    boxes=fit.assign_bounds(geometry)
    trees=MeshTrees(geometry)
    visible={n:t for n,t in trees.items() if not n.startswith('Tail02_')}
    current_trees={n:base.mesh_tree(m) for n,m in original.items() if not n.startswith('Tail02_')}
    data={'source_sha256':original_hash,'scale':scale,'sizes':{},
          'tail_assembly_109_frames':animated_check(reference,candidate)}
    for size in SIZES:
        person,specs=fit.anatomy(scale,size)
        buds=prev.headset(person,scale)
        seats,best=seat_search(geometry,boxes,person,buds)
        y,z,pitch,yaw=best['pose']
        seat=transform(y=y,z=z,pitch=pitch,yaw=yaw)
        dat={'search':seats,'best':best,'anatomy':{n:base.vector_list(p) for n,p in person.items()},
             'eyes_current':eyesight(original,current_trees,scale,specs,Matrix.Identity(4)),
             'eyes_step21':eyesight(geometry,visible,scale,specs,Matrix.Identity(4)),
             'eyes_step22':eyesight(geometry,visible,scale,specs,seat),
             'tail_DJ':tail_dj(geometry,person,seat),
             'paths':{r:trace_path(geometry,boxes,person,buds,r,best['pose']) for r in ROUTES}}
        if size in (590,600):
            dat['hands_current']=hand_routes(MeshTrees(original),person,buds,Matrix.Identity(4),scale)
            dat['hands_step21']=hand_routes(trees,person,buds,Matrix.Identity(4),scale)
            dat['hands_step22']=hand_routes(trees,person,buds,seat,scale)
            add_guides(candidate,size,person,buds,seat)
        data['sizes'][str(size)]=dat
        print(size,best['pose'],best['count'],flush=True)
    data['sections']={n:base.section_segments(m,0,.001) for n,m in geometry.items()}
    candidate['study']='STEP 2.2 wearer placement only / uncalibrated / no adoption'
    bpy.context.window.scene=current
    target=OUT/'zard-head-step2-2-fit-comparison.blend'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False)
    assert set(bpy.data.scenes.keys())=={CURRENT,STEP21,STEP22}
    assert meshes(bpy.data.scenes[CURRENT])==original
    assert all(meshes(bpy.data.scenes[name])==geometry for name in (STEP21,STEP22))
    assert base.sha(SOURCE)==original_hash and base.sha(base.BASE)==base.BASE_SHA
    (OUT/'comparison.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
    print('PASS: three scenes reloaded, baseline hashes and 109 frames verified')


if __name__=='__main__':
    main()

"""Read-only source comparison and STEP 2.1 study, run from the repo root."""
from collections import Counter
import importlib.util
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

OUT = Path(__file__).resolve().parent
PREVIOUS = OUT.parent/'zard-head-phase2-step2-interior'
SOURCE = PREVIOUS/'zard-head-step2-interior-comparison.blend'
spec = importlib.util.spec_from_file_location('step2', PREVIOUS/'compare.py')
step2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step2)
step15, step1 = step2.step15, step2.step1
CHIN, DOME = step2.CHIN, step2.DOME
ROOT = Vector((0,1.7954241037368774,.6399999856948853))
ANGLES = (0, 10, 20, 30)
SIZES = step15.SIZES


def names(scene):
    reference = bpy.data.scenes['01 Current approved exterior']
    return step2.active_objects(scene,step2.active_objects(reference))


def snapshot(scene):
    bpy.context.window.scene=scene
    scene.frame_set(1)
    return step2.mesh_map(names(scene))


def physical(meshes):
    physical_meshes = {n:m for n,m in meshes.items()
                       if n not in step1.GUIDES and not n.startswith('STEP2 | ')}
    assert len(physical_meshes)==33, sorted(physical_meshes)
    return physical_meshes


def moved_tail(meshes, matrix):
    return {n:({'v':[tuple(matrix@Vector(v)) for v in m['v']],'t':m['t']}
               if n.startswith('Tail02_') else m) for n,m in meshes.items()}


def tail_transform(degrees):
    return Matrix.Translation(ROOT) @ Matrix.Rotation(math.radians(degrees),4,'X') @ Matrix.Translation(-ROOT)


def fit_path(meshes, boxes, parts, buds, style):
    steps=[]
    chin=step1.mesh_tree(meshes[CHIN])
    for i in range(121):
        t=i/120
        if style=='forward_bias':
            dy,dz,pitch=step1.path_pose(t,'rearward_pitch')
            pose=(-dy,dz,-pitch)
        else:
            pose=step1.path_pose(t,style)
        hits={n:r for n,p in parts.items() if (r:=step15.collisions(meshes,boxes,*step1.positioned(p,*pose)))}
        iem={n:r for n,p in buds.items() if (r:=step15.collisions(meshes,boxes,*step1.positioned(p,*pose)))}
        chin_points={}
        for n,r in hits.items():
            if CHIN in r:
                v=r[CHIN]
                closest=chin.find_nearest(Vector(v['helmet_point']))
                chin_points[n]={'triangle':closest[2], 'point':v['helmet_point'],'rho':v['rho']}
        steps.append({'t':t,'pose':pose,'body':sorted({p for r in hits.values() for p in r}),
                      'IEM':sorted({p for r in iem.values() for p in r}),'chin_witnesses':chin_points})
    return steps


def headset(parts, scale):
    buds={}
    for side,sgn in (('R',1),('L',-1)):
        c,r=parts[f'ear_{side}']
        c=c+Vector((sgn*(r.x-4/scale),-5/scale,-3/scale))
        buds[side]=(c,Vector(step15.IEM_RADII_MM)/scale)
    return buds


def tail_assembly(meshes):
    tails={n:m for n,m in meshes.items() if n.startswith('Tail02_')}
    shell={n:step1.mesh_tree(m) for n,m in meshes.items() if n not in tails}
    overlaps={}
    for n,m in tails.items():
        tree=step1.mesh_tree(m)
        for other,s in shell.items():
            n_hits=len(tree.overlap(s))
            if n_hits:
                overlaps[f'{n}/{other}']=n_hits
    return overlaps


def pick_tail(meshes, scale):
    report={}
    for angle in ANGLES:
        candidate=moved_tail(meshes,tail_transform(angle))
        tail_meshes={n:m for n,m in candidate.items() if n.startswith('Tail02_')}
        boxes=step15.assign_bounds(tail_meshes)
        contact=tail_assembly(candidate)
        record={'assembly_intersections':contact,'sizes':{}}
        for size in SIZES:
            person,_=step15.anatomy(scale,size)
            relevant={n:p for n,p in person.items()}
            buds=headset(person,scale)
            poses={s:fit_tail_path(tail_meshes,boxes,relevant,buds,s) for s in (*step15.PATH_STYLES,'forward_bias')}
            dj=step15.dj_pose(person,candidate)
            count=sum('hits' in results[f'tail/{part}'] for results in dj.values()
                      for part in ('neck','shoulders','upper_back'))
            record['sizes'][str(size)]={'entry_tail':poses,'DJ':dj,'DJ_tail_body_pairs':count}
        report[str(angle)]=record
    valid=[a for a in ANGLES if report[str(a)]['assembly_intersections']
           and set(report[str(a)]['assembly_intersections'])=={'Tail02_Segment01/FittedDome02'}]
    assert 0 in valid
    def score(angle):
        sizes=report[str(angle)]['sizes'].values()
        return (sum(x['DJ_tail_body_pairs'] for x in sizes),
                sum(sum(x['entry_tail'].values()) for x in sizes),angle)
    return report,min(valid,key=score)


def fit_tail_path(meshes, boxes, parts, buds, style):
    count=0
    for i in range(121):
        t=i/120
        if style=='forward_bias':
            dy,dz,pitch=step1.path_pose(t,'rearward_pitch')
            pose=(-dy,dz,-pitch)
        else:
            pose=step1.path_pose(t,style)
        if any(step15.collisions(meshes,boxes,*step1.positioned(p,*pose)) for p in (*parts.values(),*buds.values())):
            count+=1
    return count


def install_tail(scene, angle):
    bpy.context.window.scene=scene
    objects=names(scene)
    tails=[o for n,o in objects.items() if n.startswith('Tail02_')]
    rig=tails[0].parent
    assert len(tails)==15 and all(o.parent==rig for o in tails)
    pivot=bpy.data.objects.new('STEP 2.1 | Tail mounting pose only',None)
    scene.collection.objects.link(pivot)
    pivot.parent=rig
    pivot.matrix_basis=rig.matrix_world.inverted() @ tail_transform(angle) @ rig.matrix_world
    for obj in tails:
        obj.parent=pivot
    bpy.context.view_layer.update()


def outer_dome(meshes):
    mesh=meshes[DOME]
    layer=step1.RINGS*step1.SIDES+1
    return {'v':mesh['v'][:layer], 't':[t for t in mesh['t'] if max(t)<layer]}


def shell_spacing(meshes):
    dome=meshes[DOME]
    outer=step1.mesh_tree(outer_dome(meshes))
    layer=step1.RINGS*step1.SIDES+1
    span=[outer.find_nearest(Vector(p))[3] for p in dome['v'][layer:]]
    return min(span), sum(d<.01 for d in span)


def vision_with_external_limits(meshes, limit_meshes, scale, specs):
    results={}
    for label,group in (('full',meshes),('outer_only_dome',limit_meshes)):
        trees={n:step1.mesh_tree(m) for n,m in group.items() if not n.startswith('Tail02_')}
        record=step15.visibility(trees,scale,specs)
        results[label]={side:{'eye_BU':data['eye_BU'],'mixer':data['mixer'],
            'horizontal':[v for v in data['rays'] if v['pitch']==0],
            'rays':data['rays'],'samples_clear':sum(not v['hit'] for v in data['rays'])} for side,data in record.items()}
    return results


def evaluate(meshes, scale):
    out={}
    trees={n:step1.mesh_tree(m) for n,m in meshes.items()}
    boxes=step15.assign_bounds(meshes)
    limit=meshes|{DOME:outer_dome(meshes)}
    limit_trees=trees|{DOME:step1.mesh_tree(limit[DOME])}
    identity=step1.rotate((0,0,0))
    for size in SIZES:
        person,specs=step15.anatomy(scale,size)
        buds=headset(person,scale)
        ear={}
        for label,group,gt in (('full',meshes,trees),('outer_only_dome',limit,limit_trees)):
            ears,_,_=step15.ears(group,gt,person,scale,identity)
            ear[label]={side:{'static_IEM':v['IEM_fit'],'ear':v['ear_fit'],
                             'finger_paths':{route:{digit:sum(s['shell_margin_BU']<0 for s in d['samples'])
                                             for digit,d in digits.items()} for route,digits in v['finger_paths'].items()},
                             'extraction':v['IEM_extraction'],
                             'finger_trace':v['finger_paths'] if size in (590,600) and side=='R' and label=='full' else {}} for side,v in ears.items()}
        out[str(size)]={'paths':{s:fit_path(meshes,boxes,person,buds,s)
                        for s in (*step15.PATH_STYLES,'forward_bias')},
                        'ear':ear,'sight':vision_with_external_limits(meshes,limit,scale,specs),
                        'DJ':step15.dj_pose(person,meshes)}
    return out


def extra_guides(scene, records, scale):
    bpy.context.window.scene=scene
    collection=bpy.data.collections.new('STEP 2.1 | 590 mm fit evidence (toggle viewport)')
    scene.collection.children.link(collection)
    person,_=step15.anatomy(scale,590)
    for side,(loc,radii) in headset(person,scale).items():
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=24,location=loc)
        o=bpy.context.object
        o.name=f'STEP 2.1 | IEM {side}'
        o.scale=radii
        for c in list(o.users_collection):
            c.objects.unlink(o)
        collection.objects.link(o)
        o.display_type='WIRE'
        o.hide_render=True
    for label,trace in records['590']['paths'].items():
        first={}
        for row in trace:
            for part,record in row['chin_witnesses'].items():
                first.setdefault(part,record)
        for part,record in first.items():
            marker=bpy.data.objects.new(f'{label} | first chin contact | {part}',None)
            marker.location=record['point']
            marker.empty_display_size=.075
            collection.objects.link(marker)
    collection.hide_viewport=True


def main():
    assert Path(bpy.data.filepath).resolve()==SOURCE.resolve()
    initial_sha=step1.sha(SOURCE)
    assert step1.sha(step1.BASE)==step1.BASE_SHA
    current=bpy.data.scenes['01 Current approved exterior']
    previous=bpy.data.scenes['02 Interior candidate - review only']
    current_data=snapshot(current)
    previous_data=snapshot(previous)
    scale=json.loads((PREVIOUS/'comparison.json').read_text())['hypothesis_mm_per_BU']
    variants,angle=pick_tail(physical(previous_data),scale)
    print(f'Selected tail trial {angle} degrees',flush=True)
    bpy.ops.scene.new(type='FULL_COPY')
    proposed=bpy.context.scene
    proposed.name='03 STEP 2.1 structure candidate'
    assert snapshot(proposed)==previous_data
    install_tail(proposed,angle)
    proposed_data=snapshot(proposed)
    expected=moved_tail(previous_data,tail_transform(angle))
    for name,mesh in proposed_data.items():
        assert mesh['t']==expected[name]['t']
        assert len(mesh['v'])==len(expected[name]['v'])
        if name.startswith('Tail02_'):
            assert max(math.dist(a,b) for a,b in zip(mesh['v'],expected[name]['v']))<3e-6
            assert [tuple(v.co) for v in names(proposed)[name].data.vertices]==[tuple(v.co) for v in names(current)[name].data.vertices]
        else:
            assert mesh==previous_data[name]
    records={}
    sections={}
    for label,data in (('current',current_data),('step2',previous_data),('step21',proposed_data)):
        records[label]=evaluate(physical(data),scale)
        sections[label]={n:{'median':step1.section_segments(m,0,.001),
                            'ear':step1.section_segments(m,2,step15.anatomy(scale,590)[0]['ear_R'][0].z-3/scale)}
                          for n,m in data.items() if n in (CHIN,DOME,step1.RING,'CentralArmor','MouthMesh02') or n.startswith('Tail02_')}
        print(f'Checked {label}',flush=True)
    extra_guides(proposed,records['step21'],scale)
    bpy.context.window.scene=current
    target=OUT/'zard-head-step2-1-structure-comparison.blend'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False)
    assert snapshot(bpy.data.scenes['01 Current approved exterior'])==current_data
    assert snapshot(bpy.data.scenes['02 Interior candidate - review only'])==previous_data
    assert snapshot(bpy.data.scenes['03 STEP 2.1 structure candidate'])==proposed_data
    assert step1.sha(SOURCE)==initial_sha and step1.sha(step1.BASE)==step1.BASE_SHA
    data={'scale_mm_per_BU':scale,'tail_selected_degrees':angle,'tail_trials':variants,'variants':records,
          'sections':sections,'dome_inner_vertex_spacing':{'current':shell_spacing(current_data),'candidate':shell_spacing(proposed_data)},
          'guide_590_BU':{n:step1.vector_list(p) for n,p in step15.anatomy(scale,590)[0].items()}}
    (OUT/'comparison.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
    print('PASS: reloaded all three scenes, verified original SHA-256 and fixed meshes')


if __name__=='__main__':
    main()

"""Run with Blender on the STEP 2.2 comparison file from the repository root."""
import importlib.util
import json
from pathlib import Path

import bpy
from mathutils import Vector

OUT = Path(__file__).resolve().parent
PREV = OUT.parent/'zard-head-phase2-step2-2-fit'
SOURCE = PREV/'zard-head-step2-2-fit-comparison.blend'
spec = importlib.util.spec_from_file_location('step22', PREV/'compare.py')
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)
base, fit = app.base, app.fit
RING, DOME, CHIN = base.RING, base.DOME, 'ChinArmor04'
PAD_RADIUS = .045
HEIGHTS = (-1.8,-1.6,-1.3,-.9,-.55,-.5,.18,.27,.36)
FIXED = '05 STEP 2.3 fixed support envelopes'
PARKED = '06 STEP 2.3 parked support reference'


def section_opening(trees, z):
    center=Vector((0,.96,z))
    result={}
    for axis, label in ((0,'width'),(1,'depth')):
        hits=[base.measure_surface(trees,center,Vector(tuple(s*(j==axis) for j in range(3)))) for s in (-1,1)]
        result[label]={'hits':hits,'span':sum(h['distance_BU'] for h in hits) if all(hits) else None}
    return result


def support_targets(trees):
    # The spherical proxies are centered 0.055 BU inward of the first dome
    # surface along each datum ray. They are space markers, without structure.
    rows={}
    for label,z,d in (('crown',-.18,(0,0,1)),('left temple',.51,(-1,0,0)),('right temple',.51,(1,0,0))):
        origin=Vector((0,.96,z))
        direction=Vector(d)
        surface=base.measure_surface({DOME:trees[DOME]},origin,direction)
        center=Vector(surface['point'])-.055*direction
        clearance,name,point=fit.ball_helmet(trees,center,PAD_RADIUS)
        rows[label]={'center':tuple(center),'radius_BU':PAD_RADIUS,'shell_margin_BU':clearance,
                     'nearest_shell':name,'witness':point}
    return rows


def probe_pads(parts,matrix,pads):
    inv=matrix.inverted()
    return {n:fit.person_ball(parts, inv@Vector(p['center']),p['radius_BU']) for n,p in pads.items()}


def support_paths(previous,geo,trees,pads,scale):
    output={}
    for size in (590,600):
        record=previous['sizes'][str(size)]
        person,_=fit.anatomy(scale,size)
        buds=app.prev.headset(person,scale)
        seat=record['best']['pose']
        paths={}
        for name,samples in record['paths'].items():
            rows=[]
            for r in samples:
                contacts={n:set(v) for n,v in r['body'].items()}
                all_parts=set().union(*contacts.values()) if contacts else set()
                matrix=app.path_pose(r['t'],name,seat)
                pad=probe_pads(person|buds,matrix,pads)
                rows.append({'t':r['t'],'assembly':bool(all_parts),'chin':CHIN in all_parts,
                             'ring':RING in all_parts,'dome':DOME in all_parts,
                             'ignore_chin':bool(all_parts-{CHIN}),'ignore_ring':bool(all_parts-{RING}),
                             'ignore_chin_ring':bool(all_parts-{CHIN,RING}),
                             'IEM_moving':bool(r['IEM']),'pad':pad})
            paths[name]=rows
        output[str(size)]={'paths':paths,'seated_support_probe':seated_gap(person,seat,pads),
                           'minimum_IEM_packaging':ear_details(record,geo,trees,scale)}
    return output


def seated_gap(person,pose,pads):
    y,z,pitch,yaw=pose
    test=probe_pads(person,app.transform(y=y,z=z,pitch=pitch,yaw=yaw),pads)
    return test


def ear_details(record,geo,trees,scale):
    output={}
    y,z,pitch,yaw=record['best']['pose']
    mat=app.transform(y=y,z=z,pitch=pitch,yaw=yaw)
    for side,s in (('L',-1),('R',1)):
        c,r=map(Vector,record['anatomy']['ear_'+side])
        start=mat@(c+Vector((s*r.x,0,0)))
        direction=mat.to_3x3()@Vector((s,0,0))
        ray=base.measure_surface({DOME:trees[DOME]},start,direction)
        hand=record['hands_step22'][side]
        output[side]={
            'ear_outer_ray':ray,
            'ear_center_ray_hits':[
                {'offset_BU':dx,'hit':base.measure_surface({DOME:trees[DOME]},mat@(c+Vector((s*dx,0,0))),direction)}
                for dx in (0,r.x)],
            'hand':{name:{probe:{'min_signed_margin_BU':min(x['shell_margin_BU'] for x in seq['samples']),
                    'max_signed_margin_BU':max(x['shell_margin_BU'] for x in seq['samples']),
                    'shell_conflicts':sum(x['shell_margin_BU']<0 for x in seq['samples'])}
                          for probe,seq in route.items()} for name,route in hand['paths'].items()},
            'withdrawal':[{ 'mode':r['mode'],'obstructed':sum('hits' in x['shell'] for x in r['samples'])}
                           for r in hand['withdrawal']]}
    return output


def add_markers(scene,pads,entrance,hidden_pads):
    bpy.context.window.scene=scene
    support=bpy.data.collections.new('STEP 2.3 | support space markers')
    section=bpy.data.collections.new('STEP 2.3 | sampled opening chords')
    scene.collection.children.link(support)
    scene.collection.children.link(section)
    for name,row in pads.items():
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=12,radius=row['radius_BU'],location=row['center'])
        obj=bpy.context.object
        obj.name='Envelope | '+name
        obj.display_type='WIRE'
        obj.hide_render=True
        for c in list(obj.users_collection):
            c.objects.unlink(obj)
        support.objects.link(obj)
    support.hide_viewport=hidden_pads
    for z,axes in entrance.items():
        for key,row in axes.items():
            if row['span'] is None:
                continue
            mesh=bpy.data.meshes.new('Sampled chord')
            mesh.from_pydata([x['point'] for x in row['hits']],[(0,1)],[])
            m=bpy.data.objects.new(f'Chord | {key} Z={z}',mesh)
            m.hide_render=True
            section.objects.link(m)
    section.hide_viewport=True
    scene['STEP 2.3']='Envelope comparison only. Parked means markers inactive; ring and all actual meshes remain fixed.'


def all_frames(target):
    bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False)
    summary={}
    names=(app.CURRENT,app.STEP22,FIXED,PARKED)
    for name in names:
        scene=bpy.data.scenes[name]
        bpy.context.window.scene=scene
        meshes=app.physical_objects(scene)
        from hashlib import sha256
        digest=sha256()
        for f in range(1,110):
            scene.frame_set(f)
            digest.update(repr(app.prev.step2.mesh_map(meshes)).encode())
        summary[name]=digest.hexdigest()
        scene.frame_set(1)
    assert len(set(summary[n] for n in names[1:]))==1
    return summary


def main():
    assert Path(bpy.data.filepath).resolve()==SOURCE.resolve()
    sha=base.sha(SOURCE)
    previous=json.loads((PREV/'comparison.json').read_text())
    curr=bpy.data.scenes[app.CURRENT]
    reference=bpy.data.scenes[app.STEP22]
    original=app.meshes(curr)
    geo=app.meshes(reference)
    trees={n:base.mesh_tree(m) for n,m in geo.items() if not n.startswith('Tail02_')}
    pads=support_targets(trees)
    entry={str(z):section_opening(trees,z) for z in HEIGHTS}
    supports=support_paths(previous,geo,trees,pads,previous['scale'])
    for label,hidden in ((FIXED,False),(PARKED,True)):
        bpy.context.window.scene=reference
        bpy.ops.scene.new(type='FULL_COPY')
        scene=bpy.context.scene
        scene.name=label
        add_markers(scene,pads,entry,hidden)
        assert app.meshes(scene)==geo
    bpy.context.window.scene=curr
    assert app.meshes(curr)==original
    out=OUT/'zard-head-step2-3-structure-comparison.blend'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
    units={k:getattr(curr.unit_settings,k) for k in ('system','scale_length','length_unit')}
    summary=all_frames(out)
    assert base.sha(SOURCE)==sha and base.sha(base.BASE)==base.BASE_SHA
    data={'source_sha256':sha,'units':units,
          'previous_reference_mm_per_BU':previous['scale'],'opening':entry,'pads':pads,'support':supports,
          'frames_sha256':summary}
    (OUT/'measurements.json').write_text(json.dumps(data,indent=2)+'\n')
    print('PASS: STEP 2.2 and both support scenes match on 109 frames; original hashes match')


if __name__=='__main__':
    main()

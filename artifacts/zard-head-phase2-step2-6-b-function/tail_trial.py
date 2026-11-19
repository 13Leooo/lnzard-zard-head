"""Add a B +20 degree trial to the STEP 2.6 review file."""
import importlib.util
import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

P=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('b',P/'compare.py')
b=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
TARGET=P/'zard-head-step2-6-b-function-comparison.blend'
LABEL='STEP 2.6 | B chin closure removed + tail 20 trial'


def support_route_counts(data):
    """Check fixed hypothetical supports against staged body; parked omits them."""
    out={}
    for size in b.SIZES:
        body,_=b.fit.anatomy(data['scale'],size)
        paths={}
        for mode in ('rear_pitch','mild_neutral','mild_seated'):
            pose=data['seat_search']['sizes'][str(size)]['best']['pose'] if mode=='mild_seated' else (0,0,0,0)
            y,z,p,w=pose
            counts={n:{'overlap':0,'uncertain_only':0} for n in data['supports']}
            for i in range(121):
                t=i/120
                a=math.sin(math.pi*t)
                inv=(b.app.transform(y=.60*a,z=-5.45*(1-t),pitch=22*a) if mode=='rear_pitch'
                     else b.app.transform(x=.10*a,y=y*t+.82*a,z=-5.45*(1-t)+z*t,pitch=p*t+12*a,yaw=w*t+8*a)).inverted()
                for label,pads in data['supports'].items():
                    flags={j for pad in pads.values() for j in
                           b.fit.person_ball(body,inv@Vector(pad['center']),pad['radius_BU']).values()}
                    if 'overlap' in flags:
                        counts[label]['overlap']+=1
                    elif 'uncertain' in flags:
                        counts[label]['uncertain_only']+=1
            paths[mode]=counts
        out[str(size)]=paths
    return out


def run():
    assert Path(bpy.data.filepath).resolve()==TARGET
    data=json.loads((P/'comparison.json').read_text())
    reference=bpy.data.scenes[b.SCENES['inside']]
    original=b.app.meshes(reference)
    if LABEL in bpy.data.scenes:
        bpy.data.scenes.remove(bpy.data.scenes[LABEL])
    scene=b.prior.clone(reference,LABEL)
    geometry=b.app.meshes(scene)
    assert geometry==original
    objects=b.app.physical_objects(scene)
    tails=[o for k,o in objects.items() if k.startswith('Tail02_')]
    rig=tails[0].parent
    root=b.stage.PIVOT+1.20*(b.app.prev.ROOT-b.stage.PIVOT)
    rotation=Matrix.Translation(root)@Matrix.Rotation(math.radians(20),4,'X')@Matrix.Translation(-root)
    parent=bpy.data.objects.new('STEP 2.6 | B tail orientation trial',None)
    scene.collection.objects.link(parent)
    parent.parent=rig
    parent.matrix_basis=rig.matrix_world.inverted()@rotation@rig.matrix_world
    for obj in tails:
        assert obj.parent==rig
        obj.parent=parent
    bpy.context.view_layer.update()
    geometry=b.app.meshes(scene)
    assert all(g==geometry[k] for k,g in original.items() if not k.startswith('Tail02_'))
    refobjects=b.app.physical_objects(reference)
    assert all(tuple(v.co) == tuple(refobjects[k].data.vertices[v.index].co)
               for k,o in objects.items() if k.startswith('Tail02_') for v in o.data.vertices)
    paths=b.entry(geometry,data['seat_search'],data['scale'])
    checks={}
    for f in range(1,110):
        scene.frame_set(f)
        dg=bpy.context.evaluated_depsgraph_get()
        evaluated={k:b.base.mesh_data(o,dg) for k,o in objects.items()}
        checks[str(f)]=b.app.prev.tail_assembly(evaluated)
    scene.frame_set(1)
    bpy.context.window.scene=bpy.data.scenes[b.app.CURRENT]
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(TARGET),load_ui=False)
    assert b.app.meshes(bpy.data.scenes[LABEL])==geometry
    for f in range(1,110):
        scenes=[bpy.data.scenes[n] for n in (b.SCENES['inside'],LABEL)]
        snapshots=[]
        for s in scenes:
            bpy.context.window.scene=s
            s.frame_set(f)
            dg=bpy.context.evaluated_depsgraph_get()
            snapshots.append({n:[tuple(v.co) for v in o.evaluated_get(dg).data.vertices]
                              for n,o in b.app.physical_objects(s).items() if n.startswith('Tail02_')})
        assert snapshots[0]==snapshots[1]
    data['entry_support_envelopes']=support_route_counts(data)
    data['tail_trial']={'angle':20,'label':LABEL,'entry':paths,'contacts_109_frames':checks}
    (P/'comparison.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
    print('PASS: B +20° trial preserved evaluated local tail mesh on all 109 frames')


if __name__=='__main__':
    run()

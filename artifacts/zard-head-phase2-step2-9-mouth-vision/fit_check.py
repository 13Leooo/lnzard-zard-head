"""Conservative mesh-envelope fit tests on STEP 2.8's virtual anatomy."""
from pathlib import Path
import json
import runpy

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
s = runpy.run_path(str(HERE/'compare.py'))
app,fit,previous = (s[k] for k in ('app','fit','previous'))
ref = bpy.data.scenes[s['REFERENCE']]
original = app.meshes(ref)
mouth = original[s['MOUTH']]
parts = [s['Facet']([mouth['v'][i] for i in t]) for t in mouth['t'][:2]]
history = json.loads((s['old']['PREV']/'comparison.json').read_text())
scale = history['reference_mm_per_BU']

# A common solid envelope deliberately also encloses the mouth apertures.
# Offsets along the facet normal mapped to the original global-Y seat.
vertices, triangles = [], []
bounds = (-.002,.020)
for facet in parts:
    j = len(vertices)
    vertices.extend(tuple(facet.point(v,d)) for d in bounds for v in facet.boundary)
    triangles.extend(tuple(j+i for i in t) for t in
          ((0,1,2),(5,4,3),(0,3,4),(0,4,1),(1,4,5),(1,5,2),(2,5,3),(2,3,0)))
envelope = original | {s['MOUTH']:{'v':vertices,'t':triangles}}

# Verify containment of every candidate vertex using the sheared local frame
# and union of the two facet prisms before interpreting the fit results.
for scene in bpy.data.scenes:
    if not scene.name.startswith('STEP 2.9 | '):
        continue
    bpy.context.window.scene = scene
    o = app.physical_objects(scene)[s['MOUTH']]
    for v in o.data.vertices:
        world = o.matrix_world @ v.co
        inside = False
        for f in parts:
            delta = world-f.origin
            depth = delta.dot(f.n)/f.depth.dot(f.n)
            planar = delta-f.depth*depth
            if bounds[0]-1e-5 <= depth <= bounds[1]+1e-5 and f.contains(
                    Vector((planar.dot(f.u),planar.dot(f.v))), -1e-5):
                inside = True
                break
        assert inside, (scene.name,tuple(world))

boxes = fit.assign_bounds(envelope)
static = {}
for size in previous.SIZES:
    body,_ = fit.anatomy(scale,size)
    static[str(size)] = {}
    for label,pose in s['POSES'].items():
        matrix = previous.pose_matrix(pose)
        inverse = matrix.inverted()
        contacts = app.contact(envelope,boxes,body,matrix)
        static[str(size)][label] = {
            'body_contacts':{name:sorted(parts) for name,parts in contacts.items()},
            'supports':{mode:{name:fit.person_ball(body,inverse@Vector(p['center']),p['radius_BU'])
                             for name,p in pads.items()} for mode,pads in history['supports'].items()}}

dynamic = {}
for label in ('neutral','lowered'):
    pose = s['POSES'][label]
    entry = previous.entry_probe(envelope,590,scale,pose)
    iem = previous.iem_probe(envelope,590,scale,pose)
    dynamic[label] = {'entry':{name:{'sample_count':len(rows),
            'blocked':sum(bool(r['contacts']) for r in rows),
            'mouth_contact_samples':sum(any(s['MOUTH'] in hits for hits in r['contacts'].values()) for r in rows)}
            for name,rows in entry.items()},
        'iem':{side:{route:{k:v for k,v in record.items() if k!='IEM_trace'}
                     for route,record in routes.items()} for side,routes in iem.items()}}
    print(label,dynamic[label]['entry'],flush=True)

(HERE/'fit.json').write_text(json.dumps({'model':'union of two solid facet prisms, all A/B/C vertices inside',
    'normal_depth_bounds_BU':bounds,'static':static,'dynamic_590':dynamic},indent=2)+'\n')

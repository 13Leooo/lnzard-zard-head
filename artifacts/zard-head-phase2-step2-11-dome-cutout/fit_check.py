"""Replay the STEP 2.10 fit probes against the reopened cut models."""
import gzip
import json
from pathlib import Path
import runpy

import bpy
from mathutils import Vector

OUT = Path(__file__).resolve().parent
s = runpy.run_path(str(OUT/'compare.py'))
s210 = runpy.run_path(str(s['PREV']/'fit_check.py'))
app, base, fit, previous = (s[k] for k in ('app','base','fit','previous'))
assert Path(bpy.data.filepath).resolve()==s['RESULT']
pr = json.loads((s['PREV']/'summary.json').read_text())
scale = pr['scale_reference_mm_per_BU']
pads = pr['support_layouts_590'][pr['selected_support_layout']]
reference_name = s['old']['REFERENCE']
if reference_name not in bpy.data.scenes:
    with bpy.data.libraries.load(str(s['SOURCE']),link=False) as (available,requested):
        assert reference_name in available.scenes
        requested.scenes = [reference_name]
orig = app.meshes(bpy.data.scenes[reference_name])
labels = {'baseline':s['REF']}|s['LABELS']
out = {}
for key,scene in labels.items():
    geo = app.meshes(bpy.data.scenes[scene])
    assembly = s['s']['envelope'](geo,orig)
    boxes = fit.assign_bounds(assembly)
    dome = base.mesh_tree(geo[s['DOME']])
    out[key] = {
        'static':{str(size):{pose:s['s']['contacts'](assembly,size,scale,value,boxes)
                             for pose,value in s['POSES'].items()} for size in previous.SIZES},
        'reference_support_to_dome_BU':{
            n:{'surface_margin':(q:=dome.find_nearest(Vector(p['center'])))[3]-p['radius_BU'],
               'point':tuple(q[0])} for n,p in pads.items()},
        'dynamic_590':{}}
    for label in ('neutral','step210_A_590'):
        pose = s['POSES'][label]
        removal = s210['removal'](assembly,pose,scale)
        iem = previous.iem_probe(assembly,590,scale,pose)
        out[key]['dynamic_590'][label] = {
            'entry_and_reverse':removal,
            'IEM_routes':{side:{r:{a:b for a,b in row.items() if a!='IEM_trace'}
                                for r,row in routes.items()} for side,routes in iem.items()}}
        print(key,label,[(n,v['body_blocked'],v['body_or_IEM_blocked']) for n,v in removal.items()],flush=True)

(OUT/'fit.json.gz').write_bytes(gzip.compress(json.dumps({
    'scope':'4 sizes static; 590 mm neutral and STEP 2.10 A pose for dynamic probes',
    'model':'solid mouth envelope for fit; actual cut dome; two reversible paths with 121 samples each',
    'results':out},separators=(',',':')).encode(),mtime=0))

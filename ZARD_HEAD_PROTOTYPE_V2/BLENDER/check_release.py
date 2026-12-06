"""Read back STL catalogue and sample the assembled outlines from 15 views."""
import csv
import hashlib
import itertools
import json
from pathlib import Path
import runpy

import bpy
from mathutils import Vector

OUT=Path(__file__).resolve().parents[1]
s=runpy.run_path(str(OUT/'BLENDER/revise.py'))
b=s['b']; p=s['p']
assert Path(bpy.data.filepath).resolve()==s['TARGET']
report=json.loads((OUT/'VALIDATION_REPORT/mesh-audit.json').read_text())
with (OUT/'DIMENSIONS/parts-mm.csv').open() as f:
    csv_rows={r['id']:r for r in csv.DictReader(f)}
expected=set()
hashes={}
for row in report['parts']:
    file=OUT/row['file']
    assert row['id'] in csv_rows
    assert csv_rows[row['id']]['STL']==row['file']
    assert row['file'].startswith('STL_READY/') == (row['status']=='READY_TRIAL')
    expected.add(row['file'])
    hashes[row['file']]=hashlib.sha256(file.read_bytes()).hexdigest()
    g=b['read_stl'](file)
    assert max(abs(a-float(csv_rows[row['id']][n+'_mm'])) for a,n in zip(b['dimensions'](g),'XYZ'))<.002
    if row['status']=='READY_TRIAL':
        assert not s['quality_reasons'](b['quality'](g))
        assert not row['overlap']
assert expected=={str(f.relative_to(OUT)) for f in OUT.rglob('*.stl')}

p211=p['p']
views=[(a,0) for a in (0,20,-20,45,-45,90,-90,135,-135,180)]
views += [(a,e) for a,e in ((0,35),(0,-35),(0,-55),(-25,-45),(25,-45))]
scenes=[bpy.data.scenes[n] for n in (s['BASELINE'],s['ASSEMBLY'])]
trees=[]
reference_parts={}
materials={}
weave=None
for scene in scenes:
    bpy.context.window.scene=scene
    dg=bpy.context.evaluated_depsgraph_get()
    fixed={}
    for obj in scene.objects:
        key=obj.name.split()[0]
        mat=tuple(m.name for m in obj.data.materials)
        assert key not in materials or materials[key]==mat
        materials[key]=mat
        g=p['base'].mesh_data(obj,dg)
        if key=='WEAVE':
            if weave is None:
                weave=b['tree'](g)
            continue
        fixed[key]=g
        if scene==scenes[0]:
            reference_parts[key]=b['tree'](g)
    trees.append(b['tree'](p211['combined'](fixed,list(fixed))))
center=Vector((0,1.2,-1.3))
grid=161
span=8
outlines={}
for yaw,elevation in views:
    direction=p211['direction'](yaw,elevation)
    u=direction.cross(Vector((0,0,1))).normalized()
    v=u.cross(direction)
    a,c=[],[]
    for j,i in itertools.product(range(grid),repeat=2):
        point=center+u*(span*(i/(grid-1)-.5))+v*(span*(j/(grid-1)-.5))-direction*10
        blocked=weave.ray_cast(point,direction,20)[0] is not None
        if blocked:
            a.append(True);c.append(True)
        else:
            a.append(trees[0].ray_cast(point,direction,20)[0] is not None)
            c.append(trees[1].ray_cast(point,direction,20)[0] is not None)
    bc=p211['outside'](a,grid)
    cc=p211['outside'](c,grid)
    def limits(mask):
        xy=[(i%grid,i//grid) for i,v in enumerate(mask) if v]
        return [[min(q),max(q)] for q in zip(*xy)]
    changed_parts=[]
    for k in bc^cc:
        j,i=divmod(k,grid)
        point=center+u*(span*(i/(grid-1)-.5))+v*(span*(j/(grid-1)-.5))-direction*10
        witnesses=sorted((dist,n) for n,index in reference_parts.items()
                        for hit,_,_,dist in [index.ray_cast(point,direction,20)] if hit is not None)
        if witnesses:
            changed_parts.append({'sample':[i,j],'baseline_first_part':witnesses[0][1]})
    outlines[f'{yaw}/{elevation}']={'changed_outline_witnesses':changed_parts,'exterior_background_changed_pixels':len(bc^cc),
            'occupied_pixels_lost':sum(x and not y for x,y in zip(a,c)),
            'occupied_pixels_added':sum(y and not x for x,y in zip(a,c)),
            'axis_extents_match':limits(a)==limits(c)}
(OUT/'VALIDATION_REPORT/release-check.json').write_text(json.dumps({
    'stl_readback_dimensions_match_csv':True,'file_sha256':hashes,
    'materials_match_positioned_parts':True,'sampled_assembly_outline':{
        'scope':'C STEP 2.13 vs C STEP 2.14, frame 1','grid_side':grid,'span_BU':span,'views':outlines}},
    indent=2)+'\n')
print(outlines,flush=True)

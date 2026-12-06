"""Read back all STLs and compare the saved outer projections across 15 views."""
import csv
import hashlib
import itertools
import json
from pathlib import Path
import runpy

import bpy
from mathutils import Vector

OUT=Path(__file__).resolve().parents[1]
s=runpy.run_path(str(OUT/'BLENDER/build.py')); b,p=s['b'],s['p']
assert Path(bpy.data.filepath).resolve()==s['TARGET']
report=json.loads((OUT/'VALIDATION_REPORT/mesh-audit.json').read_text())
with (OUT/'DIMENSIONS/parts-mm.csv').open() as f:
    catalogue={r['id']:r for r in csv.DictReader(f)}
paths={}
for row in report['parts']:
    file=OUT/row['STL']
    assert catalogue[row['id']]['STL']==row['STL']
    assert row['STL'].startswith('STL_READY/')==(row['status']=='SINGLE_PART_TRIAL')
    paths[row['STL']]=hashlib.sha256(file.read_bytes()).hexdigest()
    g=b['read_stl'](file)
    assert max(abs(i-float(catalogue[row['id']][axis+'_mm'])) for i,axis in zip(b['dimensions'](g),'XYZ'))<.002
    if row['status']=='SINGLE_PART_TRIAL':
        q=b['quality'](g)
        assert s['clean_topology'](q)
        if row['id'].startswith('D01-'):
            assert report['dome_wall']['lower_bound_mm']>=s['TRIAL_WALL']
        else:
            assert not s['s']['quality_reasons'](q)
assert set(paths)=={str(f.relative_to(OUT)) for f in OUT.rglob('*.stl')}
p211=p['p']
trees={}
axes={}
reference_head=None
for scheme in (s['A'],s['B'],s['C']):
    geo,objects=s['scene_parts'](scheme)
    trees[scheme]=b['tree'](p211['combined'](geo,list(geo)))
    for n,o in objects.items():
        if n in axes:
            assert tuple(m.name for m in o.data.materials)==axes[n]
        else:
            axes[n]=tuple(m.name for m in o.data.materials)
    if scheme==s['A']:
        reference_head={n:g for n,g in geo.items() if not n.startswith('T')}
        trees['A head only']=b['tree'](p211['combined'](reference_head,list(reference_head)))
    if scheme==s['C']:
        revised_dome=reference_head|{n:g for n,g in geo.items() if n.startswith('D01-')}
        trees['A head with only dome revised']=b['tree'](p211['combined'](revised_dome,list(revised_dome)))
views=[(a,0) for a in (0,20,-20,45,-45,90,-90,135,-135,180)]
views+=[(a,e) for a,e in ((0,35),(0,-35),(0,-55),(-25,-45),(25,-45))]
grid=161
span=8
center=Vector((0,1.2,-1.3))
out={}
for yaw,elevation in views:
    d=p211['direction'](yaw,elevation)
    u=d.cross(Vector((0,0,1))).normalized()
    v=u.cross(d)
    masks={n:[] for n in trees}
    for j,i in itertools.product(range(grid),repeat=2):
        ray=center+u*(span*(i/(grid-1)-.5))+v*(span*(j/(grid-1)-.5))-d*10
        for n,t in trees.items():
            masks[n].append(t.ray_cast(ray,d,20)[0] is not None)
    res={}
    for name,ref,candidate in (('B full',s['A'],s['B']),('C head only','A head only',s['C']),
                               ('dome-only revision','A head only','A head with only dome revised')):
        a,z=masks[ref],masks[candidate]
        def bounds(mask):
            xy=[(i%grid,i//grid) for i,v in enumerate(mask) if v]
            return [[min(q),max(q)] for q in zip(*xy)]
        res[name]={'outline_background_pixel_changes':len(p211['outside'](a,grid)^p211['outside'](z,grid)),
                   'lost_pixels':sum(x and not y for x,y in zip(a,z)),
                   'added_pixels':sum(y and not x for x,y in zip(a,z)),
                   'bounds_reference_and_candidate':[bounds(a),bounds(z)]}
    out[f'{yaw}/{elevation}']=res
(OUT/'VALIDATION_REPORT/release-check.json').write_text(json.dumps({
    'stl_units_read_back':'mm','sha256':paths,'shared_material_assignments_match':True,
    'sampled_outline':{'grid_side':grid,'span_BU':span,'views':out}},indent=2)+'\n')
print('PASS: STL read-back and 15 view comparisons',flush=True)

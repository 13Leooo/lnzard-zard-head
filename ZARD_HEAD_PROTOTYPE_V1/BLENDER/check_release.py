"""Read-back check for the static manufacturing scenes and the ready STLs."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import runpy
import re

import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
s=runpy.run_path(str(ROOT/'BLENDER/build.py'))
p=s['p']; app=p['app']
assert Path(bpy.data.filepath).resolve()==s['OUTPUT']
source=bpy.data.scenes['STEP 2.12 | '+p['LABELS']['A2']]
geo=app.meshes(source)
source_objects=app.physical_objects(source)
report=json.loads((ROOT/'VALIDATION_REPORT/mesh-audit.json').read_text())
scale=report['scale_mm_per_BU']
results={}

for kind in 'ABC':
    scene=bpy.data.scenes['STEP 2.13 | '+kind+' manufacturing comparison']
    bpy.context.window.scene=scene
    assert abs(scene.unit_settings.scale_length-scale/1000)<1e-6
    entries=defaultdict(list)
    vertices=defaultdict(set)
    signatures=set()
    dg=bpy.context.evaluated_depsgraph_get()
    for obj in scene.objects:
        name=obj['source_component']
        part=p['base'].mesh_data(obj,dg)
        signature=frozenset(tuple(round(x,6) for x in v) for v in part['v'])
        assert signature not in signatures,(kind,obj.name)
        signatures.add(signature)
        if name in source_objects:
            assert obj.data.materials[0]==source_objects[name].data.materials[0]
        entries[name].append(s['tree'](part))
        vertices[name].update(signature)
    missing_vertices={}
    max_mm=0
    sampled=0
    for name,m in geo.items():
        initial={tuple(round(x,6) for x in v) for v in m['v']}
        absent=len(initial-vertices[name])
        if absent:
            missing_vertices[name]=absent
        if name==p['MOUTH']:
            continue # static authored weave vertices are checked above
        for t in m['t']:
            a,b,c=(Vector(m['v'][j]) for j in t)
            for pos in (a,(a+b+c)/3):
                delta=min(index.find_nearest(pos)[3] for index in entries[name]) * scale
                assert delta<.10,(kind,name,delta)
                max_mm=max(max_mm,delta)
                sampled+=1
    weave=[o for o in scene.objects if o['source_component']==p['MOUTH']]
    assert len(weave)==1 and len(weave[0].data.vertices)==len(geo[p['MOUTH']]['v'])
    assert len(scene.objects)-1==report['schemes'][kind]['pieces']
    results[kind]={'authored_surface_samples':sampled,'max_surface_sample_difference_mm':max_mm,
                   'positioned_duplicate_vertex_sets':0,'material_assignments_match':True,
                   'unmatched_authored_vertices_at_1e6_BU_rounding':missing_vertices}

with (ROOT/'DIMENSIONS/parts-mm.csv').open() as f:
    rows=list(csv.DictReader(f))
assert len(rows)==len(report['parts'])
ready={r['STL'] for r in rows if r['scheme']=='C' and r['status']=='PASS_PROVISIONAL'}
actual={str(p.relative_to(ROOT)) for p in (ROOT/'STL_READY').rglob('*.stl')}
assert ready==actual and len(ready)==3
for row in (r for r in rows if r['scheme']=='C'):
    m=s['read_stl'](ROOT/row['STL'])
    assert max(abs(a-float(row[k+'_mm'])) for a,k in zip(s['dimensions'](m),'XYZ'))<.002
    if row['STL'] in ready:
        q=s['quality'](m)
        assert all(not q[k] for k in ('open_edges','nonmanifold_edges','inconsistent_edges','degenerate_faces',
                                     'intersections_nonadjacent','duplicate_triangles'))
        assert q['components']==1 and q['signed_mm3']>0 and q['sample_min_mm']>=s['MIN_MM']
        assert q['thickness_samples']==q['thickness_expected_samples']
for pth in ROOT.rglob('*.md'):
    for url in re.findall(r'\]\(([^)]+)\)',pth.read_text()):
        if '://' not in url:
            assert (pth.parent/url.split('#')[0]).resolve().exists(),(pth,url)
(ROOT/'VALIDATION_REPORT/release-check.json').write_text(json.dumps(
    {'scenes':results,'ready_stl':sorted(ready),'all_C_STL_dimensions_match_csv':True},indent=2)+'\n')
print(results,flush=True)

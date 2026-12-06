"""Reproduce the isolated A2 chin-thickness tradeoff."""
import bpy
import csv
import gzip
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
b=runpy.run_path(str(ROOT/'BLENDER/build.py'))
p=b['p']; app=p['app']; fit=p['fit']
assert Path(bpy.data.filepath).resolve()==b['SOURCE']
scene=bpy.data.scenes['STEP 2.12 | '+p['LABELS']['A2']]
chin=app.meshes(scene)[p['CHIN']]
material=app.physical_objects(scene)[p['CHIN']].data.materials[0]
with gzip.open(b['PREV']/'analysis.json.gz','rt') as f:
    d=json.load(f)
scale=d['size_reference_mm_per_BU']
plan=d['paths']['A2']['590']['selected']
person,_=fit.anatomy(scale,590)
with (ROOT/'VALIDATION_REPORT/chin-thickness-trial.csv').open('w',newline='') as f:
    rows=csv.writer(f,lineterminator='\n')
    rows.writerow(('nominal_inward_skin_mm','590mm_body_contact_samples_of_241','min_bound_BU','facet_ray_min_mm'))
    for thickness in (2.4,2.,1.6,1.2,.8,.4):
        part={p['CHIN']:b['solidify'](chin,material,scale,thickness)}
        boxes=p['local_boxes'](part)
        states=[p['sample_contacts'](part,boxes,person,p['route_matrix'](i/240,plan['recipe'],plan['seat']))
                for i in range(241)]
        thickness_min=b['quality'](b['multiplier'](b['recalc'](part[p['CHIN']]),scale))['sample_min_mm']
        rows.writerow((thickness,sum(bool(h) for h,_ in states),min(m for _,m in states),thickness_min))

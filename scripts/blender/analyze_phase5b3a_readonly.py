"""STEP1: read approved blend; export actual mesh/camera measurements only.
No mesh setters, save operator, geometry creation or rendering. Scene image aspect is set only in memory for projection measurement.
"""
import bpy,json,hashlib,sys
from pathlib import Path
from bpy_extras.object_utils import world_to_camera_view
ROOT=Path(__file__).resolve().parents[2];args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [];out=ROOT/(args[0] if args else 'artifacts/phase5b3a-geometry-analysis');dest=out/'mesh-audit.json';assert not dest.exists()
source=ROOT/'artifacts/phase5b3-right-eye/zard-phase5b3-right-eye-trial.blend';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();before=sha(source);bpy.ops.wm.open_mainfile(filepath=str(source));s=bpy.context.scene
ids=json.loads((ROOT/'artifacts/phase5b2-symmetric-armor/build-proof.json').read_text())['geometry'];parts={};prefix={'CentralArmor':'C','RightWedgeArmor':'R','LeftWedgeArmor':'L'}
for name,old in ids.items():
 o=s.objects[name];o.data.calc_loop_triangles();assert [list(v.co) for v in o.data.vertices]==old['vertices'];assert [list(p.vertices) for p in o.data.polygons]==old['faces'];p=prefix[name]
 parts[name]={'prefix':p,'matrix_world':[list(row) for row in o.matrix_world],'vertices':[{'id':f'{p}:V{v.index:02}','index':v.index,'feature':old['ids'][v.index],'xyz':list(o.matrix_world@v.co)} for v in o.data.vertices],'edges':[{'id':f'{p}:E{e.index:02}','index':e.index,'vertices':list(e.vertices),'features':[old['ids'][i] for i in e.vertices]} for e in o.data.edges],'faces':[{'id':f'{p}:P{f.index:02}','index':f.index,'vertices':list(f.vertices),'features':[old['ids'][i] for i in f.vertices],'normal':list(f.normal)} for f in o.data.polygons],'triangles':[list(t.vertices) for t in o.data.loop_triangles]}
views={};viewcams={'front':'Sym_front','oblique-right':'Sym_oblique-right','right':'Sym_right',**{n:'Ref_'+n for n in ['red-front','silver-side','7030','7032','7034']}}
for view,name in viewcams.items():
 # world_to_camera_view uses scene aspect only; dimensions are identical to
 # existing approved renders for each view, set in memory for measurement.
 w,h=(658,1536) if view in ['7030','7032','7034'] else ((1195,1536) if view=='red-front' else ((1528,1536) if view=='silver-side' else (960,960)))
 s.render.resolution_x=w;s.render.resolution_y=h;s.render.resolution_percentage=100;cam=s.objects[name];bpy.context.view_layer.update();project=lambda v:[(q:=world_to_camera_view(s,cam,v)).x*w,(1-q.y)*h]
 pp={part:{v['feature']:project(s.objects[part].matrix_world@s.objects[part].data.vertices[v['index']].co) for v in data['vertices']} for part,data in parts.items()};eye=s.objects['EyeR_OuterRing'];rim=[project(eye.matrix_world@v.co) for v in eye.data.vertices[:96]]
 views[view]={'camera':name,'resolution':[w,h],'camera_matrix_world':[list(row) for row in cam.matrix_world],'ortho_scale':cam.data.ortho_scale,'armor_points':pp,'eye_outer_curve':rim}
assert sha(source)==before
out.mkdir(parents=True,exist_ok=True);dest.write_text(json.dumps({'source_blend':str(source.relative_to(ROOT)),'source_sha256_before':before,'source_sha256_after':sha(source),'stage':'STEP1 analysis only; no mesh mutation or blend save','parts':parts,'views':views},indent=2)+'\n');print('PASS: actual vertices/edges/polygons/cameras exported read-only; source blend unchanged')

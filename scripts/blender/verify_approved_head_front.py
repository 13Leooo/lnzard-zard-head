"""Read-only unified guard for all seven approved face and eye parts."""
import argparse,hashlib,json,sys
from pathlib import Path
import bpy
ROOT=Path(__file__).resolve().parents[2]
MANIFEST=ROOT/'design/approved/head-front-complete.json'
PARTS=['CentralArmor','RightWedgeArmor','LeftWedgeArmor','EyeR_OuterRing','EyeR_AnnularSupport','EyeL_OuterRing','EyeL_AnnularSupport']
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def snapshot():
 result={};deps=bpy.context.evaluated_depsgraph_get()
 for name in PARTS:
  o=bpy.context.scene.objects.get(name);assert o is not None and o.type=='MESH',f'Missing protected part: {name}'
  e=o.evaluated_get(deps);m=e.to_mesh()
  try:
   result[name]={'vertices':[list(v.co) for v in o.data.vertices],'faces':[list(p.vertices) for p in o.data.polygons],'matrix_world':[list(r) for r in o.matrix_world],'modifiers':[(m.name,m.type) for m in o.modifiers],'evaluated_world_vertices':[list(e.matrix_world@v.co) for v in m.vertices],'evaluated_faces':[list(p.vertices) for p in m.polygons]}
  finally:e.to_mesh_clear()
 return result

def verify(candidate=None):
 manifest=json.loads(MANIFEST.read_text());assert set(manifest['parts'])==set(PARTS)
 retained=[]
 for item in manifest['immutable_files']:
  p=ROOT/item['path'];assert hashlib.sha256(p.read_bytes()).hexdigest()==item['sha256'],f'Approved file changed: {item["path"]}'
  retained.append(item['path'])
 face=json.loads((ROOT/'design/approved/face-armor-prototype-03.json').read_text())
 right=json.loads((ROOT/'design/approved/right-eye-fit-c.json').read_text())
 for name in PARTS[:3]:assert manifest['parts'][name]['geometry_sha256']==face['armor_geometry_sha256'][name]
 for name in PARTS[3:5]:assert manifest['parts'][name]['geometry_sha256']==right['geometry_sha256'][name]
 target=candidate.resolve() if candidate else ROOT/manifest['baseline_blend']
 bpy.ops.wm.open_mainfile(filepath=str(target));result={}
 for name,value in snapshot().items():
  actual=digest(value);assert actual==manifest['parts'][name]['geometry_sha256'],f'Approved geometry changed: {name}'
  result[name]={'status':'PASS','geometry_sha256':actual,'vertices':len(value['vertices']),'faces':len(value['faces'])}
 return {'status':'PASS','candidate':str(target),'candidate_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'parts':result,'immutable_files_verified':retained,'legacy_face_and_right_hashes_match':True,'mode':'read-only; no blend save or geometry edits','unverified':['physical fastening','strength','manufacturing tolerances','absolute dimensions']}

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--candidate',type=Path);p.add_argument('--report',type=Path)
 a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
 result=verify(a.candidate)
 if a.report:
  a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(result,indent=2)+'\n')
 print('PASS: all 7 approved parts, 3 immutable blend masters, and legacy approval records unchanged')

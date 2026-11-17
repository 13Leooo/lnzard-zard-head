"""Read-only approval guard for right C-fit geometry and immutable master."""
import argparse,hashlib,json,sys
from pathlib import Path
import bpy
ROOT=Path(__file__).resolve().parents[2]
MANIFEST=ROOT/'design/approved/right-eye-fit-c.json'
PARTS=['EyeR_OuterRing','EyeR_AnnularSupport']
def snapshot():
 result={};deps=bpy.context.evaluated_depsgraph_get()
 for name in PARTS:
  o=bpy.context.scene.objects.get(name);assert o is not None and o.type=='MESH',name
  e=o.evaluated_get(deps);m=e.to_mesh()
  try:
   result[name]={'vertices':[list(v.co) for v in o.data.vertices],'faces':[list(p.vertices) for p in o.data.polygons],'matrix_world':[list(r) for r in o.matrix_world],'modifiers':[(m.name,m.type) for m in o.modifiers],'evaluated_world_vertices':[list(e.matrix_world@v.co) for v in m.vertices],'evaluated_faces':[list(p.vertices) for p in m.polygons]}
  finally:e.to_mesh_clear()
 return result
def digest(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--candidate',type=Path)
 a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
 approved=json.loads(MANIFEST.read_text());source=ROOT/approved['source_blend']
 assert hashlib.sha256(source.read_bytes()).hexdigest()==approved['source_sha256'],'Approved C master changed'
 bpy.ops.wm.open_mainfile(filepath=str(a.candidate.resolve() if a.candidate else source))
 for name,value in snapshot().items():assert digest(value)==approved['geometry_sha256'][name],f'Approved right eye changed: {name}'
 print('PASS: immutable approved C master and right ring/support geometry unchanged')

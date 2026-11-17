"""Read-only guard for approved prototype03 armor, including future eye-fit files.
blender -b --disable-autoexec --python-exit-code 1 --python scripts/blender/verify_approved_face_armor.py
Append -- --candidate /absolute/path/new-eye-fit.blend to validate a future file.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path
import bpy
ROOT=Path(__file__).resolve().parents[2]
MANIFEST=ROOT/'design/approved/face-armor-prototype-03.json'
PARTS=['CentralArmor','RightWedgeArmor','LeftWedgeArmor']

def snapshot():
    result={}
    deps=bpy.context.evaluated_depsgraph_get()
    for name in PARTS:
        o=bpy.context.scene.objects.get(name)
        assert o is not None and o.type=='MESH',f'Missing approved armor: {name}'
        evaluated=o.evaluated_get(deps)
        mesh=evaluated.to_mesh()
        try:
            result[name]={'vertices':[list(v.co) for v in o.data.vertices],
                          'faces':[list(f.vertices) for f in o.data.polygons],
                          'matrix_world':[list(row) for row in o.matrix_world],
                          'modifiers':[(m.name,m.type) for m in o.modifiers],
                          'evaluated_world_vertices':[list(evaluated.matrix_world@v.co) for v in mesh.vertices],
                          'evaluated_faces':[list(f.vertices) for f in mesh.polygons]}
        finally:evaluated.to_mesh_clear()
    return result

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--candidate',type=Path)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    approved=json.loads(MANIFEST.read_text());source=ROOT/approved['source_blend']
    assert hashlib.sha256(source.read_bytes()).hexdigest()==approved['source_sha256'],'Approved master bytes changed'
    target=a.candidate.resolve() if a.candidate else source
    bpy.ops.wm.open_mainfile(filepath=str(target))
    actual=snapshot()
    for name in PARTS:
        assert digest(actual[name])==approved['armor_geometry_sha256'][name],f'Approved armor changed: {name}'
    print('PASS: approved master SHA-256 and all 3 armor meshes/transforms/evaluated shapes unchanged')

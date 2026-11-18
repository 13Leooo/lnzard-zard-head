"""Read-only guard for the approved face, mouth and chin assembly."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_approved_head_front import ROOT, digest, verify as verify_head_front

MANIFEST = ROOT / 'design/approved/mouth-jaw-04.json'
PARTS = ('MouthMesh02', 'MouthFrame02', 'ChinArmor04')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot():
    depsgraph = bpy.context.evaluated_depsgraph_get()
    result = {}
    for name in PARTS:
        obj = bpy.context.scene.objects.get(name)
        assert obj is not None and obj.type == 'MESH', f'Missing protected part: {name}'
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        try:
            result[name] = {
                'vertices': [list(v.co) for v in obj.data.vertices],
                'faces': [(list(p.vertices), p.use_smooth, p.material_index) for p in obj.data.polygons],
                'matrix': [list(row) for row in obj.matrix_world],
                'modifiers': [(m.name, m.type) for m in obj.modifiers],
                'evaluated_vertices': [list(evaluated.matrix_world @ v.co) for v in mesh.vertices],
                'evaluated_faces': [list(p.vertices) for p in mesh.polygons],
                'materials': [m.name for m in obj.data.materials],
                'render_visible': not obj.hide_render,
            }
        finally:
            evaluated.to_mesh_clear()
    return result


def verify(candidate=None):
    manifest = json.loads(MANIFEST.read_text())
    assert set(manifest['geometry_sha256']) == set(PARTS)
    baseline = manifest['baseline_blend']
    immutable = manifest['immutable_blends']
    assert baseline in immutable
    for relative, checksum in immutable.items():
        assert sha(ROOT / relative) == checksum, f'Original changed: {relative}'
    target = candidate or ROOT / baseline
    approved_face = verify_head_front(target)
    actual = {name: digest(state) for name, state in snapshot().items()}
    for name, checksum in actual.items():
        assert checksum == manifest['geometry_sha256'][name], f'Approved geometry changed: {name}'
    return {
        'status': 'PASS',
        'candidate_sha256': sha(target),
        'approved_face_and_eye_parts': approved_face['parts'],
        'approved_mouth_and_chin_geometry_sha256': actual,
        'immutable_blends_verified': len(immutable),
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--candidate', type=Path)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    report = verify(args.candidate)
    if args.report:
        with args.report.open('x') as output:
            json.dump(report, output, indent=2)
            output.write('\n')
    print('PASS: ten protected parts and all approved baseline .blend files')

"""Create a read-only-baseline rear shell design study with a head guide."""
import json
import math
import sys
from itertools import combinations
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.geometry import closest_point_on_tri

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_mouth_jaw_04 import mirror, points, triangles
from mouth_collision_geometry import EPS, cyclic, dist, intersection, point_segment
from verify_approved_mouth_jaw import MANIFEST, ROOT, sha, verify

OUT = ROOT / 'artifacts/rear-shell-study-01'
TARGET = OUT / 'zard-rear-shell-study-01.blend'
GEOMETRY = ROOT / 'outputs/rear-shell-study-01-geometry.json'
CENTER = (0, .96, -.18)
RADII = (.88, 1.05, 1.1)


def make_shell(scene):
    wedge = scene.objects['RightWedgeArmor']
    controls = dict(zip(wedge['control_ids'], map(Vector, points(wedge))))
    front, tip, lower = (controls[key] for key in ('F02R', 'S02R', 'S03R'))
    # Existing upper and rear boundary edges set the outer column of the shell.
    rows = [
        [(0, 1.37, .99), (.65, 1.30, .91), front.lerp(tip, .35)],
        [(0, 1.92, 1.07), (.72, 1.91, .95), front.lerp(tip, .70)],
        [(0, 2.43, .75), (.80, 2.43, .63), tip],
        [(0, 2.61, .20), (.80, 2.58, .13), tip.lerp(lower, .50)],
        [(0, 2.58, -.52), (.87, 2.54, -.50), lower],
    ]
    right = [tuple(p) for row in rows for p in row]
    vs = right + [mirror(p) for i, p in enumerate(right) if i % 3]
    mirrored = {i: i if i % 3 == 0 else 15 + 2 * (i // 3) + i % 3 - 1
                for i in range(len(right))}
    faces = []
    for row in range(4):
        for col in range(2):
            a = 3 * row + col
            faces += [(a, a + 3, a + 1), (a + 1, a + 3, a + 4)]
    faces += [tuple(mirrored[i] for i in reversed(face)) for face in faces]
    mesh = bpy.data.meshes.new('RearShellStudy01_Facets')
    mesh.from_pydata(vs, [], faces)
    mesh.update()
    mesh.materials.append(wedge.data.materials[0])
    shell = bpy.data.objects.new('RearShellStudy01', mesh)
    scene.collection.objects.link(shell)
    shell['stage'] = 'appearance study / zero-thickness open surface'
    shell['boundary'] = 'Open neck and forward crown transition; no cap or reinforcement'
    seam = [list(map(tuple, (front, tip))), list(map(tuple, (tip, lower)))]
    return shell, seam + [[mirror(p) for p in edge] for edge in seam]


def material_state(objects):
    return {
        obj.name: [(m.name, tuple(m.diffuse_color),
                    [(n.name, n.type, [(s.identifier, str(s.default_value))
                     for s in n.inputs if hasattr(s, 'default_value')])
                     for n in (m.node_tree.nodes if m.node_tree else [])],
                    [(link.from_node.name, link.from_socket.identifier, link.to_node.name,
                      link.to_socket.identifier) for link in (m.node_tree.links if m.node_tree else [])])
                   for m in obj.data.materials]
        for obj in objects
    }


def shell_audit(shell, fixed, seams):
    vs = points(shell)
    fs = [list(f.vertices) for f in shell.data.polygons]
    cycles = {cyclic([vs[i] for i in f]) for f in fs}
    assert {mirror(p) for p in vs} == set(vs)
    assert all(cyclic([mirror(vs[i]) for i in reversed(f)]) in cycles for f in fs)
    uses = {}
    for f in fs:
        for a, b in zip(f, f[1:] + f[:1]):
            uses.setdefault(tuple(sorted((a, b))), []).append((a, b))
    assert all(len(es) == 1 or (len(es) == 2 and es[0] == es[1][::-1])
               for es in uses.values())
    assert len(vs) - len(uses) + len(fs) == 1
    ts = triangles(shell)
    for a, b in combinations(ts, 2):
        hits, area = intersection(a, b)
        shared = set(a) & set(b)
        assert area < 1e-9 and all(
            any(dist(p, q) < EPS for q in shared) or
            any(point_segment(p, x, y) < EPS for x, y in combinations(shared, 2))
            for p in hits
        ), (a, b, hits, area)
    result = {}
    for name, other in fixed.items():
        side = 0 if name == 'RightWedgeArmor' else 2
        count = 0
        for a in ts:
            for b in other:
                hits, area = intersection(a, b)
                count += bool(hits)
                assert area < 1e-9 and all(
                    name in ('RightWedgeArmor', 'LeftWedgeArmor') and
                    any(point_segment(p, *edge) < EPS for edge in seams[side:side + 2])
                    for p in hits
                ), (name, hits, area)
        result[name] = count
    assert min(result[n] for n in ('RightWedgeArmor', 'LeftWedgeArmor')) > 0
    return {'mirrored_vertex_and_face_error': 0, 'self_intersections': 0,
            'unexpected_shell_contacts': 0, 'seam_triangle_contacts_by_part': result,
            'vertices': vs, 'faces': fs, 'edges': sorted(uses),
            'boundary_edges': [e for e, uses in uses.items() if len(uses) == 1]}


def fit_and_route(meshes):
    # Scale to a unit sphere. Its distance to a fixed triangle is 1-Lipschitz
    # with respect to translation, so sample margins also bound gaps between samples.
    normalized = {name: [tuple(Vector(tuple(x/r for x, r in zip(p, RADII)))
                               for p in t) for t in ts] for name, ts in meshes.items()}

    def scaled(center):
        return Vector(tuple(x/r for x, r in zip(center, RADII)))

    def margin(name, c):
        return min((closest_point_on_tri(c, *t) - c).length for t in normalized[name])

    seated = {name: margin(name, scaled(CENTER)) for name in meshes}
    assert min(seated.values()) > 1

    def route(path):
        sampled_min = {}
        bound = {}
        for start, end in zip(path, path[1:]):
            a, b = scaled(start), scaled(end)
            steps = math.ceil((b - a).length / .04)
            poses = [a.lerp(b, i / steps) for i in range(steps + 1)]
            half_step = (b - a).length / steps / 2
            for name in meshes:
                value = min(margin(name, pose) for pose in poses)
                sampled_min[name] = min(value, sampled_min.get(name, math.inf))
                bound[name] = min(value - half_step, bound.get(name, math.inf))
        return {'path_centers': path, 'min_sampled_radius_by_part': sampled_min,
                'continuous_lower_bound_by_part': bound,
                'certified_clear_for_unrotated_guide': min(bound.values()) > 1}

    straight = route([(0, .96, -3.5), CENTER])
    offset = route([(0, 1.25, -3.5), (0, 1.25, -.55), CENTER])
    return {'center': CENTER, 'radii': RADII, 'seated_min_normalized_radius_by_part': seated,
            'straight_from_below': straight, 'rear_offset_from_below': offset}


def main():
    assert not OUT.exists()
    before = verify()
    manifest = json.loads(MANIFEST.read_text())
    baseline = ROOT / manifest['baseline_blend']
    old_crown = ROOT / 'artifacts/crown-cover-01/zard-crown-cover-prototype-01.blend'
    expected = json.loads(old_crown.with_name('artifact-hashes.json').read_text())['sha256'][old_crown.name]
    assert sha(old_crown) == expected
    scene = bpy.context.scene
    fixed = [o for o in scene.objects if o.type == 'MESH']
    assert len(fixed) == 10 and scene.objects.get('CrownCover01') is None
    materials = material_state(fixed)
    shell, seams = make_shell(scene)
    bpy.context.view_layer.update()
    meshes = {obj.name: triangles(obj) for obj in fixed}
    report = shell_audit(shell, meshes, seams)
    report['head_guide_fit_and_route'] = fit_and_route({**meshes, shell.name: triangles(shell)})
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, location=CENTER)
    guide = bpy.context.object
    guide.name = 'HeadEnvelope_Provisional'
    guide.scale = RADII
    guide.display_type = 'WIRE'
    guide.hide_render = True
    guide['units'] = 'Uncalibrated scene units; geometry study only'
    scene.name = 'RearShellStudy01_REVIEW'
    scene.camera = scene.objects['MouthJaw02_front']
    bpy.context.view_layer.update()
    OUT.mkdir()
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
    report['protection'] = verify(TARGET)
    assert before['approved_face_and_eye_parts'] == report['protection']['approved_face_and_eye_parts']
    scene = bpy.context.scene
    assert material_state([scene.objects[n] for n in materials]) == materials
    report['approved_materials_unchanged'] = True
    report['preserved_excluded_crown_sha256'] = expected
    assert sha(baseline) == before['candidate_sha256'] and sha(old_crown) == expected
    report['front_camera_projection'] = {
        'fixed': [[list(world_to_camera_view(scene, scene.camera, Vector(v))[:2])
                   for v in t] for name, ts in meshes.items() if 'Armor' in name for t in ts],
        'shell': [list(world_to_camera_view(scene, scene.camera, Vector(v))[:2])
                  for v in report['vertices']],
    }
    (OUT / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
    GEOMETRY.parent.mkdir(exist_ok=True)
    GEOMETRY.write_text(json.dumps(meshes) + '\n')


if __name__ == '__main__':
    main()

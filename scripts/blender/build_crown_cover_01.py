"""Build a separate, bilateral faceted crown and audit it against the approved scene."""
from itertools import combinations
import json
from pathlib import Path
import sys

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_mouth_jaw_04 import mirror, points, triangles
from mouth_collision_geometry import EPS, cyclic, dist, inside_volume, intersection, point_segment
from verify_approved_mouth_jaw import MANIFEST, ROOT, verify

OUT = ROOT / 'artifacts/crown-cover-01'
TARGET = OUT / 'zard-crown-cover-prototype-01.blend'
CROWN = 'CrownCover01'
VIEWS = ('front', 'right', 'oblique-right', 'top')


def control(obj, name):
    return points(obj)[list(obj['control_ids']).index(name)]


def make_cover(scene, origin):
    # The apex touches F01. The remaining rim clears the blue wedge top planes.
    # A flat rear section at Y=2.43 provides a termination for future design.
    a = origin
    b = (0, 1.45, 1.075)
    c = (0, 2.43, .61)
    right = [(1.08, .72, 1.025), (1.37, 1.45, .52), (1.23, 2.43, .11)]
    top = [a, b, c, *right, *map(mirror, right)]
    right_faces = [(0, 3, 1), (3, 4, 1), (1, 4, 5), (1, 5, 2)]
    reflected = (0, 1, 2, 6, 7, 8, 3, 4, 5)
    top_faces = right_faces + [tuple(reflected[i] for i in reversed(f)) for f in right_faces]
    bottom = [0] + list(range(9, 17))
    vertices = top + [(x, y, z - .024) for x, y, z in top[1:]]
    faces = top_faces + [tuple(bottom[i] for i in reversed(f)) for f in top_faces]
    rim = [0, 3, 4, 5, 2, 8, 7, 6]
    for i, j in zip(rim, rim[1:] + rim[:1]):
        faces.append(tuple(dict.fromkeys((j, i, bottom[i], bottom[j]))))
    mesh = bpy.data.meshes.new(CROWN + '_FacetedShell')
    mesh.from_pydata(vertices, [], faces)
    topology = bmesh.new()
    try:
        topology.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(topology, faces=list(topology.faces))
        topology.to_mesh(mesh)
    finally:
        topology.free()
    mesh.update()
    mesh.materials.append(scene.objects['RightWedgeArmor'].data.materials[0])
    cover = bpy.data.objects.new(CROWN, mesh)
    scene.collection.objects.link(cover)
    cover['stage'] = 'crown cover prototype 01 / review pending'
    cover['front_anchor'] = 'CentralArmor F01; design point contact'
    cover['rear_boundary'] = 'Y=2.43; reserved design interface'
    return cover


def audit(cover, fixed, origin):
    vs = points(cover)
    faces = [list(p.vertices) for p in cover.data.polygons]
    edges = {}
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            edges.setdefault(tuple(sorted((a, b))), []).append((a, b))
    assert all(len(uses) == 2 and uses[0] == uses[1][::-1] for uses in edges.values())
    assert len(vs) - len(edges) + len(faces) == 2
    cycles = {cyclic([vs[i] for i in face]) for face in faces}
    assert {mirror(p) for p in vs} == set(vs)
    assert all(cyclic([mirror(vs[i]) for i in reversed(f)]) in cycles for f in faces)
    ts = triangles(cover)
    volume = sum(Vector(a).dot(Vector(b).cross(Vector(c))) / 6 for a, b, c in ts)
    assert volume > 0
    for a, b in combinations(ts, 2):
        hits, area = intersection(a, b)
        shared = set(a) & set(b)
        assert area < 1e-9 and all(
            any(dist(p, q) < EPS for q in shared) or
            any(point_segment(p, x, y) < EPS for x, y in combinations(shared, 2))
            for p in hits
        ), (a, b, hits, area)

    contacts = {}
    for other in fixed:
        other_ts = triangles(other)
        count = 0
        for a in ts:
            for b in other_ts:
                hits, area = intersection(a, b)
                count += bool(hits)
                assert area < 1e-9 and all(
                    other.name == 'CentralArmor' and dist(p, origin) < EPS for p in hits
                ), (other.name, hits, area)
        for p in points(other):
            if dist(p, origin) >= EPS:
                assert not inside_volume(p, ts), (other.name, p)
        # Open armor sheets have no enclosed volume. Check both directions for closed parts.
        edge_counts = {}
        for tri in other_ts:
            for a, b in zip(tri, tri[1:] + tri[:1]):
                key = tuple(sorted((a, b)))
                edge_counts[key] = edge_counts.get(key, 0) + 1
        closed = all(n == 2 for n in edge_counts.values())
        if closed:
            assert not any(inside_volume(p, other_ts) for p in vs), other.name
        contacts[other.name] = {'triangle_contact_pairs': count, 'unexpected_interference': 0,
                                'both_direction_containment_tested': closed}
    assert contacts['CentralArmor']['triangle_contact_pairs'] > 0
    return {'mirror_error': 0, 'closed_euler': 2, 'self_intersections': 0, 'signed_volume': volume,
            'only_allowed_contact': {'object': 'CentralArmor', 'control': 'F01', 'point': origin},
            'interference': contacts, 'vertices': vs, 'faces': faces, 'edges': sorted(edges)}


def project(scene, camera, vertices):
    coords = [world_to_camera_view(scene, camera, Vector(v)) for v in vertices]
    return [[1000 * q.x, 1000 * (1 - q.y)] for q in coords]


def main():
    assert not OUT.exists(), 'Preserve existing outputs'
    baseline = ROOT / json.loads(MANIFEST.read_text())['baseline_blend']
    verify(baseline)
    scene = bpy.context.scene
    fixed = [o for o in scene.objects if o.type == 'MESH']
    origin = control(scene.objects['CentralArmor'], 'F01')
    cover = make_cover(scene, origin)
    bpy.context.view_layer.update()
    top = scene.objects['MouthJaw02_front'].copy()
    top.data = top.data.copy()
    top.name = 'CrownCover01_top'
    scene.collection.objects.link(top)
    top.location = (0, .7, 10)
    top.rotation_euler = (0, 0, 0)
    scene.name = 'CrownCover01_REVIEW'
    scene.camera = scene.objects['MouthJaw02_front']
    bpy.context.view_layer.update()
    report = audit(cover, fixed, origin)
    report['front_baseline_triangles'] = [
        project(scene, scene.camera, tri) for obj in fixed if obj.name in ('CentralArmor', 'RightWedgeArmor', 'LeftWedgeArmor')
        for tri in triangles(obj)]
    OUT.mkdir()
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
    report['protection'] = verify(TARGET)
    scene = bpy.context.scene
    assert {o.name for o in scene.objects if o.type == 'MESH'} == {o for o in report['interference']} | {CROWN}
    assert points(scene.objects[CROWN]) == report['vertices']
    report['projections'] = {}
    for view in VIEWS:
        camera = scene.objects['CrownCover01_top' if view == 'top' else 'MouthJaw02_' + view]
        scene.camera = camera
        bpy.context.view_layer.update()
        report['projections'][view] = project(scene, camera, report['vertices'])
        scene.render.filepath = str(OUT / (view + '.png'))
        bpy.ops.render.render(write_still=True)
    (OUT / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()

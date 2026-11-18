"""Build and audit the redline chin from the preserved prototype 03 scene."""
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mouth_collision_geometry import EPS, cyclic, dist, inside_volume, intersection, point_segment
from verify_approved_head_front import PARTS, snapshot

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'artifacts/mouth-jaw-03'
OUT = ROOT / 'artifacts/mouth-jaw-04'
SOURCE = BASE / 'zard-mouth-jaw-prototype-03.blend'
TARGET = OUT / 'zard-mouth-jaw-prototype-04.blend'
VIEWS = ('front', 'right', 'oblique-right')
LOCKED = (*PARTS, 'MouthMesh02', 'MouthFrame02')
REDLINE = {'M': (225, 549), 'U': (423, 406), 'R': (528, 393),
           'K': (387, 543), 'J': (307, 583)}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mouth_state(scene):
    state = {}
    for name in LOCKED[-2:]:
        obj = scene.objects[name]
        mat = obj.data.materials[0]
        state[name] = (
            tuple(tuple(v.co) for v in obj.data.vertices),
            tuple((tuple(p.vertices), p.use_smooth, p.material_index) for p in obj.data.polygons),
            tuple(tuple(row) for row in obj.matrix_world),
            tuple(obj.modifiers.keys()), mat.name,
            tuple((node.name, node.type, tuple(
                (sock.name, repr(sock.default_value)) for sock in node.inputs
                if hasattr(sock, 'default_value'))) for node in mat.node_tree.nodes),
            tuple((link.from_node.name, link.from_socket.name, link.to_node.name,
                   link.to_socket.name) for link in mat.node_tree.links),
        )
    return state


def mirror(p):
    return (-p[0], p[1], p[2])


def points(obj):
    return [tuple(obj.matrix_world @ v.co) for v in obj.data.vertices]


def triangles(obj):
    vertices = points(obj)
    obj.data.calc_loop_triangles()
    return [tuple(vertices[i] for i in t.vertices) for t in obj.data.loop_triangles]


def collision_audit(jaw, scene, seam):
    ts = triangles(jaw)
    for a, b in combinations(ts, 2):
        pts, area = intersection(a, b)
        shared = set(a) & set(b)
        assert area < 1e-9 and all(
            any(dist(p, q) < EPS for q in shared) or
            any(point_segment(p, x, y) < EPS for x, y in combinations(shared, 2))
            for p in pts
        ), (a, b, pts, area)

    results = {}
    for name in LOCKED:
        fixed = scene.objects[name]
        other = triangles(fixed)
        contacts = 0
        unexpected = []
        for a in ts:
            for b in other:
                pts, area = intersection(a, b)
                if pts:
                    contacts += 1
                bad = [p for p in pts if name != 'MouthFrame02' or
                       not any(point_segment(p, *edge) < EPS for edge in seam)]
                if bad or area > 1e-9:
                    unexpected.append((bad, area))
        # Probe both directions so fully enclosed parts cannot pass a surface-only check.
        fixed_vertices_inside = sum(inside_volume(p, ts) for p in points(fixed)
                                    if not (name == 'MouthFrame02' and
                                            any(point_segment(p, *edge) < EPS for edge in seam)))
        jaw_vertices_inside = sum(inside_volume(p, other) for p in points(jaw)
                                  if not (name == 'MouthFrame02' and
                                          any(point_segment(p, *edge) < EPS for edge in seam)))
        results[name] = {'triangle_contacts': contacts, 'unexpected_surface_contacts': len(unexpected),
                         'fixed_vertices_inside_chin': fixed_vertices_inside,
                         'chin_vertices_inside_fixed': jaw_vertices_inside}
        assert not (unexpected or fixed_vertices_inside or jaw_vertices_inside), (
            name, results[name], unexpected[:4])
    return results


def main():
    source_sha = sha(SOURCE)
    assert source_sha == json.loads((BASE / 'artifact-hashes.json').read_text())['sha256'][SOURCE.name]
    assert not OUT.exists(), 'Choose a fresh output directory'
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    scene = bpy.context.scene
    approved = snapshot()
    mouth = mouth_state(scene)
    jaw = scene.objects['ChinArmor03']
    old = points(jaw)
    wedge = scene.objects['RightWedgeArmor']
    anchor_ids = list(wedge['control_ids'])
    wedge_points = points(wedge)
    side_front = Vector(wedge_points[anchor_ids.index('S04R')])
    side_rear = Vector(wedge_points[anchor_ids.index('S03R')])

    # Approximate the supplied side image in the existing orthographic camera.
    # Use the unchanged mouth V as the origin. Depth comes from the two side-armor anchors.
    scale = 140
    m = Vector(old[0])
    def redline_point(key, x):
        px, py = REDLINE[key]
        return Vector((x, m.y + (px - REDLINE['M'][0]) / scale,
                       m.z - (py - REDLINE['M'][1]) / scale))

    def tucked_point(key):
        target = redline_point(key, 0)
        t = (target.y - side_front.y) / (side_rear.y - side_front.y)
        underside = side_front.lerp(side_rear, t)
        return Vector((underside.x - .035, target.y, min(target.z, underside.z - .035)))

    u = tucked_point('U')
    r = tucked_point('R')
    k = redline_point('K', .63)
    j = redline_point('J', 0)
    seam_right = Vector(old[5])
    vertices = [m, u, k, r, j, seam_right, mirror(u), mirror(k), mirror(r),
                mirror(seam_right), (0, .43, -1.63)]
    right_faces = [(0, 2, 1), (1, 2, 3), (0, 4, 2), (0, 1, 5)]
    reflected = (0, 6, 7, 8, 4, 9, 1, 2, 3, 5, 10)
    faces = right_faces + [tuple(reflected[i] for i in reversed(f)) for f in right_faces]
    boundary = {(i, j) for f in faces for i, j in zip(f, f[1:] + f[:1])}
    faces += [(i, 10, j) for i, j in sorted(boundary) if (j, i) not in boundary]

    mesh = bpy.data.meshes.new('ChinArmor04_RedlineFacets')
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(jaw.data.materials[0])
    mesh.update()
    jaw.data = mesh
    jaw.name = 'ChinArmor04'
    jaw['control_ids'] = ['M', 'UR', 'KR', 'RR', 'J', 'FrameR',
                          'UL', 'KL', 'RL', 'FrameL', 'Closure']
    jaw['reference_faces'] = 'A right/left: 0/4; V right/left: 1/5; lower triangles: 2/6'
    jaw['led_layout_only'] = 'M to UR and M to UL on mesh edges, endpoints only; no LED object'
    jaw['stage'] = 'prototype04 / review pending'
    jaw['mapping'] = 'docs/mouth-jaw-04-review.md'
    jaw['reference_priority'] = 'user annotated right-side prototype04 image'
    scene.name = 'MouthJaw04_REVIEW'
    scene.camera = scene.objects['MouthJaw02_front']
    bpy.context.view_layer.update()
    vs = points(jaw)
    edge_uses = {}
    geometry = [list(p.vertices) for p in mesh.polygons]
    for f in geometry:
        for a, b in zip(f, f[1:] + f[:1]):
            edge_uses.setdefault(tuple(sorted((a, b))), []).append((a, b))
    assert all(len(es) == 2 and es[0] == es[1][::-1] for es in edge_uses.values())
    assert len(vs) - len(edge_uses) + len(geometry) == 2
    face_set = {cyclic([vs[i] for i in f]) for f in geometry}
    assert all(cyclic([mirror(vs[i]) for i in reversed(f)]) in face_set for f in geometry)
    volume = sum(Vector(a).dot(Vector(b).cross(Vector(c))) / 6 for a, b, c in triangles(jaw))
    assert volume > 0
    a_area, v_area = (mesh.polygons[i].area for i in (0, 1))
    def side_area(face):
        a, b, c = (vs[i] for i in geometry[face])
        return abs((b[1]-a[1])*(c[2]-a[2]) - (c[1]-a[1])*(b[2]-a[2])) / 2
    assert a_area > v_area and side_area(0) > side_area(1)
    assert vs[4][1] > old[4][1] and vs[4][2] > old[4][2]
    crease = math.degrees(mesh.polygons[0].normal.angle(mesh.polygons[1].normal))
    assert crease > 5
    red_edges = sorted({tuple(sorted((a, b))) for i in (0, 1, 2, 4, 5, 6)
                        for a, b in zip(geometry[i], geometry[i][1:] + geometry[i][:1])})
    assert set(red_edges) <= edge_uses.keys()
    assert snapshot() == approved and mouth_state(scene) == mouth
    assert {obj.name for obj in scene.objects if obj.type == 'MESH'} == set(LOCKED) | {jaw.name}
    collisions = collision_audit(jaw, scene, [(vs[0], vs[5]), (vs[0], vs[9])])

    OUT.mkdir()
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
    bpy.ops.wm.open_mainfile(filepath=str(TARGET))
    scene = bpy.context.scene
    jaw = scene.objects['ChinArmor04']
    assert points(jaw) == vs and [list(p.vertices) for p in jaw.data.polygons] == geometry
    assert snapshot() == approved and mouth_state(scene) == mouth
    projections = {}
    for view in VIEWS:
        scene.camera = scene.objects['MouthJaw02_' + view]
        bpy.context.view_layer.update()
        uv = [world_to_camera_view(scene, scene.camera, Vector(p)) for p in vs]
        projections[view] = [[1000 * p.x, 1000 * (1 - p.y)] for p in uv]
        scene.render.filepath = str(OUT / (view + '.png'))
        bpy.ops.render.render(write_still=True)
    assert sha(SOURCE) == source_sha
    report = {
        'source_sha256': source_sha, 'prototype_sha256': sha(TARGET),
        'seven_approved_and_mouth_parts_identical': list(LOCKED),
        'bilateral_vertex_and_face_error': 0, 'closed_mesh_euler': 2, 'signed_volume': volume,
        'self_intersections': 0, 'interference': collisions,
        'allowed_contact': 'Original mouth-frame rear seam only',
        'area_A_V': [a_area, v_area], 'side_projected_area_A_V': [side_area(0), side_area(1)],
        'crease_A_V_degrees': crease, 'chin_tip_03': old[4], 'chin_tip_04': vs[4],
        'manual_reference_pixels': REDLINE, 'vertices': vs, 'faces': geometry,
        'all_edges': sorted(edge_uses), 'red_edges': red_edges, 'projections': projections,
        'led_layout_only_vertices': [0, 1, 6],
    }
    (OUT / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print('PASS: closed symmetric mesh, real creases, preserved parts and interference audit')


if __name__ == '__main__':
    main()

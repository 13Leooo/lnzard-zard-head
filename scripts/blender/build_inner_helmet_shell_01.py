"""Build a rounded, hollow shell on the approved mouth-jaw baseline."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_mouth_jaw_04 import mirror, points, triangles
from build_rear_shell_study_01 import CENTER, RADII, material_state
from mouth_collision_geometry import cyclic
from verify_approved_mouth_jaw import ROOT, sha, verify

OUT = ROOT / 'artifacts/inner-helmet-shell-01'
TARGET = OUT / 'zard-inner-helmet-shell-01.blend'
GEOMETRY = ROOT / 'outputs/inner-helmet-shell-01-geometry.json'
NAME = 'InnerHelmetShell01'
OUTER, INNER = 1.12, 1.071
RIM_LAT, SIDES, RINGS = -18, 64, 24


def make_shell(scene):
    vertices = []
    for size in (OUTER, INNER):
        for j in range(RINGS):
            phi = math.radians(RIM_LAT + (90 - RIM_LAT) * j / RINGS)
            for i in range(SIDES):
                theta = math.tau * i / SIDES
                direction = (math.sin(theta) * math.cos(phi),
                             math.cos(theta) * math.cos(phi), math.sin(phi))
                p = [c + size * r * q for c, r, q in zip(CENTER, RADII, direction)]
                # Store exact float counterparts on the mirror plane and on opposite sides.
                p[0] = 0 if i in (0, SIDES // 2) else p[0]
                if i > SIDES // 2:
                    p = mirror(vertices[-i + (SIDES - i)])
                vertices.append(tuple(p))
        vertices.append((0, CENTER[1], CENTER[2] + size * RADII[2]))
    layer = RINGS * SIDES + 1
    outer_faces = []
    for j in range(RINGS - 1):
        for i in range(SIDES):
            a, b = j * SIDES + i, j * SIDES + (i + 1) % SIDES
            outer_faces.append((a, a + SIDES, b + SIDES, b))
    last = (RINGS - 1) * SIDES
    outer_faces += [(last + i, layer - 1, last + (i + 1) % SIDES) for i in range(SIDES)]
    faces = outer_faces + [tuple(i + layer for i in reversed(f)) for f in outer_faces]
    faces += [(i, (i + 1) % SIDES, layer + (i + 1) % SIDES, layer + i) for i in range(SIDES)]
    mesh = bpy.data.meshes.new(NAME + '_HollowShell')
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    mesh.validate(verbose=False)
    mat = bpy.data.materials.new('HelmetShell01_MatteBlack')
    mat.diffuse_color = (.017, .019, .022, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = mat.diffuse_color
    shader.inputs['Roughness'].default_value = .81
    mesh.materials.append(mat)
    for f in list(mesh.polygons)[:-SIDES]:
        f.use_smooth = True
    obj = bpy.data.objects.new(NAME, mesh)
    scene.collection.objects.link(obj)
    obj['purpose'] = 'Appearance and clearance prototype; uncalibrated hollow surface'
    return obj


def tree(tris, transform=lambda p: Vector(p)):
    vs = [transform(p) for t in tris for p in t]
    return BVHTree.FromPolygons(vs, [(i, i + 1, i + 2) for i in range(0, len(vs), 3)],
                                all_triangles=True)


def shell_checks(shell):
    vs = points(shell)
    faces = [list(f.vertices) for f in shell.data.polygons]
    assert set(vs) == {mirror(v) for v in vs}
    cycles = {cyclic([vs[i] for i in f]) for f in faces}
    assert all(cyclic([mirror(vs[i]) for i in reversed(f)]) in cycles for f in faces)
    edges = {}
    for face in faces:
        for a, b in zip(face, face[1:] + face[:1]):
            edges.setdefault(tuple(sorted((a,b))), []).append((a,b))
    assert all(len(pair) == 2 and pair[0] == pair[1][::-1] for pair in edges.values())
    assert len(vs) - len(edges) + len(faces) == 2
    volume = sum(Vector(a).dot(Vector(b).cross(Vector(c))) for a,b,c in triangles(shell))/6
    assert volume > 0
    return {'mirror_error': 0, 'manifold_edges': len(edges), 'shell_material_volume': volume,
            'neck_opening_inner_xy': [2*k*INNER*math.cos(math.radians(RIM_LAT)) for k in RADII[:2]],
            'neck_inner_edge_z': CENTER[2] + INNER*RADII[2]*math.sin(math.radians(RIM_LAT)),
            'vertices': len(vs), 'faces': len(faces)}


def check_clearance(meshes):
    scale = Matrix.Diagonal(Vector(tuple(1/r for r in RADII)))
    c = Vector(CENTER)
    shell = meshes[NAME]
    hull_radius = max((scale @ (Vector(p) - c)).length for t in shell for p in t)
    nominal = {name: tree(ts, lambda p: scale @ (Vector(p) - c)).find_nearest(Vector((0,0,0)))[3]
               for name, ts in meshes.items()}
    # Norm is convex on a triangle, so all shell surfaces lie inside hull_radius.
    # The nearest point of each approved triangle is strictly outside that radius.
    assert nominal[NAME] > 1 and min(v for n,v in nominal.items() if n != NAME) > hull_radius
    cache = {}

    def pose(y, z, degrees):
        if degrees not in cache:
            transform = scale @ Matrix.Rotation(-math.radians(degrees), 3, 'X')
            cache[degrees] = transform, {
                name: tree(ts, lambda p: transform @ Vector(p)) for name, ts in meshes.items()}
        transform, trees = cache[degrees]
        center = transform @ Vector((0,y,z))
        return {name: t.find_nearest(center)[3] for name,t in trees.items()}

    def route(waypoints):
        worst = {name: math.inf for name in meshes}
        lower = worst.copy()
        for a,b in zip(waypoints,waypoints[1:]):
            dp = math.dist(a[:2],b[:2])
            angle = math.radians(abs(a[2]-b[2]))
            samples = max(1, math.ceil(dp/.02), math.ceil(math.degrees(angle)/2))
            # For clearance near 1, estimate the Hausdorff motion of the physical
            # ellipsoid and map it into the normalized coordinates of the sample.
            decrement = (dp + max(RADII)*angle)/(2*samples*min(RADII))
            for i in range(samples+1):
                y,z,pitch=(round(x+(q-x)*i/samples,8) for x,q in zip(a,b))
                for name,value in pose(y,z,pitch).items():
                    worst[name] = min(worst[name],value)
                    lower[name] = min(lower[name],value-decrement)
        return {'center_y_z_pitch_degrees': waypoints, 'minimum_sampled_radius': worst,
                'lower_bound_for_clearance_above_one': lower,
                'certified_clear_shell_only': lower[NAME] > 1,
                'certified_clear_assembled': min(lower.values()) > 1}

    routes = {
        'straight': route([(.96,-3.6,0),(.96,-.18,0)]),
        'rear_offset_pitch_plus': route([(1.23,-3.6,0),(1.23,-3.6,28),
                                         (1.23,-.9,28),(.96,-.18,0)]),
        'rear_offset_pitch_minus': route([(1.23,-3.6,0),(1.23,-3.6,-28),
                                          (1.23,-.9,-28),(.96,-.18,0)]),
    }
    return {'head_center': CENTER, 'head_radii': RADII, 'seated_min_normalized_radius': nominal,
            'shell_enclosing_normalized_radius': hull_radius,
            'approved_armour_intersections': 0, 'insertion_routes': routes}


def landmarks(scene, shell):
    shell_tree = tree(triangles(shell))
    results = []
    for name, key in [('CentralArmor','BandC'), ('RightWedgeArmor','F03R'),
                      ('LeftWedgeArmor','F03L'), ('ChinArmor04',None)]:
        obj = scene.objects[name]
        positions = dict(zip(obj['control_ids'], points(obj)))
        if key is None:
            key = min(positions, key=lambda k: shell_tree.find_nearest(Vector(positions[k]))[3])
        p = positions[key]
        q, _, _, gap = shell_tree.find_nearest(Vector(p))
        results.append({'armor_part': name, 'armor_control': key, 'armor_xyz': p,
                        'nearest_shell_xyz': list(q), 'gap_scene_units': gap})
    return results


def main():
    assert not OUT.exists()
    baseline = verify()
    scene = bpy.context.scene
    fixed = [o for o in scene.objects if o.type == 'MESH']
    assert len(fixed) == 10
    materials = material_state(fixed)
    preserved = {}
    for rel in ('crown-cover-01/zard-crown-cover-prototype-01.blend',
                'rear-shell-study-01/zard-rear-shell-study-01.blend'):
        p = ROOT / 'artifacts' / rel
        expected = json.loads(p.with_name('artifact-hashes.json').read_text())['sha256'][p.name]
        assert sha(p) == expected
        preserved[rel] = expected
    shell = make_shell(scene)
    bpy.context.view_layer.update()
    topology = shell_checks(shell)
    meshes = {o.name: triangles(o) for o in fixed + [shell]}
    report = {'topology': topology, 'clearance': check_clearance(meshes),
              'candidate_contact_landmarks_no_fasteners': landmarks(scene, shell),
              'excluded_original_sha256': preserved}
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, location=CENTER)
    guide = bpy.context.object
    guide.name = 'HeadEnvelope_Provisional'
    guide.scale = RADII
    guide.display_type = 'WIRE'
    guide.hide_render = True
    scene.name = 'InnerHelmetShell01_REVIEW'
    scene.camera = scene.objects['MouthJaw02_front']
    OUT.mkdir()
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
    report['protection'] = verify(TARGET)
    assert baseline['approved_face_and_eye_parts'] == report['protection']['approved_face_and_eye_parts']
    scene = bpy.context.scene
    assert material_state([scene.objects[n] for n in materials]) == materials
    assert len([o for o in scene.objects if o.type == 'MESH']) == 12
    assert shell_checks(scene.objects[NAME]) == topology
    report['approved_materials_unchanged'] = True
    (OUT/'validation.json').write_text(json.dumps(report, indent=2)+'\n')
    GEOMETRY.parent.mkdir(exist_ok=True)
    GEOMETRY.write_text(json.dumps(meshes)+'\n')


if __name__ == '__main__':
    main()

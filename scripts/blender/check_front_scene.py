"""Integration assertions for a loaded Phase 2 blend; fails with --python-exit-code 1."""
import sys
from pathlib import Path
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).resolve().parent))
from front_geometry import load

data = load()
scene = bpy.context.scene
assert scene.camera.data.type == 'ORTHO'
assert (scene.render.resolution_x,scene.render.resolution_y) == tuple(data['image_size'])
assert len([o for o in scene.objects if o.name.startswith('EyeGuide_')]) == 2
assert len([o for o in scene.objects if o.name.startswith('SpikeGuide_')]) == 6
assert not bpy.data.images, 'Reference must not be used as a texture stand-in'
mesh_objects = [o for o in scene.objects if o.type == 'MESH']
assert len(mesh_objects) == 16
assert max(v.co.y for o in mesh_objects for v in o.data.vertices)-min(v.co.y for o in mesh_objects for v in o.data.vertices) > .1
checked = 0
for obj in mesh_objects:
    if 'landmark_ids' not in obj: continue
    for vertex,name in zip(obj.data.vertices,obj['landmark_ids'].split(',')):
        projected = world_to_camera_view(scene,scene.camera,obj.matrix_world @ vertex.co)
        expected = data['coordinates'][name]
        observed = [projected.x*data['image_size'][0],(1-projected.y)*data['image_size'][1]]
        assert max(abs(a-b) for a,b in zip(observed,expected)) < .1, (name,observed,expected)
        checked += 1
print('PASS: stored mesh projection, %d vertex observations; 2 eye guides; 6 spike guides; nonzero depth; no image texture' % checked)

# Validate stored world-space geometry, independent of the generation functions.
# Mesh face connectivity and curve segments must also have reflected counterparts.
import json
from collections import Counter

TOL = 1e-7

def reflect(p):
    return (-p[0],p[1],p[2])

def key(p):
    return tuple(round(float(x),7) for x in p)

def geometry_report():
    points, faces, segments = [], [], []
    for obj in scene.objects:
        if obj.type == 'MESH':
            vertices = [tuple(obj.matrix_world @ v.co) for v in obj.data.vertices]
            points.extend(vertices)
            faces.extend([vertices[i] for i in face.vertices] for face in obj.data.polygons)
        elif obj.type == 'CURVE':
            for spline in obj.data.splines:
                vertices = [tuple(obj.matrix_world @ Vector(p.co[:3])) for p in spline.points]
                points.extend(vertices)
                segments.extend(zip(vertices,vertices[1:]))
                if spline.use_cyclic_u:
                    segments.append((vertices[-1],vertices[0]))
    errors = [min(sum((a-b)**2 for a,b in zip(reflect(p),q))**.5 for q in points) for p in points]
    assert max(errors) <= TOL, ('Asymmetric world geometry',max(errors))
    for label, items in [('faces',faces),('curve_segments',segments)]:
        actual = Counter(tuple(sorted(key(p) for p in item)) for item in items)
        mirrored = Counter(tuple(sorted(key(reflect(p)) for p in item)) for item in items)
        assert actual == mirrored, 'Asymmetric '+label
    for obj in mesh_objects:
        if 'landmark_ids' in obj:
            for v,name in zip(obj.data.vertices,obj['landmark_ids'].split(',')):
                if not name.endswith(('_left','_right')):
                    assert (obj.matrix_world @ v.co).x == 0, name
    return dict(axis_world_x=0, tolerance_world_units=TOL,
                max_reflection_error_world_units=max(errors),
                points_checked=len(points), mesh_faces=len(faces), curve_segments=len(segments),
                eyes=2, spikes_left=3, spikes_right=3,
                scope='Stored world-space mesh vertices/faces and curve control points/segments; not image similarity or manufacturing validation')

report = geometry_report()
# Negative control: the checker must detect a real asymmetric edit after reload.
target = bpy.data.objects['EyePlaceholder_image-right'].data.vertices[0]
before = target.co.copy()
target.co.x += .001
try:
    try:
        geometry_report()
    except AssertionError:
        report['asymmetric_edit_negative_control'] = 'detected'
    else:
        raise RuntimeError('Symmetry checker accepted an asymmetric edit')
finally:
    target.co = before
geometry_report()
Path(bpy.data.filepath).with_name('symmetry-check.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS: symmetry',json.dumps(report))

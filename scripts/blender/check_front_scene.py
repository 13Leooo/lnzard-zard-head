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

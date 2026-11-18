"""Render five views of the saved design study without resaving the scene."""
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_rear_shell_study_01 import OUT, TARGET
from verify_approved_mouth_jaw import sha

checksum = sha(TARGET)
bpy.ops.wm.open_mainfile(filepath=str(TARGET))
scene = bpy.context.scene
front = scene.objects['MouthJaw02_front']
for name, location, rotation in (
    ('top', (0, .78, 10), (0, 0, 0)),
    ('rear', (0, 10, -.50), (1.5707963267948966, 0, 3.141592653589793)),
):
    camera = front.copy()
    camera.data = front.data.copy()
    camera.name = 'Study_' + name
    scene.collection.objects.link(camera)
    camera.location = location
    camera.rotation_euler = rotation
scene.render.resolution_x = scene.render.resolution_y = 720
scene.cycles.samples = 16
for name in ('front', 'right', 'oblique-right', 'top', 'rear'):
    image = OUT / (name + '.png')
    assert not image.exists()
    scene.camera = scene.objects[('Study_' if name in ('top', 'rear') else 'MouthJaw02_') + name]
    scene.render.filepath = str(image)
    bpy.ops.render.render(write_still=True)
assert sha(TARGET) == checksum

"""Render the saved appearance prototype and isolated/exploded layer views."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_three_layer_helmet_02 import DOME, RING, OUT, TARGET
from verify_approved_mouth_jaw import sha

checksum = sha(TARGET)
bpy.ops.wm.open_mainfile(filepath=str(TARGET))
scene = bpy.context.scene
front = scene.objects['MouthJaw02_front']
for name, location, rotation in (
    ('top', (0,.7,10), (0,0,0)),
    ('rear', (0,10,-.5), (math.pi/2,0,math.pi)),
    ('dome-only', (4,7,-2.3), None),
    ('ring-only', (2,-6,4), None),
    ('exploded', (2,-11,5), None),
):
    camera = front.copy()
    camera.data = front.data.copy()
    camera.name = 'Review_' + name
    scene.collection.objects.link(camera)
    camera.location = location
    camera.rotation_euler = rotation or (Vector((0,.96,.10)) - camera.location).to_track_quat('-Z','Y').to_euler()
    if name == 'dome-only':
        camera.data.ortho_scale = 3.35
    if name == 'ring-only':
        camera.data.ortho_scale = 2.8
    if name == 'exploded':
        camera.data.ortho_scale = 10.3

# Keep lighting changes confined to render-time copies of the scene.
for name, loc, energy in [('Rear softbox',(1.5,4,4),350),('Rim softbox',(-3,2,2),240)]:
    light = bpy.data.lights.new(name, 'AREA')
    light.energy = energy
    light.shape = 'DISK'
    light.size = 4
    obj = bpy.data.objects.new(name, light)
    scene.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (Vector((0,.8,.15))-obj.location).to_track_quat('-Z','Y').to_euler()
scene.render.resolution_x = scene.render.resolution_y = 720
scene.render.film_transparent = True
scene.render.image_settings.color_mode = 'RGBA'
scene.cycles.samples = 16
views = ('front','right','oblique-right','rear','top','dome-only','ring-only','exploded')
selected = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else views
assert set(selected) <= set(views)
for view in selected:
    isolated = {'dome-only': DOME, 'ring-only': RING}.get(view)
    for obj in scene.objects:
        if obj.type != 'MESH':
            continue
        obj.hide_render = (obj.name == 'HeadEnvelope_Provisional' or
                           (isolated is not None and obj.name != isolated))
        if view == 'exploded':
            obj.location.x += 0 if obj.name == DOME else 3.15 if obj.name == RING else -3.15
    scene.camera = scene.objects[('MouthJaw02_' if view in ('front','right','oblique-right') else 'Review_') + view]
    destination = OUT / (view+'.png')
    assert not destination.exists()
    scene.render.filepath = str(destination)
    bpy.ops.render.render(write_still=True)
assert sha(TARGET) == checksum

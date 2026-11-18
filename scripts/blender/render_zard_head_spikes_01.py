"""Render the saved spike prototype and its isolated parts."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_zard_head_spikes_01 import OUT, TARGET
from verify_approved_mouth_jaw import sha

checksum = sha(TARGET)
bpy.ops.wm.open_mainfile(filepath=str(TARGET))
scene = bpy.context.scene
front = scene.objects['MouthJaw02_front']
for name, location, rotation in (
    ('left', (-10,.7,-.5), (math.pi/2,0,-math.pi/2)),
    ('rear', (0,10,-.5), (math.pi/2,0,math.pi)),
    ('spikes-only', (5,-9,3), None),
):
    camera = front.copy()
    camera.data = front.data.copy()
    camera.name = 'Review_' + name
    scene.collection.objects.link(camera)
    camera.location = location
    camera.rotation_euler = rotation or (Vector((0,.96,.10)) - camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.ortho_scale = 5.5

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
for view in ('front','right','left','rear','oblique-right','spikes-only'):
    for obj in scene.objects:
        if obj.type == 'MESH':
            obj.hide_render = (obj.name == 'HeadEnvelope_Provisional' or
                               (view == 'spikes-only' and not obj.name.startswith('Spike')))
    source = ('MouthJaw02_' if view in ('front','right','oblique-right') else 'Review_') + view
    camera = scene.objects[source].copy()
    camera.data = camera.data.copy()
    scene.collection.objects.link(camera)
    camera.data.ortho_scale = 5.5
    scene.camera = camera
    destination = OUT/(view+'.png')
    assert not destination.exists()
    scene.render.filepath = str(destination)
    bpy.ops.render.render(write_still=True)
assert sha(TARGET) == checksum

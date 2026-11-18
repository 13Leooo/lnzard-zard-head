"""Render both panel states and matched, unlit views of prototype 06."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_zard_head_spikes_07 import EMISSION_CONTROL, OUT, SOURCE06, TARGET
from verify_approved_mouth_jaw import sha

baseline = '--' in sys.argv and sys.argv[sys.argv.index('--')+1:] == ['baseline']
model = SOURCE06 if baseline else TARGET
original = sha(model)
bpy.ops.wm.open_mainfile(filepath=str(model))
scene = bpy.context.scene
front = scene.objects['MouthJaw02_front']
cameras = {'front':front, 'right':scene.objects['MouthJaw02_right'],
           'oblique':scene.objects['MouthJaw02_oblique-right']}
for name, location, rotation in (
    ('left',(-10,.7,-.5),(math.pi/2,0,-math.pi/2)),
    ('rear',(0,10,-.5),(math.pi/2,0,math.pi)),
    ('close',(10,1.20,.56),(math.pi/2,0,math.pi/2)),
):
    camera = front.copy()
    camera.data = front.data.copy()
    camera.name = 'PanelReview_'+name
    scene.collection.objects.link(camera)
    camera.location = location
    camera.rotation_euler = rotation
    cameras[name] = camera
for camera in cameras.values():
    camera.data.ortho_scale=2.7 if camera==cameras["close"] else 5.5

for name,loc,energy in [('Rear softbox',(1.5,4,4),350),('Rim softbox',(-3,2,2),240)]:
    light=bpy.data.lights.new(name,'AREA')
    light.energy=energy
    light.shape='DISK'
    light.size=4
    obj=bpy.data.objects.new(name,light)
    scene.collection.objects.link(obj)
    obj.location=loc
    obj.rotation_euler=(Vector((0,.8,.15))-obj.location).to_track_quat('-Z','Y').to_euler()
scene.render.resolution_x=scene.render.resolution_y=720
scene.render.film_transparent=True
scene.render.image_settings.color_mode='RGBA'
scene.cycles.samples=16

views=[('06-'+key,key) for key in ('front','right','oblique','close')] if baseline else [
    ('off-front','front'),('off-right','right'),('off-left','left'),('off-rear','rear'),
    ('off-oblique','oblique'),('connections','close'),('on-dark','oblique')]
metadata={}
for name,key in views:
    isolated=name.startswith('panel')
    for obj in scene.objects:
        if obj.type=='MESH':
            obj.hide_render = (obj.name=='HeadEnvelope_Provisional' or
                               (isolated and not obj.name.startswith('Panel')))
    if not baseline:
        scene[EMISSION_CONTROL]=float(name.startswith('on'))
        scene.update_tag()
        scene.frame_set(scene.frame_current)
        mat=bpy.data.materials['TrianglePanel03_SatinDiffuser']
        evaluated=mat.evaluated_get(bpy.context.evaluated_depsgraph_get())
        node=next(n for n in evaluated.node_tree.nodes if n.type=='MIX_SHADER')
        assert node.inputs[0].default_value==scene[EMISSION_CONTROL]
    if name=='on-dark':
        for obj in scene.objects:
            if obj.type=='LIGHT':
                obj.data.energy*=.18
        scene.render.film_transparent=False
        scene.use_nodes=True
        composer=scene.node_tree
        composer.nodes.clear()
        layer=composer.nodes.new('CompositorNodeRLayers')
        glow=composer.nodes.new('CompositorNodeGlare')
        glow.glare_type='FOG_GLOW'
        glow.quality='HIGH'
        output=composer.nodes.new('CompositorNodeComposite')
        composer.links.new(layer.outputs['Image'],glow.inputs['Image'])
        composer.links.new(glow.outputs['Image'],output.inputs['Image'])
    scene.camera=cameras[key]
    bpy.context.view_layer.update()
    metadata[key]={'camera_matrix':[list(row) for row in scene.camera.matrix_world],
                   'ortho_scale':scene.camera.data.ortho_scale,
                   'resolution':[scene.render.resolution_x,scene.render.resolution_y],
                   'resolution_percent':scene.render.resolution_percentage,
                   'camera_shift':[scene.camera.data.shift_x,scene.camera.data.shift_y]}
    destination=OUT/(name+'.png')
    assert not destination.exists()
    scene.render.filepath=str(destination)
    bpy.ops.render.render(write_still=True)
assert sha(model)==original
(OUT/('cameras-06.json' if baseline else 'cameras-07.json')).write_text(
    json.dumps(metadata,indent=2)+'\n')

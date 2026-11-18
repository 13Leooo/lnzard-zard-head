"""Render the static reviews or a low-resolution copy of the animated timeline."""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_zard_head_tail_02 import OUT, TARGET
from verify_approved_mouth_jaw import ROOT, sha

mode=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
animated=mode==['motion']
initial=sha(TARGET)
bpy.ops.wm.open_mainfile(filepath=str(TARGET))
scene=bpy.context.scene
camera_data=bpy.data.cameras.new('Tail review camera')
camera_data.type='ORTHO'
camera=bpy.data.objects.new('Tail review camera',camera_data)
scene.collection.objects.link(camera)
scene.camera=camera


def view(loc,look,scale):
    target=Vector(look)
    camera.location=target+Vector(loc)
    camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
    camera_data.ortho_scale=scale


for name,loc,energy,spread in [
    ('Tail warm key',(2.5,5.7,3.4),690,5.0),
    ('Tail cool fill',(-4,3.7,-.4),475,5.5),
    ('Tail top light',(1,-3,4),420,4.5)]:
    light=bpy.data.lights.new(name,'AREA')
    light.energy=energy
    light.shape='DISK'
    light.size=spread
    obj=bpy.data.objects.new(name,light)
    scene.collection.objects.link(obj)
    obj.location=loc
    obj.rotation_euler=(Vector((0,1.5,-1.2))-obj.location).to_track_quat('-Z','Y').to_euler()
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGBA'
scene.render.resolution_percentage=100
scene.cycles.use_denoising=False
scene.cycles.samples=5 if animated else 28


def visibility(human=False, isolated=False):
    for obj in scene.objects:
        if obj.type!='MESH':
            continue
        obj.hide_render=(obj.name=='HeadEnvelope_Provisional' or
                         (obj.name.startswith('TailReview_') and not human) or
                         (isolated and not obj.name.startswith('Tail02_')))


def render(path):
    assert not path.exists(),path
    scene.render.filepath=str(path)
    bpy.ops.render.render(write_still=True)


if animated:
    temp=ROOT/'outputs/tail-02-motion-frames'
    temp.mkdir(parents=True,exist_ok=True)
    scene.render.resolution_x=scene.render.resolution_y=432
    scene.render.film_transparent=False
    scene.world=bpy.data.worlds.new('Slate animation background')
    scene.world.use_nodes=True
    background=scene.world.node_tree.nodes.get('Background')
    background.inputs['Color'].default_value=(.105,.135,.165,1)
    background.inputs['Strength'].default_value=.65
    visibility(human=True)
    view((4,10,2.3),(0,1,-1.56),6.9)
    for frame in range(scene.frame_start,scene.frame_end+1):
        scene.frame_set(frame)
        path=temp/f'{frame:04d}.png'
        if not path.exists():
            render(path)
else:
    scene.render.resolution_x=scene.render.resolution_y=840
    scene.render.film_transparent=True
    scene.frame_set(1)
    for name,loc,look,scale,human,isolated in [
        ('front',(0,-10,0),(0,.9,-1.06),6.1,False,False),
        ('right',(10,0,0),(0,1.0,-1.10),6.1,False,False),
        ('left',(-10,0,0),(0,1.0,-1.10),6.1,False,False),
        ('rear',(0,10,0),(0,.9,-1.06),6.1,False,False),
        ('oblique',(10,-10,2.3),(0,1.1,-1.08),6.1,False,False),
        ('connection',(7,10,3),(0,1.93,.48),2.5,False,False),
        ('tail-only',(10,1,-1),(0,2.33,-1.51),5.0,False,True),
        ('segment-detail',(10,2,1),(0,2.65,-.9),2.7,False,True),
        ('fin-detail',(7,8,2),(0,2.48,-.43),2.6,False,True),
        ('worn-rear',(0,10,0),(0,1.0,-1.42),6.8,True,False),
        ('worn-side',(10,0,0),(0,1.0,-1.42),6.8,True,False),
    ]:
        visibility(human,isolated)
        view(loc,look,scale)
        render(OUT/(name+'.png'))

assert sha(TARGET)==initial

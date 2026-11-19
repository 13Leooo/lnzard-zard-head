"""Orthographic Workbench comparison. Render PNGs to the supplied directory."""
import importlib.util
from pathlib import Path
import sys

import bpy
from mathutils import Vector

SHARED=Path(__file__).with_name('compare.py')
spec=importlib.util.spec_from_file_location('stage',SHARED)
stage=importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)
dest=Path(sys.argv[sys.argv.index('--')+1])
dest.mkdir(parents=True,exist_ok=True)
for key,name in stage.LABELS.items():
    scene=bpy.data.scenes[name]
    bpy.context.window.scene=scene
    scene.frame_set(1)
    approved=set(stage.app.physical_objects(scene).values())
    for o in scene.objects:
        if o.type=='MESH':
            o.hide_render=o not in approved
    cam=bpy.data.cameras.new('Scale comparison orthographic')
    camera=bpy.data.objects.new('Scale comparison orthographic',cam)
    scene.collection.objects.link(camera)
    scene.camera=camera
    cam.type='ORTHO'
    cam.ortho_scale=7.7
    scene.render.engine='BLENDER_WORKBENCH'
    scene.render.resolution_x=620
    scene.render.resolution_y=680
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.film_transparent=False
    shading=scene.display.shading
    shading.light='STUDIO'
    shading.studiolight_rotate_z=0
    shading.color_type='MATERIAL'
    shading.show_shadows=True
    shading.show_cavity=True
    shading.background_type='WORLD'
    scene.world.color=(.16,.18,.21)
    center=Vector((0,.95,-1.50))
    for label,v in (('front',(0,-12,0)),('side',(12,0,0)),('rear',(0,12,0))):
        camera.location=center+Vector(v)
        camera.rotation_euler=(-Vector(v)).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=str(dest/f'{label}-{key}.png')
        bpy.ops.render.render(write_still=True)

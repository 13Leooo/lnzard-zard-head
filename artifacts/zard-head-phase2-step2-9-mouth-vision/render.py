"""Render isolated comparison views without modifying the saved scenes."""
from pathlib import Path
import os
import runpy

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
study = runpy.run_path(str(HERE / 'compare.py'))
app = study['app']
out = Path(os.environ['ZARD_RENDER_DIR'])
out.mkdir(parents=True, exist_ok=True)


def camera(scene, name, location, target, width=None, lens=45):
    data = bpy.data.cameras.new(name)
    cam = bpy.data.objects.new(name,data)
    scene.collection.objects.link(cam)
    cam.location = location
    cam.rotation_euler = (Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
    if width:
        data.type = 'ORTHO'
        data.ortho_scale = width
    data.lens = lens
    data.clip_start = .035
    scene.camera = cam


def light(scene,name,location,target,energy,color,size):
    data = bpy.data.lights.new(name,'AREA')
    data.energy, data.color, data.shape, data.size = energy,color,'DISK',size
    obj = bpy.data.objects.new(name,data)
    scene.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    return obj


for key in 'ABC':
    scene = next(s for s in bpy.data.scenes if s.name.startswith('STEP 2.9 | '+key))
    bpy.context.window.scene = scene
    physical = app.physical_objects(scene)
    for obj in scene.objects:
        obj.hide_render = obj not in physical.values()
    scene.frame_set(1)
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = 4
    scene.render.resolution_x = 720
    scene.render.resolution_y = 630
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.world = bpy.data.worlds.new('Comparison environment')
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (.11,.13,.18,1)
    bg.inputs['Strength'].default_value = .20
    scene.view_settings.view_transform = 'AgX'
    light(scene,'Cool stage key',(-3,-5,3),(0,0,-.6),650,(.54,.73,1),4)
    light(scene,'Warm stage fill',(4,-3,1),(0,0,-.6),400,(1,.42,.2),3)
    light(scene,'Soft top',(0,2,4),(0,0,0),520,(.84,.9,1),3)
    rear = light(scene,'Hypothetical interior spill',(0,1.0,-1.26),(0,-1,-1.45),30,(1,.73,.54),.6)
    rear.hide_render = True
    # Neutral diffuse witness behind the insert indicates spill exposure, with
    # no photometric or facial-recognition assumptions.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,location=(0,-.34,-1.51))
    witness = bpy.context.object
    witness.name = 'Render-only visibility witness'
    witness.scale = (.29,.055,.26)
    witness.hide_render = True
    mat = bpy.data.materials.new('Witness')
    mat.diffuse_color = (.5,.38,.28,1)
    witness.data.materials.append(mat)
    views = {
        'front':((0,-9,-1.29),(0,0,-1.29),7.25,45),
        'side':((9,1.25,-1.29),(0,1.25,-1.29),7.25,45),
        'inside':((0,-.03,-1.48),(0,-1.23,-1.54),None,20),
        'detail':((0,-3.3,-1.53),(0,-1.06,-1.51),1.0,45),
        'spill':((0,-3.3,-1.53),(0,-1.06,-1.51),1.0,45),
    }
    for name,(location,target,width,lens) in views.items():
        if name not in os.environ.get('ZARD_RENDER_VIEW',name).split(','):
            continue
        rear.hide_render = witness.hide_render = name != 'spill'
        camera(scene,name,location,target,width,lens)
        scene.render.filepath = str(out/f'{key}-{name}.png')
        bpy.ops.render.render(write_still=True)

"""Build an uncalibrated front relief from reviewed 2D landmarks, no reference texture."""
import argparse
import json
import sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
from front_geometry import load, xyz, eye_points, ROOT

parser = argparse.ArgumentParser()
parser.add_argument('--output-dir', type=Path, default=ROOT / 'outputs/phase2')
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
out = args.output_dir.resolve()
if not out.is_relative_to(ROOT / 'outputs'):
    raise ValueError('Use a directory inside outputs/')
if out.exists() and any(out.iterdir()):
    raise ValueError('Use an empty output directory to preserve previous results')
out.mkdir(parents=True, exist_ok=True)
data = load()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene['phase'] = 'Phase 2: front relief, not a wearable or manufacturing model'
scene['depth_status'] = data['depth_hypotheses']['note']
scene['source_sha256'] = data['sha256']
scene.unit_settings.system = 'NONE'


def material(name, color):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    emission = nodes.new('ShaderNodeEmission')
    emission.inputs['Color'].default_value = (*color, 1)
    emission.inputs['Strength'].default_value = 1
    output = nodes.new('ShaderNodeOutputMaterial')
    mat.node_tree.links.new(emission.outputs[0], output.inputs['Surface'])
    return mat


red = material('Flat review red (not final finish)', (0.29, 0.025, 0.035))
red_light = material('Flat review light red', (0.48, 0.055, 0.065))
red_dark = material('Flat review dark red', (0.17, 0.012, 0.018))
black = material('Mouth placeholder', (0.012, 0.012, 0.016))
line = material('Structural edge ink', (0.045, 0.012, 0.016))
eye_mat = material('Eye guide ink - not LED', (0.12, 0.65, 0.8))
spike_mat = material('Spike guide ink - not LED', (0.9, 0.42, 0.12))


def mesh(name, points, faces, mat):
    geometry = bpy.data.meshes.new(name)
    geometry.from_pydata(points, [], faces)
    geometry.update()
    obj = bpy.data.objects.new(name, geometry)
    scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def stroke(name, points, mat, closed=False, radius=0.0012):
    curve = bpy.data.curves.new(name, 'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth = radius
    curve.bevel_resolution = 2
    spline = curve.splines.new('POLY')
    spline.points.add(len(points) - 1)
    for item, point in zip(spline.points, points):
        item.co = (*point, 1)
    spline.use_cyclic_u = closed
    obj = bpy.data.objects.new(name, curve)
    scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


coords = data['coordinates']
depths = data['depth_hypotheses']

def depth(name):
    if name == 'nose': return depths['nose']
    if name == 'v_tip': return depths['v_tip']
    if name in ('brow_center', 'cheek_center', 'mouth_center', 'top_center'): return depths['center']
    if name.startswith('brow') or name.startswith('cheek'): return depths['brow']
    if name.startswith('jaw'): return depths['jaw']
    return depths['outer']


def vertex(name, offset=0):
    return xyz(coords[name], depth(name) + offset)


panels = [
    ('ForeheadLeftUpper', ['top_left','top_center','brow_center','brow_left'], red),
    ('ForeheadRightUpper', ['top_center','top_right','brow_right','brow_center'], red_dark),
    ('ForeheadLeftLower', ['brow_left','brow_center','cheek_center','cheek_left'], red_light),
    ('ForeheadRightLower', ['brow_center','brow_right','cheek_right','cheek_center'], red),
    ('NoseLeft', ['cheek_left','cheek_center','nose'], red_light),
    ('NoseRight', ['cheek_center','cheek_right','nose'], red_dark),
    ('CheekLeft', ['top_left','brow_left','cheek_left','nose','mouth_center','mouth_left','temple_left'], red_dark),
    ('CheekRight', ['top_right','temple_right','mouth_right','mouth_center','nose','cheek_right','brow_right'], red),
    ('MouthLeftPlaceholder', ['jaw_left','mouth_center','v_tip'], black),
    ('MouthRightPlaceholder', ['mouth_center','jaw_right','v_tip'], black),
    ('MouthLeftSeam', ['mouth_left','mouth_center','jaw_left'], red_dark),
    ('MouthRightSeam', ['mouth_center','mouth_right','jaw_right'], red_dark),
    ('JawLeft', ['jaw_left','v_tip','chin_left','lower_left'], red_dark),
    ('JawRight', ['v_tip','jaw_right','lower_right','chin_right'], red_dark),
]
for name, names, mat in panels:
    obj = mesh(name, [vertex(n) for n in names], [list(range(len(names)))], mat)
    obj['status'] = 'Projected front surface; depth hypothetical; no thickness'
    obj['landmark_ids'] = ','.join(names)
for i, names in enumerate(data['ridges']):
    stroke('Ridge_%02d' % i, [vertex(n, .002) for n in names], line)
stroke('OuterContour', [vertex(n, .002) for n in data['outline']], line, True)
for eye in data['eyes']:
    points = eye_points(eye)
    mesh('EyePlaceholder_' + eye['id'], [xyz(p, depths['guides']-.002) for p in points], [list(range(len(points)))], black)
    stroke('EyeGuide_' + eye['id'], [xyz(p, depths['guides']) for p in points], eye_mat, True)
    cx, cy = eye['center']
    for axis, offsets in [('H', [(-8,0),(8,0)]), ('V', [(0,-8),(0,8)])]:
        stroke('EyeCenter_' + eye['id'] + axis, [xyz((cx+dx,cy+dy), depths['guides']) for dx,dy in offsets], eye_mat, radius=.0008)
for spike in data['spikes']:
    obj = stroke('SpikeGuide_' + spike['id'], [xyz(p, depths['guides']) for p in spike['polygon']], spike_mat, True)
    obj['status'] = 'Outline guide only; no solid spike geometry'

camera_data = bpy.data.cameras.new('FrontOrthographic_UNCALIBRATED')
camera = bpy.data.objects.new('FrontOrthographic_UNCALIBRATED', camera_data)
scene.collection.objects.link(camera)
w, h = data['image_size']
center = Vector(xyz((w/2, h/2)))
camera.location = (center.x, -5, center.z)
camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()
camera_data.type = 'ORTHO'
camera_data.ortho_scale = h / 1000
scene.camera = camera
scene.render.engine = 'CYCLES'
scene.cycles.samples = 8
scene.cycles.use_denoising = False
scene.render.resolution_x, scene.render.resolution_y = w, h
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.filepath = '//front-render.png'
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
scene.view_settings.exposure = 0
scene.view_settings.gamma = 1
bpy.ops.wm.save_as_mainfile(filepath=str(out / 'zard-front-initial.blend'))
bpy.ops.render.render(write_still=True)

# Check actual Blender camera projection, independent of the coordinate conversion.
from bpy_extras.object_utils import world_to_camera_view
errors = {}
for name, pixel in coords.items():
    projected = world_to_camera_view(scene, camera, Vector(vertex(name)))
    observed = [projected.x*w, (1-projected.y)*h]
    errors[name] = {'target_px':pixel, 'projected_px':observed,
                    'error_px':sum((a-b)**2 for a,b in zip(pixel,observed))**.5}
if max(row['error_px'] for row in errors.values()) > .1:
    raise RuntimeError('Camera projection differs from annotated image coordinates')
(out / 'projection-check.json').write_text(json.dumps({
    'source_sha256': data['sha256'], 'blender': bpy.app.version_string,
    'scope': 'Camera-to-annotation consistency only, not source shape accuracy',
    'depth_hypotheses': depths, 'landmarks': errors,
}, indent=2)+'\n')

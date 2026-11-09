"""Render a supplied scene without generating a model or saving the blend."""
import argparse
import json
import sys
from pathlib import Path
import bpy

parser = argparse.ArgumentParser()
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
scene = bpy.context.scene
if not bpy.data.filepath or scene.camera is None:
    raise ValueError('Explicit blend file with a camera required')
output = args.output.resolve()
if not output.is_relative_to(Path(__file__).resolve().parents[2] / 'outputs'):
    raise ValueError('Output must be inside outputs/')
if output.exists() or output.with_suffix('.json').exists():
    raise ValueError('Existing results are preserved')
output.parent.mkdir(parents=True, exist_ok=True)
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = str(output)
scene.render.use_file_extension = False
bpy.ops.render.render(write_still=True)
camera = scene.camera
output.with_suffix('.json').write_text(json.dumps({
    'blender': bpy.app.version_string, 'source': bpy.data.filepath,
    'frame': scene.frame_current, 'engine': scene.render.engine,
    'camera_matrix': [list(row) for row in camera.matrix_world],
    'projection': camera.data.type, 'lens_mm': camera.data.lens,
    'ortho_scale': camera.data.ortho_scale,
    'resolution': [scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage],
    'unit_scale': scene.unit_settings.scale_length,
}, indent=2))

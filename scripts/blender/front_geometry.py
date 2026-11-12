"""Image-space geometry shared by Blender builder and independent projection tests."""
import copy
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(path=ROOT / 'design/front-landmarks.json'):
    data = json.loads(Path(path).read_text())
    with (ROOT / data['source']).open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != data['sha256']:
            raise ValueError('Source hash mismatch; review annotations before rebuilding')
    return symmetric(data)


def xyz(pixel, depth=0):
    return ((pixel[0] - 600) / 1000, -depth, (850 - pixel[1]) / 1000)


def eye_points(eye, segments=96):
    if 'mirror_source' in eye:
        return [[1200-x, y] for x,y in eye_points(eye['mirror_source'], segments)]
    angle = math.radians(eye['rotation_degrees'])
    result = []
    for i in range(segments):
        theta = 2 * math.pi * i / segments
        x, y = eye['radii'][0] * math.cos(theta), eye['radii'][1] * math.sin(theta)
        result.append([eye['center'][0] + x * math.cos(angle) - y * math.sin(angle),
                       eye['center'][1] + x * math.sin(angle) + y * math.cos(angle)])
    return result


def symmetric(raw):
    """Derive design geometry from the image-left trace; never edit source evidence."""
    data = copy.deepcopy(raw)
    axis = data['symmetry']['axis_image_x']
    if axis != 600 or data['symmetry']['source_side'] != 'image-left':
        raise ValueError('This front model requires image x=600 / world X=0 and left source')
    data['original_coordinates'] = copy.deepcopy(raw['coordinates'])
    for name, pixel in data['coordinates'].items():
        if name.endswith('_right'):
            left = raw['coordinates'][name.replace('_right', '_left')]
            pixel[:] = [2*axis-left[0], left[1]]
        elif not name.endswith('_left'):
            pixel[0] = axis
    left_eye = copy.deepcopy(raw['eyes'][0])
    assert left_eye['id'] == 'image-left'
    right_eye = copy.deepcopy(left_eye)
    right_eye.update(id='image-right', center=[2*axis-left_eye['center'][0], left_eye['center'][1]],
                     rotation_degrees=-left_eye['rotation_degrees'], mirror_source=left_eye)
    data['eyes'] = [left_eye, right_eye]
    left_spikes = [copy.deepcopy(s) for s in raw['spikes'] if s['id'].startswith('image-left-')]
    if len(left_spikes) != 3:
        raise ValueError('Exactly three source spikes required')
    data['spikes'] = left_spikes + [
        dict(id=s['id'].replace('image-left-', 'image-right-'),
             polygon=[[2*axis-x,y] for x,y in s['polygon']]) for s in left_spikes]
    return data

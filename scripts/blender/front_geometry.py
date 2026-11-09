"""Image-space geometry shared by Blender builder and independent projection tests."""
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
    return data


def xyz(pixel, depth=0):
    return ((pixel[0] - 600) / 1000, -depth, (850 - pixel[1]) / 1000)


def eye_points(eye, segments=96):
    angle = math.radians(eye['rotation_degrees'])
    result = []
    for i in range(segments):
        theta = 2 * math.pi * i / segments
        x, y = eye['radii'][0] * math.cos(theta), eye['radii'][1] * math.sin(theta)
        result.append([eye['center'][0] + x * math.cos(angle) - y * math.sin(angle),
                       eye['center'][1] + x * math.sin(angle) + y * math.cos(angle)])
    return result

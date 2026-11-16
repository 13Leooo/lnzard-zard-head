"""Deterministic exterior arch loft; independent from the preserved Phase 2 face."""
import json
import math
from pathlib import Path
from front_geometry import ROOT, load, xyz


def config():
    return json.loads((ROOT/'design/full-head.json').read_text())


def exterior():
    cfg = config()
    data = load()
    arch = [xyz(data['coordinates'][name]) for name in cfg['arch']]
    vertices = []
    for section in cfg['sections']:
        for name,(x,_,z) in zip(cfg['arch'],arch):
            front_depth = .065 if name == 'top_center' else (.02 if name.startswith('jaw_') else 0)
            if section is cfg['sections'][0]:
                vertices.append((x,-front_depth,z))
                continue
            y = section['y']
            vertices.append((x*section['width_scale'],y,
                             cfg['section_center_z']+(z-cfg['section_center_z'])*section['height_scale']))
    n = len(arch)
    faces = []
    for row in range(len(cfg['sections'])-1):
        for col in range(n-1):
            a = row*n+col
            faces.append((a,a+1,a+1+n,a+n))
    # Close the rear, retaining an underside opening along the two lower rails.
    faces.append(tuple(range((len(cfg['sections'])-1)*n,len(vertices))))
    return vertices, faces


def meters_per_unit():
    cfg = config()
    return cfg['provisional_face_width_mm']/1000/cfg['front_face_width_units']


def head_ellipse_circumference_mm():
    c = config()['head_study']
    a,b = c['width_mm']/2,c['length_mm']/2
    return math.pi*(3*(a+b)-math.sqrt((3*a+b)*(a+3*b)))

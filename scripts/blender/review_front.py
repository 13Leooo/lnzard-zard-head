"""Create auditable comparison derivatives; never overwrite the source image."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw
from front_geometry import load, eye_points, ROOT


def review(folder):
    folder = Path(folder).resolve()
    if not folder.is_relative_to(ROOT / 'outputs'):
        raise ValueError('Review output must be inside outputs/')
    data = load()
    names = ['comparison.png', 'overlay.png', 'source-annotations.png', 'artifact-hashes.json']
    if any((folder / name).exists() for name in names):
        raise ValueError('Existing review artifacts are preserved')
    with Image.open(ROOT / data['source']) as im:
        original = im.convert('RGB')
    with Image.open(folder / 'front-render.png') as im:
        render = im.convert('RGBA')
    if original.size != tuple(data['image_size']) or render.size != original.size:
        raise ValueError('Image dimensions must match annotations; no implicit resizing')
    w, h = original.size
    backdrop = Image.new('RGBA', render.size, (24, 24, 28, 255))
    rendered = Image.alpha_composite(backdrop, render).convert('RGB')
    comparison = Image.new('RGB', (2*w, h+48), 'white')
    comparison.paste(original, (0,48))
    comparison.paste(rendered, (w,48))
    draw = ImageDraw.Draw(comparison)
    draw.text((10,12), 'RED REFERENCE - original pixels', fill='black')
    draw.text((w+10,12), 'SYMMETRIC FRONT RELIEF - depth hypothetical; guides only', fill='black')
    comparison.save(folder / 'comparison.png')
    overlay = render.copy()
    overlay.putalpha(render.getchannel('A').point(lambda value: round(value*.35)))
    Image.alpha_composite(original.convert('RGBA'), overlay).convert('RGB').save(folder/'overlay.png')
    annotations = original.copy()
    draw = ImageDraw.Draw(annotations)
    coords = data['coordinates']
    draw.line([tuple(coords[name]) for name in data['outline']] + [tuple(coords[data['outline'][0]])], fill='yellow', width=2)
    for ridge in data['ridges']:
        draw.line([tuple(coords[name]) for name in ridge], fill='yellow', width=2)
    for name, (x,y) in coords.items():
        draw.ellipse((x-3,y-3,x+3,y+3), fill='yellow')
        draw.text((x+5,y+3),name,fill='white',stroke_width=1,stroke_fill='black')
    for eye in data['eyes']:
        draw.line([tuple(p) for p in eye_points(eye)]+[tuple(eye_points(eye)[0])],fill='cyan',width=2)
    for spike in data['spikes']:
        points = [tuple(p) for p in spike['polygon']]
        draw.line(points+[points[0]],fill='orange',width=2)
    annotations.save(folder/'source-annotations.png')
    hashes = {}
    for name in ['zard-front-initial.blend', 'front-render.png', 'projection-check.json', 'symmetry-check.json'] + names[:-1]:
        with (folder/name).open('rb') as stream:
            hashes[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    (folder/'artifact-hashes.json').write_text(json.dumps({'source_sha256':data['sha256'],'files':hashes},indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir',type=Path,default=ROOT/'outputs/phase2')
    review(parser.parse_args().output_dir)

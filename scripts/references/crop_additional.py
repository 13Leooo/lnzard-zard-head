"""Reproduce conservative mask-only crops using explicit source-pixel polygons."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parents[2]
PROVENANCE=ROOT/'references/derived/additional-703x/provenance.json'


def crop(output):
    output=Path(output).resolve()
    if not output.is_relative_to(ROOT/'outputs'):
        raise ValueError('Regenerate in a new directory under outputs/')
    if output.exists() and any(output.iterdir()):
        raise ValueError('Existing outputs are preserved')
    output.mkdir(parents=True,exist_ok=True)
    metadata=json.loads(PROVENANCE.read_text())
    manifest=json.loads((ROOT/'references/manifest.json').read_text())
    sources={row['id']:row for row in manifest['references']}
    for row in metadata['images']:
        source=ROOT/'references'/sources[row['source_id']]['path']
        digest=hashlib.sha256(source.read_bytes()).hexdigest()
        if digest!=row['source_sha256'] or digest!=sources[row['source_id']]['sha256']:
            raise ValueError('Source integrity mismatch')
        with Image.open(source) as im:
            if list(im.size)!=row['source_size']:raise ValueError('Source size mismatch')
            mask=Image.new('L',im.size,0)
            draw=ImageDraw.Draw(mask)
            for polygon in row['polygons_source_pixels']:
                draw.polygon([tuple(p) for p in polygon],fill=255)
            box=mask.getbbox()
            if list(box)!=row['crop_box_source_pixels']:raise ValueError('Crop box mismatch')
            # Transparent black outside support prevents hidden background/person pixels.
            result=Image.new('RGBA',im.size,(0,0,0,0))
            result.paste(im.convert('RGB'),(0,0),mask)
            target=output/row['output']
            result.crop(box).save(target)
            if hashlib.sha256(target.read_bytes()).hexdigest()!=row['output_sha256']:
                raise ValueError('Derived PNG hash mismatch; check Pillow version')
            print(row['output'],row['output_sha256'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output-dir',type=Path,required=True)
    crop(parser.parse_args().output_dir)

"""Unscaled side-by-side comparison, without editing inputs."""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw


def compare(reference, render, output):
    reference, render, output = map(Path, (reference, render, output))
    if not output.resolve().is_relative_to(Path(__file__).resolve().parents[2] / 'outputs'):
        raise ValueError('Output must be inside outputs/')
    if output.exists():
        raise ValueError('Existing results are preserved')
    with Image.open(reference) as a, Image.open(render) as b:
        canvas = Image.new('RGB', (a.width + b.width, max(a.height, b.height) + 32), 'white')
        canvas.paste(a.convert('RGB'), (0, 32))
        canvas.paste(b.convert('RGB'), (a.width, 32))
        draw = ImageDraw.Draw(canvas)
        draw.text((4, 8), 'REFERENCE', fill='black')
        draw.text((a.width + 4, 8), 'RENDER (unregistered)', fill='black')
        output.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(output, format='PNG')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ['reference', 'render', 'output']:
        parser.add_argument('--' + name, required=True)
    args = parser.parse_args()
    compare(args.reference, args.render, args.output)

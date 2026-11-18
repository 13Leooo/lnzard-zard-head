"""Assemble matched-camera review images and project the saved mesh edges."""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2] / 'artifacts'
BASE = ROOT / 'mouth-jaw-03'
OUT = ROOT / 'mouth-jaw-04'
VIEWS = ('front', 'right', 'oblique-right')
BG = '#161d24'
FONT = ImageFont.load_default(size=21)


def label(draw, xy, text, color='white'):
    draw.text(xy, text, fill=color, font=FONT)


def render(folder, view, size):
    with Image.open(folder / (view + '.png')) as pic:
        return pic.convert('RGB').resize((size, size), Image.Resampling.LANCZOS)


def comparison(rows, filename, title):
    board = Image.new('RGB', (1800, 52 + 632 * len(rows)), BG)
    draw = ImageDraw.Draw(board)
    label(draw, (16, 12), title)
    for row, (folder, stage) in enumerate(rows):
        top = 52 + row * 632
        for col, view in enumerate(VIEWS):
            left = 600 * col
            label(draw, (left + 16, top), stage + ' / ' + view)
            board.paste(render(folder, view, 600), (left, top + 30))
    board.save(OUT / filename)


def edge_board(report):
    board = Image.new('RGB', (1800, 685), BG)
    draw = ImageDraw.Draw(board)
    label(draw, (16, 12), 'PROTOTYPE 04 / Actual mesh edges (X-ray) / red: reference folds; grey: closure and seam')
    for col, view in enumerate(VIEWS):
        left = 600 * col
        label(draw, (left + 16, 55), view)
        pic = render(OUT, view, 600)
        board.paste(pic, (left, 82))
        points = report['projections'][view]

        def pixel(index):
            x, y = points[index]
            return (left + .6 * x, 82 + .6 * y)

        red = {tuple(e) for e in report['red_edges']}
        for edge in report['all_edges']:
            if tuple(edge) not in red:
                draw.line([pixel(i) for i in edge], fill='#81909a', width=2)
        for edge in sorted(red):
            draw.line([pixel(i) for i in edge], fill='#ff443f', width=3)
        if view == 'right':
            for text, face in [('A', 0), ('V', 1)]:
                coords = [pixel(i) for i in report['faces'][face]]
                center = tuple(sum(p[k] for p in coords) / 3 for k in range(2))
                label(draw, center, text)
    board.save(OUT / 'mesh-edges.png')


if __name__ == '__main__':
    comparison([(OUT, '04')], 'three-view.png', 'ZARD HEAD / CHIN PROTOTYPE 04')
    comparison([(BASE, '03'), (OUT, '04')], 'before-after.png',
               'ZARD HEAD / CHIN PROTOTYPES 03 AND 04 / matched cameras')
    edge_board(json.loads((OUT / 'validation.json').read_text()))

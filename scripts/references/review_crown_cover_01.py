"""Verify front projection and draw the crown-only mesh edges from saved geometry."""
from itertools import combinations
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[2] / 'artifacts/crown-cover-01'
VIEWS = ('front', 'right', 'oblique-right', 'top')
FONT = ImageFont.load_default(size=22)


def spans(polygons, y):
    intervals = []
    for polygon in polygons:
        cuts = []
        for (ax, ay), (bx, by) in zip(polygon, polygon[1:] + polygon[:1]):
            if min(ay, by) <= y < max(ay, by):
                cuts.append(ax + (bx - ax) * (y - ay) / (by - ay))
        cuts.sort()
        for i in range(0, len(cuts), 2):
            intervals.append((cuts[i], cuts[i + 1]))
    union = []
    for left, right in sorted(intervals):
        if union and left <= union[-1][1] + 1e-5:
            union[-1][1] = max(union[-1][1], right)
        else:
            union.append([left, right])
    return union


def critical_rows(polygons):
    levels = {y for polygon in polygons for _, y in polygon}
    lines = []
    for polygon in polygons:
        for (ax, ay), (bx, by) in zip(polygon, polygon[1:] + polygon[:1]):
            if ay != by:
                slope = (bx - ax) / (by - ay)
                lines.append((slope, ax - slope * ay, min(ay, by), max(ay, by)))
    # Interval ordering can change only at a vertex or a projected edge crossing.
    for (m, b, lo, hi), (n, c, start, end) in combinations(lines, 2):
        if abs(m - n) > 1e-12:
            y = (c - b) / (m - n)
            if max(lo, start) < y < min(hi, end):
                levels.add(y)
    ordered = sorted(levels)
    return [(a + b) / 2 for a, b in zip(ordered, ordered[1:])]


def check_front(report):
    fixed = report['front_baseline_triangles']
    points = report['projections']['front']
    cover = [[points[i] for i in face] for face in report['faces']]
    rows = [(row + .5) / 4 for row in range(4000)]
    critical = critical_rows(fixed + cover)
    tested = 0
    for y in rows + critical:
        candidate = spans(cover, y)
        if candidate:
            tested += 1
            baseline = spans(fixed, y)
            for a, b in candidate:
                assert any(left - 1e-5 <= a and b <= right + 1e-5 for left, right in baseline), (
                    y, a, b, baseline)
    assert tested
    report['front_silhouette'] = {
        'method': 'Compare horizontal spans between projected edge crossings and vertex heights',
        'critical_intervals': len(critical), 'quarter_pixel_scanlines': len(rows),
        'scanlines_crossing_cover': tested, 'added_spans': 0,
    }


def draw_boards(report):
    views = Image.new('RGB', (1200, 1280), '#19222b')
    wire = Image.new('RGB', (1200, 920), '#19222b')
    vd, wd = ImageDraw.Draw(views), ImageDraw.Draw(wire)
    wd.text((20, 12), 'CROWN COVER 01 / Actual mesh edges, X-ray / rear and inner faces included',
            fill='white', font=FONT)
    for index, view in enumerate(VIEWS):
        col, row = index % 2, index // 2
        x, y = col * 600, row * 640
        with Image.open(OUT / (view + '.png')) as pic:
            assert pic.size == (1000, 1000)
            pic.load()
            views.paste(pic.resize((600, 600), Image.Resampling.LANCZOS), (x, y + 40))
        vd.text((x + 20, y + 8), 'CROWN COVER 01 / ' + view, fill='white', font=FONT)

        x, y = col * 600, 50 + row * 430
        wd.text((x + 20, y + 8), view, fill='white', font=FONT)
        points = report['projections'][view]
        xs, ys = zip(*points)
        scale = min(520 / (max(xs) - min(xs)), 340 / (max(ys) - min(ys)))
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2

        def pixel(i):
            px, py = points[i]
            return (x + 300 + (px - cx) * scale, y + 226 + (py - cy) * scale)

        for a, b in report['edges']:
            wd.line([pixel(a), pixel(b)], fill='#80c4e5' if max(a, b) < 9 else '#657c8d',
                    width=3 if max(a, b) < 9 else 1)
        px, py = pixel(0)
        wd.ellipse((px - 4, py - 4, px + 4, py + 4), fill='#fca467')
        wd.text((px + 8, py - 10), 'F01', fill='#fca467', font=FONT)
    views.save(OUT / 'four-view.png')
    wire.save(OUT / 'mesh-edges.png')


if __name__ == '__main__':
    path = OUT / 'validation.json'
    report = json.loads(path.read_text())
    check_front(report)
    draw_boards(report)
    path.write_text(json.dumps(report, indent=2) + '\n')

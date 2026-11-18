"""Compare front projection and draw sections and true shell edges."""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.patches import Ellipse
from PIL import Image, ImageDraw, ImageFont

from review_crown_cover_01 import critical_rows, spans

OUT = Path(__file__).resolve().parents[2] / 'artifacts/rear-shell-study-01'
GEOMETRY = OUT.parents[1] / 'outputs/rear-shell-study-01-geometry.json'
VIEWS = ('front', 'right', 'oblique-right', 'top', 'rear')


def section_segments(tris, axis, level, columns):
    for tri in tris:
        hits = set()
        for a, b in zip(tri, np.roll(tri, -1, axis=0)):
            da, db = a[axis] - level, b[axis] - level
            if abs(da) < 1e-7:
                hits.add(tuple(a[columns]))
            if da * db < 0:
                hits.add(tuple((a + (b-a) * da / (da-db))[columns]))
        if len(hits) == 2:
            yield list(hits)


def verify_front(report):
    project = report['front_camera_projection']
    fixed = project['fixed']
    shell = [[project['shell'][i] for i in f] for f in report['faces']]
    levels = critical_rows(fixed + shell)
    for y in levels:
        baseline = spans(fixed, y)
        for a, b in spans(shell, y):
            assert any(left - 1e-6 <= a and b <= right + 1e-6 for left, right in baseline), (
                y, a, b, baseline)
    report['front_silhouette'] = {'critical_intervals': len(levels),
                                  'outside_spans': 0, 'normalized_tolerance': 1e-6}


def draw_sections(report, meshes):
    fit = report['head_guide_fit_and_route']
    center, radii = map(np.array, (fit['center'], fit['radii']))
    vertices = np.array(report['vertices'])
    rear = vertices[report['faces']]
    fig, axs = plt.subplots(1, 2, figsize=(11, 5.3), layout='constrained')
    fig.suptitle('Sections and neck entry / uncalibrated scene units', weight='bold')
    for ax, axis, level, u, name in [
        (axs[0], 0, 0, 1, 'Sagittal section / front at left'),
        (axs[1], 1, .96, 0, 'Head-center transverse section'),
    ]:
        for tris in meshes.values():
            ax.add_collection(LineCollection(
                list(section_segments(tris, axis, level, [u, 2])), colors='#556e85', lw=2.2))
        ax.add_collection(LineCollection(
            list(section_segments(rear, axis, level, [u, 2])), colors='#c16c2b', lw=2.2))
        ax.add_patch(Ellipse(center[[u, 2]], *(2 * radii[[u, 2]]),
                             color='#42b49d', alpha=.18))
        ax.add_patch(Ellipse(center[[u, 2]], *(2 * radii[[u, 2]]), fill=False,
                             linestyle='--', edgecolor='#168978', lw=1.7))
        if axis == 0:
            for key, color in [('straight_from_below', '#b73052'),
                               ('rear_offset_from_below', '#8a5da2')]:
                path = np.array(fit[key]['path_centers'])
                ax.plot(path[:, 1], path[:, 2], ':', lw=2, color=color, marker='.')
            ax.set_xlim(-1.15, 2.85)
            ax.set_ylim(-3.65, 1.37)
        else:
            ax.set_xlim(-1.95, 1.95)
            ax.set_ylim(-2.35, 1.37)
        ax.set_aspect('equal')
        ax.set_title(name)
        ax.set_xlabel('Y' if axis == 0 else 'X')
        ax.set_ylabel('Z')
        ax.grid(alpha=.15)
    axs[0].plot([], [], '-', color='#556e85', label='Approved shell')
    axs[0].plot([], [], '-', color='#c16c2b', label='Rear candidate')
    axs[0].plot([], [], '--', color='#168978', label='Seated head guide')
    axs[0].plot([], [], ':', color='#b73052', label='Straight entry (blocked)')
    axs[0].plot([], [], ':', color='#8a5da2', label='Offset entry (blocked)')
    axs[1].legend(*axs[0].get_legend_handles_labels(), loc='lower center', fontsize=8)
    fig.savefig(OUT / 'sections.png', dpi=170)
    plt.close(fig)


def draw_edges(report):
    coords = np.array(report['vertices'])
    fig, axs = plt.subplots(1, 3, figsize=(12, 4.4), layout='constrained')
    fig.suptitle('Candidate only / actual mesh edges (X-ray)', weight='bold')
    boundary = {tuple(e) for e in report['boundary_edges']}
    for ax, (name, u, v) in zip(axs, [('Right', 1, 2), ('Top', 0, 1), ('Rear', 0, 2)]):
        for a, b in report['edges']:
            edge = coords[[a, b]][:, [u, v]]
            rim = (a, b) in boundary
            ax.plot(*edge.T, color='#ca7032' if rim else '#42758b', lw=2 if rim else 1)
        ax.set_title(name)
        ax.set_aspect('equal')
        ax.set_xticks([])
        ax.set_yticks([])
    fig.savefig(OUT / 'mesh-edges.png', dpi=170)
    plt.close(fig)


def draw_render_board():
    board = Image.new('RGB', (1440, 990), '#18232e')
    draw = ImageDraw.Draw(board)
    font = ImageFont.load_default(size=22)
    for i, name in enumerate(VIEWS):
        x, y = (i % 3) * 480, (i // 3) * 495
        with Image.open(OUT / (name + '.png')) as pic:
            assert pic.size == (720, 720)
            board.paste(pic.resize((455, 455), Image.Resampling.LANCZOS), (x + 12, y + 37))
        draw.text((x + 12, y + 7), name, font=font, fill='white')
    board.save(OUT / 'five-view.png')


if __name__ == '__main__':
    path = OUT / 'validation.json'
    report = json.loads(path.read_text())
    verify_front(report)
    meshes = {k: np.array(v) for k, v in json.loads(GEOMETRY.read_text()).items()}
    draw_sections(report, meshes)
    draw_edges(report)
    draw_render_board()
    path.write_text(json.dumps(report, indent=2) + '\n')

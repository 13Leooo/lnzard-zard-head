"""Create assembled/isolated review boards and section plots of the saved study."""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.patches import Ellipse
from PIL import Image, ImageDraw, ImageFont

from review_rear_shell_study_01 import section_segments

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'artifacts/inner-helmet-shell-01'
SHELL = 'InnerHelmetShell01'


def render_board():
    board = Image.new('RGB', (1440, 1010), '#e6ebed')
    label = ImageDraw.Draw(board)
    font = ImageFont.load_default(size=21)
    views = ('front','right','oblique-right','rear','top','shell-only')
    titles = ('Front','True right','Front oblique','True rear','Top','Isolated shell / neck opening')
    for i, (name, title) in enumerate(zip(views, titles)):
        x, y = i%3*480, i//3*505
        with Image.open(OUT/(name+'.png')) as original:
            assert original.size == (720,720)
            picture = original.convert('RGBA').resize((455,455), Image.Resampling.LANCZOS)
            board.paste(picture, (x+12,y+36), picture)
        label.text((x+13,y+8), title, font=font, fill='#18232e')
    board.save(OUT/'review-views.png')


def sections(report, meshes):
    fit = report['clearance']
    center, radii = np.array(fit['head_center']), np.array(fit['head_radii'])
    fig, axs = plt.subplots(1,2,figsize=(10.8,5.5),layout='constrained')
    fig.suptitle('Inner helmet shell 01 / seated head envelope and neck opening',weight='bold')
    for ax, axis, level, u, title in (
        (axs[0],0,0,1,'Sagittal section / front at left'),
        (axs[1],1,center[1],0,'Transverse section / through head center'),
    ):
        shell = list(section_segments(meshes[SHELL],axis,level,[u,2]))
        ax.add_collection(LineCollection(shell, colors='#1c2329', lw=1.3))
        for name, tris in meshes.items():
            if name != SHELL:
                ax.add_collection(LineCollection(
                    list(section_segments(tris,axis,level,[u,2])),colors='#6385a3',lw=1.55))
        ax.add_patch(Ellipse(center[[u,2]], *(2*radii[[u,2]]), color='#51bca6', alpha=.14))
        ax.add_patch(Ellipse(center[[u,2]], *(2*radii[[u,2]]), fill=False, linestyle='--',
                             edgecolor='#138673',lw=1.6))
        if axis == 0:
            ax.annotate('Neck opening', xy=(.96,-.55), xytext=(1.33,-1.72),
                        arrowprops={'arrowstyle':'->','color':'#45555d'}, fontsize=9)
            ax.set_xlim(-1.13,2.6)
        else:
            ax.set_xlim(-1.78,1.78)
        ax.set_ylim(-2.3,1.30)
        ax.set_aspect('equal')
        ax.set_title(title)
        ax.set_xlabel(('Y' if axis==0 else 'X')+' / scene units')
        ax.grid(alpha=.17)
    axs[0].set_ylabel('Z / scene units')
    for color, style, text in [('#6385a3','-','Approved armor'),('#1c2329','-','Inner shell'),
                               ('#138673','--','Provisional head envelope')]:
        axs[1].plot([],[],style,color=color,label=text)
    axs[1].legend(loc='lower center',fontsize=9)
    fig.savefig(OUT/'sections.png',dpi=170)
    plt.close(fig)


if __name__ == '__main__':
    report = json.loads((OUT/'validation.json').read_text())
    meshes = json.loads((ROOT/'outputs/inner-helmet-shell-01-geometry.json').read_text())
    sections(report, {name:np.array(tris) for name,tris in meshes.items()})
    render_board()

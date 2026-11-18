"""Create the comparative review boards from 02's saved pose and checks."""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.patches import Ellipse
from PIL import Image, ImageDraw, ImageFont

from review_rear_shell_study_01 import section_segments

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'artifacts/three-layer-helmet-02'
DOME, RING = 'FittedDome02','HeadRetentionRing02'
BG = '#e6ebed'


def photo(name, size):
    with Image.open(OUT/(name+'.png')) as original:
        assert original.size == (720,720)
        return original.convert('RGBA').resize((size,size),Image.Resampling.LANCZOS)


def boards():
    board = Image.new('RGB',(1440,1010), BG)
    views = ('front','right','oblique-right','rear','top','dome-only')
    titles = ('Front','True right','45-degree oblique','True rear','Top','Isolated dome')
    font = ImageFont.load_default(size=22)
    draw = ImageDraw.Draw(board)
    for i,(view,title) in enumerate(zip(views,titles)):
        x,y = i%3*480,i//3*505
        pic=photo(view,455)
        board.paste(pic,(x+12,y+35),pic)
        draw.text((x+12,y+7),title,fill='#142733',font=font)
    board.save(OUT/'review-views.png')

    exploded=Image.new('RGB',(960,615),BG)
    draw=ImageDraw.Draw(exploded)
    pic=photo('exploded',920).crop((0,196,920,681))
    exploded.paste(pic,(20,65),pic)
    draw.text((25,16),'ZARD HEAD  /  THREE-LAYER PROTOTYPE 02',fill='#142733',font=font)
    for x,label in [(65,'1  Approved armor'),(372,'2  Fitted black dome'),(667,'3  Retention ring')]:
        draw.text((x,560),label,fill='#142733',font=font)
    exploded.save(OUT/'exploded-labeled.png')


def sections(meshes):
    cy,cz=.96,-.18
    sections=[(0,0,1,'Sagittal / front at left'),(1,cy,0,'Transverse / through head center')]
    fig, axes=plt.subplots(1,2,figsize=(10.4,5.3),layout='constrained')
    fig.suptitle('Dome, retention ring and provisional head envelope',weight='bold')
    colors={DOME:'#1a232c',RING:'#dc7820'}
    for ax,(axis,level,u,title) in zip(axes,sections):
        for name,tri in meshes.items():
            ax.add_collection(LineCollection(list(section_segments(tri,axis,level,[u,2])),
                colors=colors.get(name,'#7896ad'),lw=2 if name==RING else 1.25))
        ax.add_patch(Ellipse((cy if u==1 else 0,cz),2*(1.05 if u==1 else .88),2.2,
                    facecolor='#59a59422',edgecolor='#197765',linestyle='--',lw=1.7))
        ax.set_xlim(*((-1.15,2.5) if u==1 else (-1.91,1.91)))
        ax.set_ylim(-2.29,1.29)
        ax.set_xlabel('Y / scene units' if u==1 else 'X / scene units')
        ax.set_title(title)
        ax.set_aspect('equal')
        ax.grid(alpha=.15)
    axes[0].set_ylabel('Z / scene units')
    for color,style,label in [('#7896ad','-','Approved armor'),('#1a232c','-','Dome'),
                              ('#dc7820','-','Ring'),('#197765','--','Head guide')]:
        axes[1].plot([],[],color=color,linestyle=style,label=label)
    axes[1].legend(loc='lower center',ncols=2,fontsize=8)
    fig.savefig(OUT/'sections.png',dpi=175)
    plt.close(fig)


def gaps(report, meshes):
    fig, axes=plt.subplots(1,2,figsize=(11,5.2),layout='constrained')
    fig.suptitle('Armor to dome / closest-point checks at five landmarks',weight='bold')
    ax, chart=axes
    for name,triangles in meshes.items():
        ax.add_collection(LineCollection(list(section_segments(triangles,0,0,[1,2])),
            colors='#233545' if name==DOME else '#92aab9',lw=1.45))
    notes=report['armor_gap_landmarks']
    for i,pair in enumerate(notes):
        pts=np.array([pair['armor_xyz'],pair['dome_xyz']])
        ax.plot(pts[:,1],pts[:,2],color='#c7672e',lw=2,marker='.',ms=5)
        if i in (0,1,3):
            ax.annotate({'BandC':'BandC','F03R':'F03R/L','RR':'RR/L'}[pair['control']],
                        pts[0,1:],xytext=(5,5),textcoords='offset points',fontsize=9)
    ax.set_aspect('equal')
    ax.set_xlim(-1.10,2.24)
    ax.set_ylim(-2.22,1.31)
    ax.set_title('Side projection / midsagittal traces')
    ax.set_xlabel('Y / scene units')
    ax.set_ylabel('Z / scene units')
    names=[n['control'] for n in notes]
    idx=np.arange(len(names))
    for i,(key,color,label) in enumerate([('gap_01','#a4b8c6','Prototype 01'),('gap_02','#345a72','Prototype 02')]):
        vals=[r[key] for r in notes]
        chart.barh(idx+.32*i,vals,height=.29,color=color,label=label)
        for row,val in enumerate(vals):
            chart.text(val+.009,row+.32*i,f'{val:.3f}',va='center',fontsize=8)
    chart.set_yticks(idx+.16,names)
    chart.invert_yaxis()
    chart.set_xlim(0,.75)
    chart.set_xlabel('Closest-point distance / scene units')
    chart.set_title('Dome/armor intersections: 0')
    chart.legend(loc='lower right',fontsize=9)
    fig.savefig(OUT/'armor-gaps.png',dpi=175)
    plt.close(fig)


if __name__ == '__main__':
    report=json.loads((OUT/'validation.json').read_text())
    triangles=json.loads((ROOT/'outputs/three-layer-helmet-02-geometry.json').read_text())
    meshes={key:np.array(values) for key,values in triangles.items()}
    boards()
    sections(meshes)
    gaps(report,meshes)

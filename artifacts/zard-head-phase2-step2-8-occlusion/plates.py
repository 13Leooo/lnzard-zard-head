"""Plots of first hits and the actual inner boundaries of the eye meshes."""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np

P=Path(__file__).resolve().parent
D=json.loads((P/'analysis.json').read_text())
INK='#263b50'
COLORS={'A':'#2465ac','B':'#a95e0d','C':'#b52644','clear':'#0b7868'}
plt.rcParams.update({'font.size':9,'text.color':INK,'axes.titlecolor':INK,
                     'axes.spines.top':False,'axes.spines.right':False})


def save(fig,name,title,detail):
    fig.text(.065,.964,title,fontsize=19,weight='bold',va='top')
    fig.text(.065,.914,detail,fontsize=9,va='top')
    fig.text(.065,.031,'ZARD HEAD / STEP 2.8 · B 1.20× · uncalibrated BU',fontsize=9)
    fig.savefig(P/name,dpi=150,facecolor='#fbfcfd')
    plt.close(fig)


def plot_sight():
    fig,axes=plt.subplots(2,2,figsize=(11.7,8.6))
    fig.subplots_adjust(left=.11,right=.97,top=.85,bottom=.13,hspace=.47,wspace=.32)
    for (left,right),pose in zip(axes,('neutral','lowered')):
        info=D['results']['590'][pose]
        for side,eye in info.items():
            e=np.asarray(eye['eye'])
            for label,rays in eye['fields'].items():
                r=rays[len(rays)//2]
                target=np.asarray(r['first']['point'] if r['first'] else r['q'])
                hue=COLORS[r['class']]
                for ax,axes_ids in ((left,(0,1)),(right,(1,2))):
                    a,b=axes_ids
                    ax.plot((e[a],target[a]),(e[b],target[b]),'.-',c=hue,linewidth=1.1,markersize=3)
            for aperture in D['apertures'][side].values():
                pts=np.asarray(aperture['rim'])
                pts=np.r_[pts,pts[:1]]
                left.plot(pts[:,0],pts[:,1],color='#786196',linewidth=.75)
                right.plot(pts[:,1],pts[:,2],color='#786196',linewidth=.75)
        left.set(title=f'{pose} / top',xlabel='X · BU',ylabel='Y · BU',xlim=(-1.8,1.8),ylim=(-1.6,.65),aspect='equal')
        right.set(title=f'{pose} / right-side projection',xlabel='Y · BU',ylabel='Z · BU',xlim=(-5.2,.8),ylim=(-5.2,.65),aspect='equal')
        for ax in (left,right):
            ax.grid(color='#dfe7ef')
    save(fig,'01-first-hits.png','First hits from both pupils / 590 mm',
         'A blue: internal. B amber: avoided by pose. C red: opaque. Green: clear sample. Purple: actual annular rims.')


def project_frame(rim):
    vs=np.asarray(rim)
    center=vs.mean(axis=0)
    n=np.cross(vs-center,np.roll(vs-center,-1,axis=0)).sum(axis=0)
    n/=np.linalg.norm(n)
    u=np.cross(n,(0,0,1))
    u/=np.linalg.norm(u)
    v=np.cross(n,u)
    return center,n,u,v


def apertures():
    fig,axes=plt.subplots(2,2,figsize=(10.1,8.7))
    fig.subplots_adjust(left=.12,right=.96,top=.86,bottom=.12,hspace=.48,wspace=.35)
    for row,pose in zip(axes,('neutral','lowered')):
        for ax,side in zip(row,('L','R')):
            regions=D['apertures'][side]
            g,n,u,v=project_frame(regions['OuterRing_front']['rim'])
            for label,data in regions.items():
                pts=np.asarray(data['rim'])-g
                pts=np.r_[pts,pts[:1]]
                ax.plot(pts@u,pts@v,'-' if label.endswith('front') else '--',
                         color='#765da0' if label.startswith('Outer') else '#306f91',linewidth=1.05)
            rays=D['results']['590'][pose][side]['fields']['aperture_fan']
            for j,r in enumerate(rays):
                gates=r['aperture_hits'][side]
                crossing=next(g for g in gates if g['part']=='OuterRing_front')
                q=np.asarray(crossing['point'])-g
                ax.scatter(q@u,q@v,c=COLORS[r['class']],marker='o' if r['gates'][side]==4 else 'x',s=30)
                if j==0:
                    ax.annotate('center ray',(q@u,q@v),xytext=(8,8),textcoords='offset points',fontsize=8)
            ax.set(title=f'{side} eye / {pose}',xlabel='Annular U · BU',ylabel='Annular V · BU',aspect='equal')
            ax.grid(color='#dfe7ef')
    save(fig,'02-eye-aperture.png','Actual rim crossings / 590 mm',
         'Purple: outer-ring inner rim. Blue: support inner rim. Circle: all four virtual spans hit; cross: fewer than four.')


if __name__=='__main__':
    plot_sight()
    apertures()

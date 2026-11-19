"""Draw the earphone and fit comparison plates from measure.py output."""
import json
import math
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Ellipse
import numpy as np

HERE=Path(__file__).resolve().parent
DATA=json.loads((HERE/'measurements.json').read_text())['sizes']
DRAW=json.loads((Path(sys.argv[1])/'drawing.json').read_text())
INK, DOME, RING, BLUE, RED, GREEN, GOLD = ('#23394d','#6b829a','#006e75','#2b76a6','#b72e48','#178267','#a65314')
plt.rcParams.update({'text.color':INK,'axes.labelcolor':INK,'axes.titlecolor':INK,'font.size':9,
                     'axes.spines.top':False,'axes.spines.right':False})


def save(fig,name,title,sub):
    fig.text(.06,.97,title,va='top',fontsize=20,weight='bold')
    fig.text(.06,.922,sub,va='top',fontsize=9)
    fig.text(.06,.03,'ZARD HEAD  /  PHASE 2  /  STEP 1.5     ·     scene units (BU), uncalibrated',fontsize=9)
    fig.savefig(HERE/f'{name}.png',dpi=150,facecolor='#fbfcfe')
    plt.close(fig)


def setup(ax,xlabel,ylabel,xlim,ylim):
    ax.set(xlabel=xlabel,ylabel=ylabel,xlim=xlim,ylim=ylim,aspect='equal')
    ax.grid(color='#e1e7ed',linewidth=.55)
    ax.set_axisbelow(True)


def cut(mesh, axis, level):
    sections=[]
    for vertices in mesh['t']:
        p=[mesh['v'][i] for i in vertices]
        hits=[]
        for a,b in zip(p,p[1:]+p[:1]):
            if (a[axis]<level)==(b[axis]<level):
                continue
            t=(level-a[axis])/(b[axis]-a[axis])
            hits.append([x+t*(y-x) for x,y in zip(a,b)])
        if len(hits)==2:
            sections.append(hits)
    return sections


def draw_section(ax, records, axes):
    for n,sections in records.items():
        if sections:
            color=DOME if n=='FittedDome02' else RING if n=='HeadRetentionRing02' else INK
            if n.startswith('Tail02_'):
                color=GOLD
            ax.add_collection(LineCollection(np.array(sections)[:,:,list(axes)],colors=color,alpha=.86,linewidths=.95))


def shape(ax,name,size,axes,level=None,center=None,radii=None,color=BLUE):
    if center is None:
        center,radii=DRAW['parts'][size][name]
    center=np.array(center)
    radii=np.array(radii)
    if level is not None:
        other=next(iter({0,1,2}-set(axes)))
        fraction=(level-center[other])/radii[other]
        if abs(fraction)>=1:
            return
        radii=radii*math.sqrt(1-fraction*fraction)
    r=radii[list(axes)]
    ax.add_patch(Ellipse(center[list(axes)],*(2*r),facecolor=color+'25',edgecolor=color,linewidth=1.15))


def view_specs():
    fig,axes=plt.subplots(2,2,figsize=(9.4,9.0))
    fig.subplots_adjust(top=.86,bottom=.10,left=.10,right=.96,hspace=.42,wspace=.30)
    for ax,(size,row) in zip(axes.flat,DATA.items()):
        setup(ax,'X · BU (+ right)','Y · BU (+ rear)',(-1.86,1.86),(-1.15,2.5))
        ear=row['ear']['R']
        level=ear['bud_center_BU'][2]
        ax.set_title(f'{size} mm assumption / ear height Z = {level:.3f} BU')
        draw_section(ax,ear['axial_section_BU'],(0,1))
        for n in ('cranium','ear_R','ear_L','nose','IEM_R','IEM_L'):
            shape(ax,n,size,(0,1),level=level,color=RED if n.startswith('IEM') else BLUE)
        for side in 'RL':
            hit=row['ear'][side]['IEM_fit'].get('hits')
            if hit:
                p=hit[0][1]['helmet_point']
                ax.scatter(p[0],p[1],color=RED,marker='x',zorder=6)
    save(fig,'01-ear-section','Ear clearance / axial sections','Blue: head and ears. Red: assumed IEM body. Cross: nearest interfering shell witness.')


def entry_plot():
    fig,axes=plt.subplots(4,2,figsize=(11.5,9.0),sharex=True,sharey=True)
    fig.subplots_adjust(top=.84,bottom=.10,left=.13,right=.97,hspace=.66,wspace=.3)
    fig.text(.55,.87,'Hit categories are shown independently. Read right to left for removal.',ha='center',fontsize=9)
    colors=[INK,BLUE,GOLD,RED]
    labels=('Head / face / ears','Neck','Shoulders / upper back','IEM')
    for i,(size,row) in enumerate(DATA.items()):
        for j,(name,records) in enumerate(row['paths'].items()):
            ax=axes[i,j]
            ysets=[]
            for r in records:
                hits=r['body']
                ysets.append((bool(set(hits)-{'neck','shoulders','upper_back'}),'neck' in hits,
                              bool(set(hits)&{'shoulders','upper_back'}),bool(r['with_IEM'])))
            for k,(label,color) in enumerate(zip(labels,colors)):
                x=[100*r['t'] for r,y in zip(records,ysets) if y[k]]
                ax.scatter(x,[3-k]*len(x),marker='s',s=8,c=color)
            ax.set(xlim=(-2,102),ylim=(-.6,3.6),yticks=(3,2,1,0),yticklabels=labels)
            ax.tick_params(axis='y',labelleft=(j==0))
            ax.grid(axis='x',color='#dce5ed')
            ax.set_title(f'{size} mm / {name.replace("_"," ")}')
            if i==3:
                ax.set_xlabel('Insertion progress (%)')
    save(fig,'02-entry','One-piece donning / sampled contacts','121 poses per route. The helmet retains its full approved assembly.')


def reach_plot():
    fig,axes=plt.subplots(2,2,figsize=(10.5,9.2))
    fig.subplots_adjust(top=.86,bottom=.16,left=.10,right=.96,wspace=.28,hspace=.45)
    route_colors=('#2b76a6','#7874a7','#087f74')
    for ax,(size,row) in zip(axes.flat,DATA.items()):
        setup(ax,'Y · BU (+ rear)','Z · BU',(-.25,2.31),(-2.76,.10))
        ax.set_title(f'{size} mm assumption / right ear')
        ear=row['ear']['R']
        x=ear['bud_center_BU'][0]
        draw_section(ax,{n:cut(m,0,x) for n,m in DRAW['mesh'].items()},(1,2))
        shape(ax,'ear_R',size,(1,2),color=BLUE)
        shape(ax,'IEM_R',size,(1,2),color=RED)
        for (label,digits),color in zip(ear['finger_paths'].items(),route_colors):
            for digit in digits.values():
                trace=digit['samples']
                pts=np.array([r['point_BU'] for r in trace])
                ax.plot(pts[:,1],pts[:,2],color=color,alpha=.55,linewidth=.85)
                hit=pts[[r['shell_margin_BU']<0 or 'overlap' in r['anatomy'].values() for r in trace]]
                if len(hit):
                    ax.scatter(hit[:,1],hit[:,2],color=RED,s=5)
        # Cable paths are plotted separately from the digit sweep.
        pts=np.array([r['point_BU'] for r in ear['cable_paths']['down']['samples']])
        ax.plot(pts[:,1],pts[:,2],color=GOLD,linestyle='--',linewidth=1.4)
    fig.legend(handles=[Line2D([],[],color=c,label=n) for c,n in zip(route_colors,('Straight','Forward','Rearward'))]
               +[Line2D([],[],color=GOLD,ls='--',label='Cable'),Line2D([],[],color=RED,marker='.',ls='',label='Confirmed overlap')],
               loc='lower center',bbox_to_anchor=(.5,.055),ncol=5)
    save(fig,'03-iem-reach','Access after donning / finger and palm paths',
         'Side projection of 3D probes. Shell section is through the IEM center, so visual overlaps alone carry no verdict.')


def vision_plot():
    fig,axes=plt.subplots(2,2,figsize=(10.2,7.4))
    fig.subplots_adjust(top=.85,bottom=.13,left=.10,right=.97,wspace=.33,hspace=.54)
    for ax,(size,row) in zip(axes.flat,DATA.items()):
        l=row['vision']['L']['rays']
        r=row['vision']['R']['rays']
        xy=np.array([(a['yaw'],a['pitch']) for a in l])
        mask=np.array([bool(a['hit']) and bool(b['hit']) for a,b in zip(l,r)])
        for mask_value,color in ((True,RED),(False,GREEN)):
            ax.scatter(*xy[mask==mask_value].T,c=color,s=8,marker='s')
        for pose,marker in (('neutral','*'),('down_20','v')):
            elevation=row['vision']['L']['mixer'][pose]['elevation_deg']
            ax.scatter(0,elevation,marker=marker,color=GOLD,edgecolor='white',s=90,zorder=6)
        ax.set(xlabel='Yaw (°)',ylabel='Elevation (°)',xlim=(-97,97),ylim=(-65,37),
               title=f'{size} mm / {sum(~mask)} directions clear to either eye')
    save(fig,'04-vision','Visibility / both eye positions','Red: blocked for both eyes. Green: at least one eye clear within the ray limit. Gold: mixer directions.')


def tail_plot():
    fig,axes=plt.subplots(2,2,figsize=(9.8,7.8))
    fig.subplots_adjust(top=.86,bottom=.10,left=.10,right=.96,wspace=.31,hspace=.37)
    mid={n:cut(m,0,0) for n,m in DRAW['mesh'].items()}
    for ax,(size,row) in zip(axes.flat,DATA.items()):
        setup(ax,'Y · BU (+ rear)','Z · BU',(-.85,3.65),(-4.4,1.25))
        ax.set_title(f'{size} mm assumption / neutral')
        draw_section(ax,mid,(1,2))
        for n in ('neck','shoulders','upper_back'):
            shape(ax,n,size,(1,2),level=0)
        for k in ('tail/upper_back','chin/neck'):
            for _,r in row['dj_poses']['neutral'][k].get('hits',[]):
                _,y,z=r['helmet_point']
                ax.scatter(y,z,color=RED,marker='x',zorder=6)
    save(fig,'05-tail-shoulder','Tail 02 / neck, shoulders and back',
         'Neutral mid-plane with 3D contact witnesses in projection. Body assumptions are shared across sizes.')


if __name__=='__main__':
    view_specs()
    entry_plot()
    reach_plot()
    vision_plot()
    tail_plot()

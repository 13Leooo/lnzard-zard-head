"""Draw the STEP 2.1 comparison plates."""
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Ellipse
import numpy as np

OUT=Path(__file__).resolve().parent
D=json.loads((OUT/'comparison.json').read_text())
variants=D['variants']
parts=D['guide_590_BU']
labels={'current':'Current','step2':'STEP 2','step21':'STEP 2.1'}
styles=('vertical','rearward_pitch','forward_bias')
INK, BLUE, TEAL, RED, OCHRE = '#253a4f','#3c6695','#007f7c','#b52748','#aa5e1c'
plt.rcParams.update({'font.size':9,'text.color':INK,'axes.labelcolor':INK,
                     'axes.titlecolor':INK,'axes.spines.top':False,'axes.spines.right':False})


def frame(ax,title,xlabel,ylabel,xlim,ylim):
    ax.set(title=title,xlabel=xlabel,ylabel=ylabel,xlim=xlim,ylim=ylim,aspect='equal')
    ax.grid(color='#dfe6ed',linewidth=.55)
    ax.set_axisbelow(True)


def save(fig, name, title, detail):
    fig.text(.065,.965,title,fontsize=19,weight='bold',va='top')
    fig.text(.065,.921,detail,fontsize=9,va='top')
    fig.text(.065,.031,'ZARD HEAD / PHASE 2 / STEP 2.1     ·     Uncalibrated BU     ·     Review only',fontsize=9)
    fig.savefig(OUT/name,dpi=145,facecolor='#fbfcfd')
    plt.close(fig)


def section(ax,variant,cut,axes,names=None):
    for n,rec in D['sections'][variant].items():
        if (names and n not in names) or not rec[cut]:
            continue
        color=OCHRE if n=='ChinArmor04' or n.startswith('Tail02_') else TEAL if n=='FittedDome02' else INK
        ax.add_collection(LineCollection(np.array(rec[cut])[:,:,list(axes)],colors=color,linewidths=1.0))


def ellipse(ax,center,radii,axes,color=BLUE,at=None):
    radii=np.array(radii)
    if at:
        axis,level=at
        u=(level-center[axis])/radii[axis]
        if abs(u)>=1:
            return
        radii=radii*math.sqrt(1-u*u)
    xy=[center[i] for i in axes]
    ax.add_patch(Ellipse(xy,*(2*radii[list(axes)]),edgecolor=color,facecolor=color+'18',linewidth=1))


def sections():
    fig,axs=plt.subplots(2,3,figsize=(13,7.6))
    fig.subplots_adjust(top=.87,bottom=.12,left=.075,right=.98,hspace=.49,wspace=.35)
    c,r=parts['ear_R']
    scale=D['scale_mm_per_BU']
    ear_z=c[2]-3/scale
    bud=(c[0]+r[0]-4/scale,c[1]-5/scale,ear_z)
    for key,(ax0,ax1) in zip(variants,axs.T):
        frame(ax0,labels[key]+' / chin and tail','Y · BU','Z · BU',(-.84,4.45),(-4.35,1.23))
        section(ax0,key,'median',(1,2))
        for n in ('cranium','jaw','neck','shoulders','upper_back'):
            ellipse(ax0,*parts[n],(1,2),at=(0,.001))
        rows=variants[key]['590']['paths']['rearward_pitch']
        witnesses={}
        for row in rows:
            for n,v in row['chin_witnesses'].items():
                witnesses.setdefault((n,v['triangle']),v['point'])
        if witnesses:
            p=np.array(list(witnesses.values()))
            ax0.scatter(p[:,1],p[:,2],marker='x',s=20,color=RED)
        frame(ax1,labels[key]+' / ear section','X · BU','Y · BU',(.68,1.17),(.58,1.45))
        section(ax1,key,'ear',(0,1))
        ellipse(ax1,c,r,(0,1),at=(2,ear_z))
        ellipse(ax1,bud,[10/scale,9/scale,11/scale],(0,1),color=RED)
    save(fig,'01-sections.png','Exterior held / chin, ear and tail sections',
         '590 mm proxy. Red crosses are first chin witnesses by body part and triangle, projected into the median plane.')


def entries():
    fig,axs=plt.subplots(4,3,figsize=(13.2,8.9),sharex=True)
    fig.subplots_adjust(top=.86,bottom=.10,left=.15,right=.98,hspace=.55,wspace=.28)
    keys=[(v,group) for group in ('body','chin','IEM') for v in variants]
    for row,size in zip(axs,variants['current']):
        for col,(ax,path) in enumerate(zip(row,styles)):
            for j,(variant,group) in enumerate(keys):
                trace=variants[variant][size]['paths'][path]
                key='chin_witnesses' if group=='chin' else group
                ts=[100*r['t'] for r in trace if r[key]]
                ax.scatter(ts,[8-j]*len(ts),s=6,marker='s',color=(INK,TEAL,OCHRE)[j%3])
            ax.set(title=f'{size} mm / {path.replace("_"," ")}',xlim=(-2,102),ylim=(-.5,8.5),
                   yticks=range(8,-1,-1),yticklabels=[f'{g} / {labels[v]}' for v,g in keys])
            ax.tick_params(axis='y',labelleft=col==0,labelsize=8)
            ax.grid(axis='x',color='#dfe6ed')
            if ax in axs[-1]:
                ax.set_xlabel('Insertion progress (%)')
    save(fig,'02-entry.png','One-piece entry / three routes',
         'Each mark is a sampled intersection. The 121 sampled poses per line are shared across variants.')


def access():
    fig,axs=plt.subplots(2,3,figsize=(13.1,8.6))
    fig.subplots_adjust(top=.86,bottom=.12,left=.09,right=.98,hspace=.54,wspace=.34)
    for row,size in zip(axs,('590','600')):
        for ax,variant in zip(row,variants):
            x=variants[variant][size]['ear']['full']['R']
            frame(ax,f'{size} mm / {labels[variant]}','Y · BU','Z · BU',(-.27,2.30),(-2.75,.2))
            for route,color in zip(x['finger_trace'],(BLUE,TEAL,OCHRE)):
                for digit in x['finger_trace'][route].values():
                    pts=np.array([r['point_BU'] for r in digit['samples']])
                    ax.plot(pts[:,1],pts[:,2],color=color,alpha=.6,linewidth=.85)
                    hit=pts[[r['shell_margin_BU']<0 for r in digit['samples']]]
                    if len(hit):
                        ax.scatter(hit[:,1],hit[:,2],color=RED,s=6)
            scale=D['scale_mm_per_BU']
            c=parts['ear_R'][0]
            ellipse(ax,(c[0],c[1]-5/scale,c[2]-3/scale),[10/scale,9/scale,11/scale],(1,2),RED)
    save(fig,'03-iem-access.png','Right IEM / finger and palm access',
         'Red marks indicate shell intersections. Lines show straight (blue), front (teal) and rear (ochre) routes in projection.')


def sight():
    fig,axs=plt.subplots(2,3,figsize=(13.3,7.3))
    fig.subplots_adjust(top=.85,bottom=.13,left=.08,right=.98,hspace=.55,wspace=.37)
    for row,test in zip(axs,('full','outer_only_dome')):
        for ax,variant in zip(row,variants):
            data=variants[variant]['590']['sight'][test]
            a,b=(data[n]['rays'] for n in ('L','R'))
            y=np.array([[r['yaw'],r['pitch']] for r in a])
            visible=np.array([not u['hit'] or not v['hit'] for u,v in zip(a,b)])
            for flag,color in ((False,RED),(True,TEAL)):
                ax.scatter(*y[visible==flag].T,s=9,marker='s',color=color)
            e=data['L']['mixer']
            for pose,marker in (('neutral','*'),('down_20','v')):
                ax.scatter(0,e[pose]['elevation_deg'],marker=marker,s=85,color=OCHRE,edgecolor='white',zorder=5)
            ax.set(title=f'{labels[variant]} / {test.replace("_"," ")}',xlim=(-98,98),ylim=(-65,36),
                   xlabel='Yaw (degrees)',ylabel='Elevation (degrees)')
    save(fig,'04-sight.png','590 mm / visual field and direct-path limit',
         'Red: both eyes blocked. Teal: at least one eye clear. Gold: mixer target. Outer-only dome is an analysis limit.')


if __name__=='__main__':
    sections()
    entries()
    access()
    sight()

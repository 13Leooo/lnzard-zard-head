"""Draw comparative interior sections and sampled donning traces for Step 2."""
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Ellipse
import numpy as np

OUT = Path(__file__).resolve().parent
DATA = json.loads((OUT/'comparison.json').read_text())
INK, DOME, CHIN, GUIDE, RING = '#263e52','#38748a','#a35324','#3b609f','#76669d'
plt.rcParams.update({'font.size':9,'text.color':INK,'axes.labelcolor':INK,
                     'axes.titlecolor':INK,'axes.spines.top':False,'axes.spines.right':False})


def setup(ax, title, xlabel, ylabel, xlim, ylim):
    ax.set(title=title,xlabel=xlabel,ylabel=ylabel,xlim=xlim,ylim=ylim,aspect='equal')
    ax.grid(color='#dfe6ed',linewidth=.6)
    ax.set_axisbelow(True)


def section(ax, variant, which, axes):
    for name,record in DATA['sections'][variant].items():
        if record[which]:
            color = {'ChinArmor04':CHIN,'FittedDome02':DOME,'HeadRetentionRing02':RING}.get(name,INK)
            ax.add_collection(LineCollection(np.asarray(record[which])[:,:,list(axes)],
                              colors=color,linewidths=1.5 if color!=INK else .8,alpha=.9))


def ellipse(ax,center,radii,axes,hidden_axis,cut,color):
    local=(cut-center[hidden_axis])/radii[hidden_axis]
    if abs(local)>=1:
        return
    a,b=(2*radii[i]*math.sqrt(1-local*local) for i in axes)
    ax.add_patch(Ellipse([center[i] for i in axes],a,b,facecolor=color+'19',edgecolor=color,linewidth=1))


def anatomy(ax, name, axes, hidden_axis, cut, color=GUIDE):
    center,radii=DATA['guides_590_BU'][name]
    ellipse(ax,center,radii,axes,hidden_axis,cut,color)


def save(fig, name, title, detail):
    fig.text(.06,.968,title,fontsize=20,weight='bold',va='top')
    fig.text(.06,.920,detail,fontsize=9,va='top')
    fig.text(.06,.028,'ZARD HEAD  /  PHASE 2  /  STEP 2   ·   Uncalibrated BU   ·   Review candidate',fontsize=9)
    fig.savefig(OUT/name,dpi=160,facecolor='#fbfcfd')
    plt.close(fig)


def draw_sections():
    fig,axes=plt.subplots(3,2,figsize=(10.3,11.3))
    fig.subplots_adjust(left=.10,right=.97,top=.865,bottom=.10,hspace=.64,wspace=.33)
    scale=DATA['hypothesis_mm_per_BU']
    center,radii=DATA['guides_590_BU']['ear_R']
    ear_z=center[2]-3/scale
    for variant,heading,column in zip(('current','candidate'),('Current','Candidate'),axes.T):
        ax=column[0]
        setup(ax,f'{heading} / median section','Y · BU (+ rear)','Z · BU',(-.85,2.1),(-2.38,1.20))
        section(ax,variant,'median',(1,2))
        for n in ('jaw','neck','cranium','nose'):
            anatomy(ax,n,(1,2),0,.001)
        ax=column[1]
        setup(ax,f'{heading} / chin underside at Z = −1.60','X · BU','Y · BU',(-1.72,1.72),(-.70,1.70))
        section(ax,variant,'underside',(0,1))
        anatomy(ax,'neck',(0,1),2,-1.60)
        ax=column[2]
        setup(ax,f'{heading} / right IEM at Z = {ear_z:.3f}','X · BU','Y · BU',(.65,1.18),(.60,1.42))
        section(ax,variant,'ear',(0,1))
        anatomy(ax,'ear_R',(0,1),2,ear_z)
        bud=(center[0]+radii[0]-4/scale, center[1]-5/scale, ear_z)
        ellipse(ax,bud,[10/scale,9/scale,11/scale],(0,1),2,ear_z,CHIN)
    save(fig,'01-interior-sections.png','Current and candidate / interior sections',
         '590 mm proxy: blue outlines are anatomy; rust is chin or IEM; teal is dome; purple is ring.')


def draw_routes():
    fig,axes=plt.subplots(4,2,figsize=(11.0,9.1),sharex=True)
    fig.subplots_adjust(left=.18,right=.97,top=.85,bottom=.10,wspace=.26,hspace=.55)
    for row,size in zip(axes,DATA['current']):
        for col,(ax,style) in enumerate(zip(row,('vertical','rearward_pitch'))):
            for i,(side,key,color) in enumerate((('current','body',INK),('candidate','body',DOME),
                                                 ('current','chin',CHIN),('candidate','chin','#d18d66'))):
                trace=DATA[side][size]['from_below'][style]
                x=[p['t']*100 for p in trace if p[key]]
                ax.scatter(x,[3-i]*len(x),s=8,marker='s',color=color)
            ax.set(title=f'{size} mm / {style.replace("_"," ")}',xlim=(-2,102),ylim=(-.6,3.6),
                   yticks=(3,2,1,0),yticklabels=('Current / assembly','Candidate / assembly',
                                               'Current / chin','Candidate / chin'))
            ax.tick_params(axis='y',labelleft=col == 0)
            ax.grid(axis='x',color='#dfe6ed')
            if ax in axes[-1]:
                ax.set_xlabel('Insertion progress (%)')
    save(fig,'02-entry-comparison.png','One-piece donning / current and candidate',
         'A mark is a sampled intersection with the body proxy. Each row uses 121 poses per route.')


if __name__=='__main__':
    draw_sections()
    draw_routes()

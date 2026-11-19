"""Make STEP 2.6 comparison figures from diagnostic records."""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Circle
import numpy as np

OUT=Path(__file__).resolve().parent
D=json.loads((OUT/'comparison.json').read_text())
V=D['variants']
INK,BLUE,RED,TEAL,GOLD='#273d54','#3b71a4','#b02545','#067a72','#a85517'
plt.rcParams.update({'text.color':INK,'axes.titlecolor':INK,'axes.spines.top':False,'axes.spines.right':False,'font.size':9})

def save(fig,name,title,desc):
    fig.text(.06,.963,title,fontsize=19,weight='bold',va='top')
    fig.text(.06,.914,desc,fontsize=9,va='top')
    fig.text(.06,.03,'ZARD HEAD / STEP 2.6 · B 1.20× · uncalibrated · approval pending',fontsize=9)
    fig.savefig(OUT/name,dpi=150,facecolor='#fbfcfd')
    plt.close(fig)


def section(ax,scene):
    for n,segments in D['sections'][scene].items():
        if segments:
            ax.add_collection(LineCollection(np.asarray(segments)[:,:,[1,2]],colors=GOLD if n=='ChinArmor04' else TEAL if n=='FittedDome02' else INK,linewidths=1))


def entry():
    fig,axes=plt.subplots(2,4,figsize=(16,8.3))
    fig.subplots_adjust(left=.09,right=.98,top=.85,bottom=.13,hspace=.58,wspace=.38)
    for label,(a,b) in zip(('fixed','inside','edge','tail +20°'),axes.T):
        section(a,label if label in V else 'inside')
        paths=V[label]['entry'] if label in V else D['tail_trial']['entry']
        records=paths['590']
        for key,color in (('rear_pitch',BLUE),('mild_neutral',TEAL),('mild_seated',GOLD)):
            pts=[u for row in records[key] for u in row['chin_points'].values()]
            if pts:
                p=np.asarray(pts)
                a.scatter(p[:,1],p[:,2],s=8,c=color)
        a.set(title=f'{label} / 590 mm chin witnesses',xlabel='Y · BU (+ rear)',ylabel='Z · BU',
              xlim=(-1.0,2.45),ylim=(-2.6,1.4),aspect='equal')
        a.grid(color='#e1e8ef')
        for i,n in enumerate(records):
            for j,size in enumerate(('590','600')):
                trace=paths[size][n]
                t=[row['t']*100 for row in trace if row['parts']]
                b.scatter(t,[i+j*.23]*len(t),s=8,marker='s',c=(BLUE,RED)[j])
        b.set(title='body interference / 590 and 600 mm',xlim=(-2,102),ylim=(2.6,-.35),
              yticks=(.12,1.12,2.12),yticklabels=('Rear pitch','Mild neutral','Mild seated'),xlabel='Path progress (%)')
        b.grid(axis='x',color='#e1e8ef')
    save(fig,'01-entry-and-chin.png','One-piece donning / chin structure alternatives',
         'Upper: projected surface witnesses. Lower: sampled body collisions, blue 590 mm, red 600 mm. IEM removed.')


def ears():
    fig,axes=plt.subplots(2,2,figsize=(10.6,8.6))
    fig.subplots_adjust(left=.11,right=.97,top=.85,bottom=.12,hspace=.55,wspace=.34)
    for row,label in zip(axes,('fixed','ear')):
        for ax,side in zip(row,('L','R')):
            r=V[label]['iem_traces_590'][side]['under_rear' if label=='fixed' else 'ear_side']
            for tr,color in [(d['trace'],BLUE) for d in r['hand'].values()]+[(r['IEM']['compact']['sweep'],TEAL)]:
                p=np.asarray([x['point_BU'] for x in tr['samples']])
                sign=1 if side=='R' else -1
                ax.plot(sign*p[:,0],p[:,2],c=color,linewidth=.9)
                hit=p[[x['shell_margin_BU']<0 or 'overlap' in x['body'].values() for x in tr['samples']]]
                if len(hit):
                    ax.scatter(sign*hit[:,0],hit[:,2],color=RED,s=8)
            ax.set(title=f'590 mm / {side} / {"lower entry" if label=="fixed" else "side opening"}',
                   xlabel='Distance from centerline · BU',ylabel='Z · BU',aspect='equal',
                   xlim=(.63,2.6),ylim=(-2.6,.31))
            ax.grid(color='#e1e8ef')
    save(fig,'02-IEM.png','Left and right / hand and IEM envelopes',
         'Blue: digits/palm. Green: compact IEM. Red: tested shell or body intersection.')


def sight():
    fig,axes=plt.subplots(2,4,figsize=(14.1,6.8))
    fig.subplots_adjust(left=.08,right=.99,top=.86,bottom=.13,wspace=.45,hspace=.54)
    for row,key in zip(axes,('fixed','sight')):
        for ax,size in zip(row,V[key]['vision']):
            sides=V[key]['vision'][size]
            for i,mode in enumerate(('front','mixer','mixer_down20')):
                colors=[TEAL if not a['hit'] or not b['hit'] else RED for a,b in zip(sides['L'][mode],sides['R'][mode])]
                ax.scatter(range(1,10),[i]*9,c=colors,marker='s',s=32)
            ax.set(title=f'{size} mm / {key}',xlim=(0,10),ylim=(2.5,-.5),xticks=(1,5,9),
                   yticks=(0,1,2),yticklabels=('Front','Mixer','Mixer ↓20°'),xlabel='Target')
    save(fig,'03-vision.png','Pupil rays / opaque shell versus optical relief',
         'Green: at least one eye reaches the target. Red: both eyes blocked. Side safety results are in the report.')


def support():
    fig,axes=plt.subplots(1,2,figsize=(9.5,5.8))
    fig.subplots_adjust(left=.12,right=.97,top=.86,bottom=.16,wspace=.39)
    for ax,(name,pads) in zip(axes,D['supports'].items()):
        for label,p in pads.items():
            x,y,z=p['center']
            ax.add_patch(Circle((x,z),p['radius_BU'],edgecolor=TEAL,facecolor='#067a7233'))
            ax.text(x,z+.10,label,ha='center')
        ax.set(title=name,xlim=(-1.3,1.3),ylim=(-.65,1.18),xlabel='X · BU',ylabel='Z · BU',aspect='equal')
        ax.grid(color='#e1e8ef')
    save(fig,'04-support.png','Crown and lateral support reservations',
         'Frontal projection of space markers for fit review, not hardware or mounting details.')


if __name__=='__main__':
    entry()
    ears()
    sight()
    support()

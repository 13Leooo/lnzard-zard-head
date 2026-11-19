"""Generate comparison plates using Blender measurements."""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
import numpy as np

OUT=Path(__file__).resolve().parent
D=json.loads((OUT/'comparison.json').read_text())
PREV=json.loads((OUT.parent/'zard-head-phase2-step2-1-structure'/'comparison.json').read_text())
LABELS={'current':'Current','step21':'STEP 2.1','step22':'STEP 2.2'}
INK, BLUE, TEAL, RED, GOLD = '#27394d','#356794','#0c7e73','#af2545','#ac581d'
plt.rcParams.update({'font.size':9,'axes.titlecolor':INK,'text.color':INK,
                     'axes.spines.top':False,'axes.spines.right':False})


def save(fig,filename,title,detail):
    fig.text(.065,.965,title,fontsize=19,weight='bold',va='top')
    fig.text(.065,.917,detail,fontsize=9,va='top')
    fig.text(.065,.028,'ZARD HEAD / PHASE 2 / STEP 2.2 · Uncalibrated geometry · Review only',fontsize=9)
    fig.savefig(OUT/filename,dpi=150,facecolor='#fbfcfd')
    plt.close(fig)


def paths():
    fig,axs=plt.subplots(4,2,figsize=(11.5,9.5))
    fig.subplots_adjust(left=.16,right=.98,top=.86,bottom=.10,hspace=.55,wspace=.32)
    for size,(a,b) in zip(D['sizes'],axs):
        for variant,color,y in (('current',INK,5),('step21',BLUE,3)):
            for offset,(style,label) in enumerate((('vertical','straight'),('rearward_pitch','rear / pitch'))):
                trace=PREV['variants'][variant][size]['paths'][style]
                a.scatter([r['t']*100 for r in trace if r['body']],
                          [y-offset]*sum(bool(r['body']) for r in trace),c=color,s=8,marker='s')
        for i,(style,label) in enumerate((('vertical','seat path'),('rearward_pitch','rear / pitch'),('forward_bias','front / pitch'),
                                         ('compound_left','compound L'),('compound_right','compound R'))):
            rows=D['sizes'][size]['paths'][style]
            b.scatter([r['t']*100 for r in rows if r['body']],[4-i]*sum(bool(r['body']) for r in rows),c=TEAL,s=8,marker='s')
            b.scatter([r['t']*100 for r in rows if r['IEM']],[3.82-i]*sum(bool(r['IEM']) for r in rows),c=RED,s=8,marker='s')
        a.set(title=f'{size} mm / Current and STEP 2.1',yticks=[5,4,3,2],
              yticklabels=['Current · straight','Current · rear / pitch','2.1 · straight','2.1 · rear / pitch'],ylim=(1.55,5.55))
        b.set(title=f'{size} mm / STEP 2.2',yticks=range(4,-1,-1),
              yticklabels=['Seat path','Rear / pitch','Front / pitch','Compound L','Compound R'],ylim=(-.50,4.52))
        for ax in (a,b):
            ax.set(xlim=(-2,102))
            ax.grid(axis='x',color='#dfe6ed')
            if ax in axs[-1]:
                ax.set_xlabel('Insertion progress (%)')
    save(fig,'01-paths.png','One-piece entry / sampled collisions',
         '121 positions per path. Marks indicate body intersections; red marks on the right are separate IEM intersections.')


def witnesses():
    fig,axs=plt.subplots(1,2,figsize=(11.4,6.8))
    fig.subplots_adjust(left=.10,right=.97,top=.85,bottom=.13,wspace=.32)
    sizes=('590','600')
    for size,ax in zip(sizes,axs):
        dat=D['sizes'][size]
        for name,segments in D['sections'].items():
            if segments:
                color=GOLD if name.startswith('Tail02_') else TEAL if name=='FittedDome02' else INK
                ax.add_collection(LineCollection(np.array(segments)[:,:,[1,2]],color=color,linewidths=.9,alpha=.8))
        for route,color in (('rearward_pitch',BLUE),('compound_left',TEAL),('compound_right',GOLD)):
            rows=dat['paths'][route]
            p=np.asarray([v['head_center'] for v in rows])
            ax.plot(p[:,1],p[:,2],color=color,linewidth=.9,label=route.replace('_',' '))
            for part,mark in (('ChinArmor04','x'),('FittedDome02','+')):
                pts=[v[part]['helmet_point'] for r in rows for v in r['body'].values() if part in v]
                if pts:
                    q=np.asarray(pts)
                    ax.scatter(q[:,1],q[:,2],c=RED,s=13,marker=mark)
        ax.set(title=f'{size} mm / STEP 2.2',xlabel='Y · BU (+ rear)',ylabel='Z · BU',
               xlim=(-1.16,4.16),ylim=(-5.15,1.47),aspect='equal')
        ax.legend(loc='lower right',fontsize=8)
        ax.grid(color='#dfe6ed',linewidth=.5)
    save(fig,'02-contact.png','Chin and dome / contact witnesses',
         'Head-center tracks and projected surface witnesses. Red × = chin, + = dome. 3D collision checks precede projection.')


def hands():
    fig,axs=plt.subplots(2,3,figsize=(13.2,8.6))
    fig.subplots_adjust(left=.07,right=.98,top=.85,bottom=.13,hspace=.55,wspace=.31)
    for size,row in zip(('590','600'),axs):
        for label,ax in zip(('current','step21','step22'),row):
            hand=D['sizes'][size]['hands_'+label]['R']
            for (name,probes),color in zip(hand['paths'].items(),(BLUE,TEAL,GOLD,'#6b58a3')):
                for j,route in enumerate(probes.values()):
                    p=np.asarray([v['point_BU'] for v in route['samples']])
                    ax.plot(p[:,1],p[:,2],linewidth=.85,color=color,alpha=.7,label=name if j==0 else None)
                    hit=p[[v['shell_margin_BU']<0 for v in route['samples']]]
                    if len(hit):
                        ax.scatter(hit[:,1],hit[:,2],s=7,c=RED)
            for mode in hand['withdrawal']:
                p=np.asarray([v['center'] for v in mode['samples']])
                ax.plot(p[:,1],p[:,2],linestyle='--',color=INK,linewidth=1)
            ax.set(title=f'{size} mm / {LABELS[label]}',xlabel='Y · BU',ylabel='Z · BU',
                   xlim=(-.48,2.52),ylim=(-2.9,.28),aspect='equal')
            ax.grid(color='#dfe6ed',linewidth=.5)
    handles,labels=axs[0,0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='lower center',bbox_to_anchor=(.5,.057),ncol=4)
    save(fig,'03-IEM.png','Right ear / access with two fingers and palm',
         'Red dots mark shell intersections for the hand probes. Dashed marks show both IEM withdrawal strokes.')


def vision():
    fig,axs=plt.subplots(2,3,figsize=(13.3,7.2))
    fig.subplots_adjust(left=.07,right=.98,top=.85,bottom=.13,wspace=.34,hspace=.58)
    for size,row in zip(('590','600'),axs):
        for variant,ax in zip(('current','step21','step22'),row):
            eyes=D['sizes'][size]['eyes_'+variant]
            l,r=(eyes[side]['rays'] for side in ('L','R'))
            positions=np.asarray([(yaw,elev) for yaw,elev,_ in l])
            open_dir=np.asarray([a[2] is None or b[2] is None for a,b in zip(l,r)])
            for flag,color in ((True,TEAL),(False,RED)):
                ax.scatter(*positions[open_dir==flag].T,s=8,marker='s',color=color)
            e=eyes['R']
            for label,marker in (('mixer','*'),('mixer_down20','v')):
                dx,dy,dz=np.asarray(e['lines'][label]['target'])-e['eye']
                # Grid is expressed in the local neutral head orientation.
                if variant=='step22':
                    y,z,pitch,yaw=D['sizes'][size]['best']['pose']
                    p,w=np.radians((pitch,yaw))
                    rx=np.array(((1,0,0),(0,np.cos(p),-np.sin(p)),(0,np.sin(p),np.cos(p))))
                    rz=np.array(((np.cos(w),-np.sin(w),0),(np.sin(w),np.cos(w),0),(0,0,1)))
                    dx,dy,dz=(rz@rx).T@np.array((dx,dy,dz))
                ax.scatter(np.degrees(np.arctan2(dx,-dy)),np.degrees(np.arctan2(dz,np.hypot(dx,dy))),
                           marker=marker,color=GOLD,edgecolor='white',s=90,zorder=5)
            ax.set(title=f'{size} mm / {LABELS[variant]}',xlabel='Yaw (°)',ylabel='Elevation (°)',
                   xlim=(-97,97),ylim=(-66,36))
    save(fig,'04-vision.png','Pupil rays and mixer visibility',
         'Red: both eyes blocked. Teal: at least one eye clear. Gold: mixer targets for the right eye.')


if __name__=='__main__':
    paths()
    witnesses()
    hands()
    vision()

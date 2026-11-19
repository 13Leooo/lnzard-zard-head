"""Draw collision traces and ray grids from STEP 2.4 measurements."""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np

ROOT=Path(__file__).resolve().parent
D=json.loads((ROOT/'comparison.json').read_text())
INK, RED, TEAL, BLUE = '#283c50','#b72549','#057f76','#3a6593'
plt.rcParams.update({'text.color':INK,'axes.titlecolor':INK,'axes.spines.top':False,
                     'axes.spines.right':False,'font.size':9})


def save(fig,file,title,sub):
    fig.text(.07,.96,title,fontsize=19,weight='bold',va='top')
    fig.text(.07,.916,sub,fontsize=9,va='top')
    fig.text(.07,.035,'ZARD HEAD / STEP 2.4 · uncalibrated BU · review only',fontsize=9)
    fig.savefig(ROOT/file,dpi=150,facecolor='#fbfcfd')
    plt.close(fig)


def access():
    fig,axes=plt.subplots(2,4,figsize=(14.4,7.4))
    fig.subplots_adjust(top=.84,bottom=.13,left=.06,right=.985,hspace=.52,wspace=.33)
    groups=(D['fixed_ears'],D['ear_trials']['64x76']['tests'])
    for row,group in enumerate(groups):
        for ax,size in zip(axes[row],group):
            side=group[size]['R']
            one=side['under_rear' if row==0 else 'ear_side']
            for trace,color in [(r['trace'],BLUE) for r in one['hand'].values()]+[(one['IEM']['compact']['sweep'],TEAL)]:
                q=np.array([p['point_BU'] for p in trace['samples']])
                ax.plot(q[:,0],q[:,2],color=color,linewidth=1)
                bad=q[[p['shell_margin_BU']<0 or 'overlap' in p['body'].values() for p in trace['samples']]]
                if len(bad):
                    ax.scatter(bad[:,0],bad[:,2],color=RED,s=9)
            title='Lower opening' if row==0 else 'Side opening trial'
            ax.set(title=f'{size} mm / {title}',xlabel='X · BU',ylabel='Z · BU',
                   xlim=(.55,2.5),ylim=(-2.6,.25),aspect='equal')
            ax.grid(color='#dfe6ed')
    save(fig,'01-ear-access.png','Hand and IEM travel / right side',
         'Blue: fingers and palm. Teal: compact IEM envelope. Red: confirmed shell or body interference.')


def sight():
    groups=(D['fixed_vision'],D['sight_trials']['1.0']['tests'])
    fig,axes=plt.subplots(2,4,figsize=(13.7,6.8))
    fig.subplots_adjust(top=.84,bottom=.14,left=.075,right=.98,hspace=.54,wspace=.33)
    for row,group in enumerate(groups):
        for ax,size in zip(axes[row],group):
            for i,n in enumerate(('front','mixer','mixer_down20')):
                left=group[size]['L'][n]
                right=group[size]['R'][n]
                for j,(a,b) in enumerate(zip(left,right)):
                    color=RED if a['hit'] and b['hit'] else TEAL
                    ax.scatter(j,i,c=color,s=65,marker='s')
            label='Protected' if row==0 else 'Sight opening trial'
            ax.set(title=f'{size} mm / {label}',xlim=(-.8,8.8),ylim=(2.5,-.5),
                   xticks=(0,4,8),xticklabels=('1','5','9'),yticks=(0,1,2),
                   yticklabels=('Front','Mixer','Mixer ↓20°'),xlabel='Target')
    save(fig,'02-vision.png','Direct sight / separate target groups',
         'Each row has nine targets. Red: both eyes blocked. Teal: at least one eye reaches the target.')


def entry():
    fig,axes=plt.subplots(2,2,figsize=(10.8,7.7),sharex=True)
    fig.subplots_adjust(top=.85,bottom=.13,left=.17,right=.97,hspace=.48,wspace=.31)
    for ax,(size,paths) in zip(axes.flat,D['entry_without_IEM'].items()):
        for i,(name,trace) in enumerate(paths.items()):
            body=[x['t']*100 for x in trace if x['body']]
            chin=[x['t']*100 for x in trace if any('ChinArmor04' in c for c in x['body'].values())]
            ax.scatter(body,[i]*len(body),color=BLUE,s=9,marker='s')
            ax.scatter(chin,[i]*len(chin),color=RED,s=9,marker='s')
        ax.set(title=f'{size} mm',xlim=(-2,102),ylim=(5.55,-.55),xlabel='Insertion progress (%)',
               yticks=range(6),yticklabels=[s.replace('_',' ') for s in paths])
        ax.grid(axis='x',color='#dfe6ed')
    save(fig,'03-entry.png','One-piece donning and doffing / IEM removed',
         '121 sampled poses per path. Blue: body intersection. Red: chin intersection.')


if __name__=='__main__':
    access()
    sight()
    entry()

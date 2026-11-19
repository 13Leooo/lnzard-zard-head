"""Plot STEP 2.7 ray diagnostics and fit regression."""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
import numpy as np

P=Path(__file__).resolve().parent
D=json.loads((P/'comparison.json').read_text())
INK,RED,BLUE,GREEN='#293d53','#b12347','#3a6e9b','#087d72'
plt.rcParams.update({'text.color':INK,'axes.titlecolor':INK,'axes.spines.top':False,
                     'axes.spines.right':False,'font.size':9})


def save(fig,name,title,desc):
    fig.text(.06,.959,title,fontsize=19,weight='bold',va='top')
    fig.text(.06,.913,desc,fontsize=9,va='top')
    fig.text(.06,.03,'ZARD HEAD / STEP 2.7 · Policy A · B 1.20× · uncalibrated · review only',fontsize=9)
    fig.savefig(P/name,dpi=145,facecolor='#fbfcfd')
    plt.close(fig)


def sight():
    fig,axes=plt.subplots(2,4,figsize=(14,7.8))
    fig.subplots_adjust(left=.09,right=.985,top=.845,bottom=.13,hspace=.52,wspace=.43)
    tests=('fixed','outer_dome_only','dome_omitted_diagnostic','ring_omitted_diagnostic')
    labels=('B complete','Dome outer only','Omit dome','Omit ring')
    fields=('front','mixer','mixer_down20','ring')
    for row,size in zip(axes,('590','600')):
        r=D['results'][size]['selected']['vision']
        for ax,k,title in zip(row,tests,labels):
            for i,n in enumerate(fields):
                ok=[not a['hits'][k] or not b['hits'][k] for a,b in zip(r['L']['rays'][n],r['R']['rays'][n])]
                ax.scatter(range(1,10),[i]*9,c=[GREEN if hit else RED for hit in ok],s=25,marker='s')
            ax.set(title=f'{size} mm / {title}',xlim=(0,10),ylim=(3.5,-.5),xticks=(1,5,9),
              yticks=range(4),yticklabels=('Front','Mixer','Mixer ↓20°','Eye ring'),xlabel='Target')
    save(fig,'01-sight-layers.png','Policy A / sight lines and occluding layers',
         'Red: both sides blocked. Green: at least one eye has a clear sample. Omitted layers are ray-only diagnostics.')


def fit():
    fig,axes=plt.subplots(2,2,figsize=(11,7.7))
    fig.subplots_adjust(left=.15,right=.97,top=.84,bottom=.13,hspace=.52,wspace=.36)
    for (a,b),size in zip(axes,('590','600')):
        result=D['results'][size]
        names=[]
        for i,(mode,key,test) in enumerate((('nominal','entry_fixed','mild'),('selected','entry_fixed','mild'),
          ('nominal','entry_combo','mild'),('selected','entry_combo','mild'))):
            vals=[r['t']*100 for r in result[mode][key][test] if r['contacts']]
            a.scatter(vals,[i]*len(vals),s=9,color=RED,marker='s')
            names.append(('Fixed' if key=='entry_fixed' else 'Chin + tail')+' / '+mode)
        a.set(title=f'{size} mm / entry body interference',xlim=(-2,102),ylim=(3.65,-.65),
              yticks=range(4),yticklabels=names,xlabel='Insertion progress (%)')
        a.grid(axis='x',color='#e1e8ef')
        for side,color in (('L',BLUE),('R',GREEN)):
            for mode,line in (('nominal','--'),('selected','-')):
                trace=result[mode]['IEM'][side]['rear']['IEM_trace']['samples']
                p=np.array([v['point_BU'] for v in trace])
                b.plot(p[:,1],p[:,2],line,color=color,linewidth=.8)
                hit=p[[x['shell_margin_BU']<0 or 'overlap' in x['body'].values() for x in trace]]
                if len(hit):
                    b.scatter(hit[:,1],hit[:,2],s=8,color=RED)
        b.set(title=f'{size} mm / lower rear IEM path',xlim=(.4,1.9),ylim=(-2.45,.12),
              xlabel='Y · BU (+ rear)',ylabel='Z · BU',aspect='equal')
        b.grid(color='#e1e8ef')
    save(fig,'02-fit-regression.png','Seated position / entry and IEM trade-offs',
         'Left: body intersections. Right: left and right IEM envelopes. Dashed: nominal. Solid: sight-favored pose.')


if __name__=='__main__':
    sight()
    fit()

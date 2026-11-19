"""Make render contact sheets and diagnostic plots."""
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Ellipse
import numpy as np
from PIL import Image,ImageDraw,ImageFont

ROOT=Path(__file__).resolve().parent
D=json.loads((ROOT/'comparison.json').read_text())
R=D['results']
INK,RED,BLUE,GREEN,GOLD='#293d50','#ad2147','#346d9b','#087c76','#9a561b'
plt.rcParams.update({'text.color':INK,'axes.titlecolor':INK,'axes.spines.top':False,'axes.spines.right':False})

def render_sheets(src):
    font=ImageFont.truetype('DejaVuSans.ttf',21)
    small=ImageFont.truetype('DejaVuSans.ttf',15)
    for mode,title in (('front','Front'),('side','Right side'),('rear','Rear')):
        plate=Image.new('RGB',(1600,535),'#eef3f6')
        draw=ImageDraw.Draw(plate)
        draw.text((20,14),f'{title} / same orthographic scale',font=font,fill=INK)
        for i,k in enumerate(R):
            img=Image.open(src/f'{mode}-{k}.png').convert('RGB')
            img.thumbnail((387,435),Image.Resampling.LANCZOS)
            x=i*400+(400-img.width)//2
            plate.paste(img,(x,54))
            draw.text((i*400+19,496),f'{k}   {R[k]["factor"]:.2f}×',font=small,fill=INK)
        plate.save(ROOT/f'{mode}-comparison.png')


def save(fig,name,title,desc):
    fig.text(.06,.965,title,fontsize=19,weight='bold',va='top')
    fig.text(.06,.92,desc,fontsize=9,va='top')
    fig.text(.06,.028,'ZARD HEAD / STEP 2.5 · Uncalibrated geometry · Review only',fontsize=9)
    fig.savefig(ROOT/name,dpi=145,facecolor='#fbfcfd')
    plt.close(fig)


def internal():
    fig,axes=plt.subplots(2,4,figsize=(14.5,8.1))
    fig.subplots_adjust(top=.85,bottom=.12,left=.075,right=.98,hspace=.52,wspace=.42)
    for k,(a,b) in zip(R,axes.T):
        dat=R[k]
        for n,segments in dat['sections'].items():
            if segments:
                color=GOLD if n.startswith('Tail02_') else GREEN if n=='FittedDome02' else INK
                a.add_collection(LineCollection(np.asarray(segments)[:,:,[1,2]],colors=color,linewidths=.7))
        c,r=dat['internal']['600']['head_box_BU']
        a.add_patch(Ellipse((c[1],c[2]),2*r[1],2*r[2],facecolor='#346d9b20',edgecolor=BLUE))
        a.set(title=f'{k} / 600 mm head',xlim=(-1.9,4.8),ylim=(-4.9,1.9),aspect='equal',xlabel='Y · BU',ylabel='Z · BU')
        a.grid(color='#dfe6ed')
        data=dat['ear_trace_590R']
        for trace,c in [(v['trace'],BLUE) for v in data['hand'].values()]+[(data['IEM']['compact']['sweep'],GREEN)]:
            p=np.array([v['point_BU'] for v in trace['samples']])
            b.plot(p[:,1],p[:,2],color=c,linewidth=.8)
            bad=p[[v['shell_margin_BU']<0 or 'overlap' in v['body'].values() for v in trace['samples']]]
            if len(bad):
                b.scatter(bad[:,1],bad[:,2],color=RED,s=7)
        b.set(title=f'{k} / 590 mm right IEM',xlim=(-.15,2.24),ylim=(-2.65,.14),aspect='equal',xlabel='Y · BU',ylabel='Z · BU')
        b.grid(color='#dfe6ed')
    save(fig,'internal-and-iem.png','Fixed head / scaled shell and lower IEM travel',
         'Blue: head or hand probes. Green: dome above, IEM below. Red: sampled body or shell intersection.')


def paths():
    fig,axes=plt.subplots(2,4,figsize=(14.8,7.4))
    fig.subplots_adjust(top=.85,bottom=.13,left=.12,right=.98,hspace=.53,wspace=.35)
    for k,(a,b) in zip(R,axes.T):
        dat=R[k]
        record=dat['entry']['590']
        for i,(name,route) in enumerate(record.items()):
            any_hit=[r['t']*100 for r in route if r['hit']]
            chin=[r['t']*100 for r in route if any('ChinArmor04' in x for x in r['hit'].values())]
            a.scatter(any_hit,[i]*len(any_hit),s=8,color=BLUE,marker='s')
            a.scatter(chin,[i]*len(chin),s=8,color=RED,marker='s')
        a.set(title=f'{k} / IEM-free entry',xlim=(-2,102),ylim=(4.55,-.55),xlabel='Progress (%)',
              yticks=range(5),yticklabels=[n.replace('_',' ') for n in record])
        a.grid(axis='x',color='#dfe6ed')
        for i,label in enumerate(('front','mixer','mixer_down20')):
            left,right=(dat['vision']['590'][side][label] for side in ('L','R'))
            colors=[RED if a['hit'] and b['hit'] else GREEN for a,b in zip(left,right)]
            b.scatter(range(1,10),[i]*9,c=colors,marker='s',s=25)
        b.set(title=f'{k} / direct vision',xlim=(0,10),ylim=(2.45,-.45),yticks=(0,1,2),
              yticklabels=('Front','Mixer','Mixer ↓20°'),xlabel='Target',xticks=(1,5,9))
    save(fig,'entry-and-vision.png','590 mm / donning and sight comparison',
         'Top red: chin interference. Bottom red: both eyes blocked; green: at least one eye clear.')


if __name__=='__main__':
    internal()
    paths()
    render_sheets(Path(sys.argv[1]))

"""Create STEP 2.12 plots directly from the evaluated path samples."""
from collections import Counter
import gzip
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parent
with gzip.open(ROOT/'analysis.json.gz','rt') as f:
    DATA=json.load(f)

BG,FG,DIM='#141e29','#f3f8fb','#b1c2cf'
CYAN,RED,AMBER='#63dfd0','#f27686','#ffc077'


def text(draw,xy,value,size=17,color=FG,bold=False):
    font='/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf'
    draw.text(xy,value,fill=color,font=ImageFont.truetype(font,size))


def page(title,sub,height):
    im=Image.new('RGB',(1300,height),BG)
    draw=ImageDraw.Draw(im)
    text(draw,(26,20),title,31,bold=True)
    text(draw,(27,64),sub,17,DIM)
    return im,draw


def motion():
    im,d=page('STEP 2.12  |  Insertion and reverse removal',
              '590 mm virtual head. Curves are the continuous path evaluated at 121 poses in the fixed frame-1 shell.',752)
    rows=[('Baseline / mild',DATA['paths']['baseline']['590']['mild']),
          ('A2 / stock ring',DATA['paths']['A2']['590']['selected']),
          ('Integrated / released',DATA['paths']['integrated']['590']['selected'])]
    for i,(label,record) in enumerate(rows):
        x=26+422*i
        text(d,(x,110),label,21,bold=True)
        top=155
        d.rectangle((x,top,x+402,top+414),fill='#203141')
        def pix(p):
            return (x+170+130*(p[1]-1),top+60+60*(-p[2]))
        for z in (0,-2,-4,-6):
            py=pix((0,0,z))[1]
            d.line((x+18,py,x+383,py),fill='#425568')
            text(d,(x+20,py-18),f'Z {z:+d} BU',13,DIM)
        samples=record['samples']
        d.line([pix(r['head']) for r in samples],fill=CYAN,width=3)
        for r in samples:
            u,v=pix(r['head'])
            body=bool(r['contacts'])
            accessory=bool(r.get('iem') or any(r.get('cable',{}).values()))
            if body or accessory:
                c=RED if body else AMBER
                d.ellipse((u-3,v-3,u+3,v+3),fill=c)
        bs=record['body_blocked']
        ii=record['body_IEM_cable_blocked']
        text(d,(x,586),f'Body contact      {bs}/121',17)
        text(d,(x,613),f'Body / IEM / lead contact      {ii}/121',17)
        parts=Counter(n for r in samples for values in r['contacts'].values() for n in values)
        if parts:
            text(d,(x,640),'Top witness: '+parts.most_common(1)[0][0],15,DIM)
    alternate=json.loads((ROOT/'A-path-refinement.json').read_text())
    count=alternate['separate_rigid_cable_samples_A2']['closer']['body_IEM_cable_blocked']
    text(d,(27,675),f'A2 with the closer lead route: {count}/121 contact poses. The plots above use the original rear lead.',16,DIM)
    for x,color,label in ((27,CYAN,'Head center path'),(350,RED,'Body contact'),(672,AMBER,'IEM or cable contact only')):
        d.rectangle((x,707,x+18,723),fill=color)
        text(d,(x+25,706),label,16)
    im.save(ROOT/'01-insertion-removal.png')


def supports():
    im,d=page('STEP 2.12  |  Adjustable retention concept',
              '590 mm geometry from the comparison scene. Pads are shown in their unloaded seated locations.',714)
    pads=DATA['retention']['590']['dimensions']
    for x,axes,title in ((28,(0,2),'Front projection / X, Z'),(669,(1,2),'Side projection / Y, Z')):
        y=134
        d.rectangle((x,y,x+603,y+448),fill='#203141')
        text(d,(x+16,y+16),title,21,bold=True)
        def pixel(p):
            mid=0 if axes[0]==0 else .95
            return (x+300+215*(p[axes[0]]-mid),y+275-215*p[axes[1]])
        for k,row in pads.items():
            if k=='release':
                a,b=map(pixel,(row['center'],row['tip']))
                d.line((*a,*b),fill=AMBER,width=6)
                d.ellipse((a[0]-10,a[1]-10,a[0]+10,a[1]+10),fill=AMBER)
                continue
            c=pixel(row['pad'])
            a,b=map(pixel,(row['slider_start'],row['slider_end']))
            radius=215*row['radius_BU']
            d.ellipse((c[0]-radius,c[1]-radius,c[0]+radius,c[1]+radius),fill=CYAN)
            d.line((*a,*b),fill='#c3d2db',width=7)
        text(d,(x+17,y+413),'Crown and both temple components are movable modules.',15,DIM)
    for x,color,label in ((28,CYAN,'Pads'),(243,'#c3d2db','Slider axis'),(467,AMBER,'Release pull / buckle')):
        d.rectangle((x,622,x+18,639),fill=color)
        text(d,(x+24,621),label,16)
    text(d,(28,665),'Webbing geometry and all four sizes are available in the Blender scene. Force and compression are untested.',16,DIM)
    im.save(ROOT/'02-retention.png')


def iem():
    im,d=page('STEP 2.12  |  Bilateral IEM access',
              '590 mm, rear route after putting on the helmet. Lines are probe center paths, red marks are first shell hits.',755)
    cols={'IEM':'#6fdd9b','finger_front':'#6da6f2','finger_back':'#91c7ff',
          'palm':'#c58ef4','seated_cable':AMBER}
    for i,(key,label) in enumerate((('baseline','Baseline'),('C1','C1 inner ear relief'),('C2_released','C2 cassette absent'))):
        x=26+422*i
        text(d,(x,109),label,20,bold=True)
        for j,side in enumerate(('L','R')):
            y=153+250*j
            r=DATA['IEM_590'][key][side]['routes']['rear']
            canvas=Image.new('RGB',(402,224),'#203141')
            c=ImageDraw.Draw(canvas)
            text(c,(14,13),side+' ear   (side projection)',15,DIM)
            def pixel(p):
                return (117+126*(p[1]-.96),47-55*p[2])
            for mode,pts in r['geometry'].items():
                c.line([pixel(p) for p in pts],fill=cols[mode],width=3)
                h=r['first_shell_hits'][mode]
                if h:
                    px,py=pixel(h['shell_point_BU'])
                    c.ellipse((px-4,py-4,px+4,py+4),fill=RED)
            text(c,(15,198),f"IEM / palm shell-contact samples: {r['scores']['IEM'][0]} / {r['scores']['palm'][0]}",15)
            im.paste(canvas,(x,y))
    for i,(name,color) in enumerate(cols.items()):
        x=26+i*251
        d.rectangle((x,699,x+18,716),fill=color)
        text(d,(x+24,698),name.replace('_',' '),16)
    im.save(ROOT/'03-iem-paths.png')


motion()
supports()
iem()

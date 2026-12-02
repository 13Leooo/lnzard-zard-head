"""Compose review plates and ray-sampling maps with Pillow."""
from collections import Counter
import gzip
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
DATA = json.loads(gzip.decompress((OUT/'analysis.json.gz').read_bytes()))
RENDERS = Path(sys.argv[1])
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
BOLD = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
BG, INK, SUB = '#121923', '#eef2f5', '#b5c2cd'
COLORS = {'M':'#52ddab','.':'#edb748','#':'#293747'}


def draw_text(draw, xy, text, size, fill=INK, bold=False):
    draw.text(xy,text,font=ImageFont.truetype(BOLD if bold else FONT,size),fill=fill)


def canvas(w,h,title,description):
    im = Image.new('RGB',(w,h),BG)
    draw = ImageDraw.Draw(im)
    draw_text(draw,(24,18),title,29,bold=True)
    draw_text(draw,(24,58),description,17,SUB)
    return im,draw


def render_plate(outfile,title,description,views):
    width,height = 470,411
    im,d = canvas(3*(width+12)+36,140+len(views)*(height+57),title,description)
    for row,(view,label) in enumerate(views):
        y = 94+row*(height+57)
        draw_text(d,(24,y),label,18,SUB)
        for i,(key,spec) in enumerate(DATA['designs'].items()):
            x = 24+i*(width+12)
            with Image.open(RENDERS/f'{key}-{view}.png') as src:
                im.paste(src.convert('RGB').resize((width,height),Image.Resampling.LANCZOS),(x,y+27))
            draw_text(d,(x+10,y+height+33),f"{key}  {spec['name']}",16,bold=True)
    im.save(OUT/outfile)


render_plate('01-exterior.png','STEP 2.9  |  Exterior comparison',
             'Same B (1.20×) exterior, same render lighting and camera per row.',
             [('front','Front'),('side','Right side')])
render_plate('02-interior-and-mesh.png','STEP 2.9  |  Interior and insert',
             'Interior camera placed under the dome to show construction; see the ray maps for pupil sight.',
             [('inside','Inside construction view'),('detail','Mesh detail, no added interior light'),
              ('spill','Same detail with simulated interior light and a neutral witness')])


def angular_maps():
    im,d = canvas(1340,780,'STEP 2.9  |  Direct sight from virtual pupils',
                  '590 mm proxy. L/R union at 1° spacing, fixed helmet axes. Isolated pixels do not establish continuous sight.')
    for i,(label,eyes) in enumerate(DATA['grid']['maps'].items()):
        y = 122+i*199
        draw_text(d,(24,y+21),label.replace('_',' '),17,bold=True)
        for j,key in enumerate(('A','B','C','open_insert')):
            x = 152+j*292
            a,b = eyes['L'][key],eyes['R'][key]
            mask = Image.new('RGB',(201,101))
            pixels = [COLORS['M' if 'M' in (p,q) else '.' if '.' in (p,q) else '#']
                      for r,s in zip(a[::-1],b[::-1]) for p,q in zip(r,s)]
            mask.putdata([tuple(bytes.fromhex(p[1:])) for p in pixels])
            im.paste(mask.resize((278,140),Image.Resampling.NEAREST),(x,y))
            if i==0:
                draw_text(d,(x,96),key if j<3 else 'Open insert control',18,bold=True)
            d.line((x+139,y,x+139,y+140),fill='#718396',width=1)
            d.line((x,y+28,x+278,y+28),fill='#718396',width=1)
            draw_text(d,(x,y+146),'−100°',14,SUB)
            draw_text(d,(x+120,y+146),'0°',14,SUB)
            draw_text(d,(x+224,y+146),'+100°',14,SUB)
        draw_text(d,(104,y),'+20°',12,SUB)
        draw_text(d,(110,y+21),'0°',12,SUB)
        draw_text(d,(103,y+123),'−80°',12,SUB)
    for x,color,label in ((24,'M','Through mouth'),(240,'.','Through elsewhere'),(480,'#','Blocked')):
        d.rectangle((x,742,x+18,760),fill=COLORS[color])
        draw_text(d,(x+26,741),label,15)
    im.save(OUT/'03-field-of-view.png')


def mixer_maps():
    im,d = canvas(1310,710,'STEP 2.9  |  Mixer targets, both pupils',
                  '590 mm neutral at fixed mock controls. Each tile is one sampled target, not one physical control.')
    for j,key in enumerate(('A','B','C','open_insert')):
        x = 187+j*274
        draw_text(d,(x,101),key if j<3 else 'Open insert control',18,bold=True)
        for i,field in enumerate(('faders','knobs','display')):
            y = 137+i*169
            if j==0:
                draw_text(d,(24,y+39),field.capitalize(),20,bold=True)
            subject = DATA['task_rays']['590']['neutral']
            count = Counter()
            for k,(left,right) in enumerate(zip(subject['L']['fields'][field],subject['R']['fields'][field])):
                eyes = sum(r['open_insert_control'] if key=='open_insert'
                           else r['variants'][key]['status']=='mouth' for r in (left,right))
                count[eyes] += 1
                dx,dy = divmod(k,13)
                color = ('#293747','#359a93','#9aefc1')[eyes]
                d.rectangle((x+15*dx,y+10*dy,x+15*dx+12,y+10*dy+7),fill=color)
            draw_text(d,(x,y+135),f"{count[1]+count[2]}/221 one or both eyes",15,SUB)
    for x,color,label in ((24,'#293747','No eye'),(210,'#359a93','One eye'),(410,'#9aefc1','Both eyes')):
        d.rectangle((x,665,x+18,683),fill=color)
        draw_text(d,(x+26,664),label,15)
    im.save(OUT/'04-mixer-samples.png')


angular_maps()
mixer_maps()


def first_hit_plate():
    """Project the representative right-pupil sight lines and clipped ends."""
    im,d = canvas(1360,670,'STEP 2.9  |  First obstructions',
                  '590 mm neutral, right pupil, C. Orthographic projections in BU. Only one example per target family.')
    subject = DATA['task_rays']['590']['neutral']['R']
    fields = subject['fields']
    eye = subject['pupil']
    records = []
    for name in ('front','left45','right45','faders','knobs','display'):
        samples = fields[name]
        chosen = [r for r in samples if r['variants']['C']['status']=='mouth']
        record = (chosen or samples)[len(chosen or samples)//2]
        state = record['variants']['C']
        hit = state['first']
        records.append((name,record['target'],hit,record['mouth_gates'][0]))
    palette = ['#f06d81','#e5a0b2','#ff9d6c','#56dfa9','#70c6ff','#e9cd65']
    for x,axes,title in ((26,(1,2),'Side projection / Y, Z'),(702,(0,1),'Plan projection / X, Y')):
        y=124
        d.rectangle((x,y,x+632,y+360),fill='#1b2634')
        draw_text(d,(x+15,y+9),title,18,bold=True)
        if axes==(1,2):
            h0,h1=-5.4,.5
            v0,v1=-4.9,.4
        else:
            h0,h1=-1.75,1.75
            v0,v1=-5.4,.6
        def pixel(point):
            h,v=(point[i] for i in axes)
            return (x+38+570*(h-h0)/(h1-h0),y+323-270*(v-v0)/(v1-v0))
        for idx,(name,target,hit,gate) in enumerate(records):
            stop = hit['point'] if hit else target
            color = palette[idx]
            d.line((*pixel(eye),*pixel(stop)),fill=color,width=3)
            u,v=pixel(stop)
            d.ellipse((u-4,v-4,u+4,v+4),fill=color)
            if not hit and gate:
                u,v=pixel(gate[1])
                d.rectangle((u-4,v-4,u+4,v+4),outline=color,width=2)
        u,v=pixel(eye)
        d.ellipse((u-6,v-6,u+6,v+6),fill='#59eff4')
    for i,(name,target,hit,gate) in enumerate(records):
        x=26+(i%3)*445
        y=510+(i//3)*43
        d.rectangle((x,y+3,x+15,y+18),fill=palette[i])
        label = hit['part'] if hit else 'via mouth to target'
        draw_text(d,(x+23,y),f'{name}: {label}',17)
    draw_text(d,(26,621),'Cyan: pupil. Squares: outer mouth crossings. Dots: first hit or, for a clear ray, target.',17,SUB)
    im.save(OUT/'05-first-hits.png')


first_hit_plate()

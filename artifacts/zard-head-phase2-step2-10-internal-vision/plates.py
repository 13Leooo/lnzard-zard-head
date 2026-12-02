"""Produce stand-alone sight-count and layered-occlusion review plates."""
import gzip
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
DATA = json.loads((OUT/'summary.json').read_text())
COLORS = {'baseline':'#97a9bd','A':'#52dcb2','B':'#efad77','C':'#ad99ff'}
BACKGROUND, INK, MUTED = '#111923','#eef4fa','#aabcc9'


def text(draw,xy,value,size=18,color=INK,bold=False):
    font = '/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf'
    draw.text(xy,value,font=ImageFont.truetype(font,size),fill=color)


def header(title,description,height):
    image = Image.new('RGB',(1270,height),BACKGROUND)
    draw = ImageDraw.Draw(image)
    text(draw,(28,19),title,31,bold=True)
    text(draw,(29,62),description,17,MUTED)
    return image,draw


def visibility():
    image,draw = header('STEP 2.10  |  590 mm sight comparison',
        'Mock mixer targets held fixed. Bars show real woven-mouth passage. Tick: insert omitted.',610)
    data = DATA['counts']['590']
    labels = ('Baseline','A   Pupil placement','B   Inner relief','C   Pad relocation')
    for panel,(field,name) in enumerate((('faders','Faders'),('knobs','Knobs'),('display','Display'))):
        x = 220+panel*339
        text(draw,(x,105),name,22,bold=True)
        draw.rectangle((x,152,x+280,410),fill='#1c2937')
        for row,key in enumerate(COLORS):
            y = 168+row*58
            if panel==0:
                text(draw,(28,y+6),labels[row],17,COLORS[key],True)
            result = data[key]['woven'][field].get('mouth',0)
            ideal = data[key]['ideal'][field].get('mouth',0)
            draw.rectangle((x,y,x+280*result/442,y+24),fill=COLORS[key])
            pos = x+min(279,280*ideal/442)
            draw.line((pos,y-3,pos,y+27),fill='#f4f7fb',width=2)
            text(draw,(x+5,y+27),f'{result} / 442   (open {ideal})',15,MUTED)
        text(draw,(x,423),'0',15,MUTED)
        text(draw,(x+245,423),'442 rays',15,MUTED)
    draw.rectangle((28,470,1240,560),fill='#203044')
    stage = [data[k]['ideal']['front'].get('blocked',0) for k in COLORS]
    level = [sum(data[k]['ideal']['level_'+f].get('blocked',0)
                 for f in ('left45','right45','left90','right90')) for k in COLORS]
    assert stage==[18]*4 and level==[8]*4
    text(draw,(44,487),'Front stage: 18 / 18 blocked     |     Level left/right: 8 / 8 blocked',21,bold=True)
    text(draw,(44,523),'590 mm, every variant, even with the woven insert removed.',16,MUTED)
    image.save(OUT/'01-visibility.png')


def occlusion():
    image,draw = header('STEP 2.10  |  Ordered collision points',
        '590 mm neutral, right pupil. Rays are extended analytically past the first hit to identify later blockers.',780)
    with gzip.open(OUT/'rays.json.gz','rt') as fp:
        d = json.load(fp)['590']['baseline']['R']
    colors = {'dome_inner':'#ef657a','dome_outer':'#ffac67','dome_rim':'#d5b0ff',
              'CentralArmor':'#65caed','RightWedgeArmor':'#8ebffa','woven_insert':'#75d9a4'}
    for row,field in enumerate(('front','level_right45','level_right90','faders','knobs','display')):
        records = d['fields'][field]
        record = records[len(records)//2]
        y = 142+92*row
        text(draw,(28,y-12),field.replace('level_','Level ').replace('right','right ').capitalize(),18,bold=True)
        draw.line((208,y,1173,y),fill='#46596c',width=2)
        draw.ellipse((202,y-6,214,y+6),fill='#57e3ef')
        groups = []
        for idx,hit in enumerate(record['hits']):
            x = 208+min(950,440*hit['d'])
            col = colors.get(hit['part'],'#c9b7eb')
            draw.line((x,y,x,y-21 if idx%2==0 else y+22),fill=col,width=2)
            draw.ellipse((x-4,y-4,x+4,y+4),fill=col)
            groups.append(f'{idx+1}. {hit["part"]} {hit["d"]:.3f}')
        line = '   ·   '.join(groups) if groups else 'Geometrically clear to target'
        text(draw,(208,y+44),line,15,MUTED)
    text(draw,(28,720),'Cyan: pupil. Distance from pupil in BU; marks after the first impact are occluded.',16,MUTED)
    image.save(OUT/'02-occlusion-stack.png')


visibility()
occlusion()

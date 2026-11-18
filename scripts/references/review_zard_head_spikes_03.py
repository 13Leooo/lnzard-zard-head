"""Compose prototype 03 panels and the same-camera 02/03 comparison."""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT=Path(__file__).resolve().parents[2]/'artifacts/zard-head-spikes-03'
FONT=ImageFont.load_default(size=21)
BG='#e6ebed'


def board(name, items, cols, size):
    rows=(len(items)+cols-1)//cols
    row_height=size+45
    image=Image.new('RGB',(cols*size,rows*row_height),BG)
    draw=ImageDraw.Draw(image)
    for i,(shot,label) in enumerate(items):
        x,y=i%cols*size,i//cols*row_height
        draw.text((x+12,y+7),label,fill='#172d39',font=FONT)
        with Image.open(OUT/(shot+'.png')) as source:
            assert source.size==(720,720)
            pic=source.convert('RGBA').resize((size,size),Image.Resampling.LANCZOS)
            image.paste(pic,(x,y+40),pic)
    image.save(OUT/(name+'.png'))


if __name__=='__main__':
    old=json.loads((OUT/'cameras-02.json').read_text())
    new=json.loads((OUT/'cameras-03.json').read_text())
    assert {k:new[k] for k in old}==old
    board('unlit-views', [('off-front','Front'),('off-right','Right'),('off-left','Left'),
        ('off-rear','Rear'),('off-oblique','45-degree oblique'),('panel-front','Panels only / front'),
        ('panel-side','Panels only / true side')],4,420)
    board('emission-views',[('on-front','Orange emission / front'),
        ('on-oblique','Orange emission / 45 degrees'),('on-dark','Dark scene / glow')],3,500)
    board('02-vs-03',[('02-front','02 / solid triangles / front'),('off-front','03 / flat panels / front'),
        ('02-oblique','02 / solid triangles / 45 degrees'),('off-oblique','03 / flat panels / 45 degrees')],2,600)

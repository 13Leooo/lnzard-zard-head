"""Compose prototype 06 panels and the same-camera 05/06 comparison."""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT=Path(__file__).resolve().parents[2]/'artifacts/zard-head-spikes-06'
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
    old=json.loads((OUT/'cameras-05.json').read_text())
    new=json.loads((OUT/'cameras-06.json').read_text())
    assert {k:new[k] for k in old}==old
    board('review-views',[('off-front','Front'),('off-right','Right'),('off-left','Left'),
        ('off-rear','Rear'),('off-oblique','45-degree oblique'),('on-dark','Dark / orange emission')],3,480)
    board('05-vs-06',[('05-front','05 / front'),('off-front','06 / front'),
        ('05-right','05 / right'),('off-right','06 / right'),
        ('05-oblique','05 / 45 degrees'),('off-oblique','06 / 45 degrees'),
        ('05-close','05 / pillars'),('connections','06 / directly seated')],2,520)

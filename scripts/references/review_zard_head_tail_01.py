"""Compose all nine static renders into review boards."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT=Path(__file__).resolve().parents[2]/'artifacts/zard-head-tail-01'
BG='#e6ebed'
FONT=ImageFont.load_default(size=23)


def board(name, views):
    size=475
    row=size+44
    sheet=Image.new('RGB',(size*3,row*((len(views)+2)//3)),BG)
    draw=ImageDraw.Draw(sheet)
    for i,(shot,title) in enumerate(views):
        x,y=i%3*size,i//3*row
        draw.text((x+13,y+8),title,fill='#182e39',font=FONT)
        with Image.open(OUT/(shot+'.png')) as source:
            assert source.size==(840,840)
            pic=source.convert('RGBA').resize((size,size),Image.Resampling.LANCZOS)
            sheet.paste(pic,(x,y+43),pic)
    sheet.save(OUT/(name+'.png'))


if __name__=='__main__':
    board('review-views',[('front','Front'),('right','True right'),('left','True left'),
        ('rear','Rear'),('oblique','45-degree oblique'),('connection','Rear / close-up')])
    board('tail-and-fit',[('tail-only','Hose only'),('worn-rear','Body proxy / rear'),
        ('worn-side','Body proxy / side')])

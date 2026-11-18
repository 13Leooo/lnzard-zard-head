"""Compose five assembled views and one isolated view for the appearance review."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[2]/'artifacts/zard-head-spikes-01'
VIEWS = [('front','Front'),('right','True right'),('left','True left'),
         ('rear','True rear'),('oblique-right','45-degree oblique'),('spikes-only','Six isolated spikes')]
BG = '#e6ebed'


def main():
    board = Image.new('RGB',(1440,1010),BG)
    draw = ImageDraw.Draw(board)
    font = ImageFont.load_default(size=22)
    for i,(view,label) in enumerate(VIEWS):
        x,y = i%3*480,i//3*505
        with Image.open(OUT/(view+'.png')) as img:
            assert img.size == (720,720)
            pic=img.convert('RGBA').resize((455,455),Image.Resampling.LANCZOS)
        board.paste(pic,(x+12,y+35),pic)
        draw.text((x+12,y+7),label,fill='#172d39',font=font)
    board.save(OUT/'review-views.png')


if __name__ == '__main__':
    main()

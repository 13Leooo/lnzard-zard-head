"""Assemble the requested stills and a hand-traced reference comparison."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT=Path(__file__).resolve().parents[2]/'artifacts/zard-head-tail-02'
BG='#e6ebed'
INK='#182e39'
FONT=ImageFont.load_default(size=23)


def shot(name, size):
    with Image.open(OUT/(name+'.png')) as source:
        assert source.size==(840,840)
        return source.convert('RGBA').resize((size,size),Image.Resampling.LANCZOS)


def board(name, items):
    size=475
    row=size+44
    sheet=Image.new('RGB',(size*3,row*((len(items)+2)//3)),BG)
    draw=ImageDraw.Draw(sheet)
    for i,(view,title) in enumerate(items):
        x,y=i%3*size,i//3*row
        draw.text((x+13,y+8),title,fill=INK,font=FONT)
        pic=shot(view,size)
        sheet.paste(pic,(x,y+43),pic)
    sheet.save(OUT/(name+'.png'))


def compare():
    sheet=Image.new('RGB',(1240,674),BG)
    d=ImageDraw.Draw(sheet)
    d.text((18,12),'Approved side view / manual silhouette tracing',fill=INK,font=FONT)
    d.text((638,12),'Prototype 02 / right orthographic render',fill=INK,font=FONT)
    # Approximate positions read from the inline right-side panel.
    def px(p):
        return (42+(p[0]-550)*1.48,53+(p[1]-75)*1.48)
    def shape(points,color):
        d.polygon([px(p) for p in points],fill=color)
    shape([(560,292),(609,178),(655,137),(701,118),(750,138),(825,216),(780,276),(642,378),(592,355)],'#6d8593')
    shape([(714,122),(762,116),(799,125),(834,146),(860,177),(881,214),(893,255),
           (897,300),(888,350),(868,394),(844,431),(798,464),(819,423),(830,389),
           (838,352),(840,308),(829,268),(814,241),(792,202),(755,166)],'#4c5154')
    for fin in [[(751,122),(778,104),(800,96),(795,130)],[(805,138),(839,128),(857,130),(841,157)],
                [(853,177),(886,187),(870,199)],[(878,218),(902,245),(889,251)],
                [(892,275),(902,307),(895,310)],[(886,332),(896,349),(881,352)]]:
        shape(fin,'#f59e4b')
    for a,b in [((814,246),(878,242)),((834,306),(895,299)),((837,352),(885,350)),
                ((826,393),(866,388)),((812,428),(841,425))]:
        d.line((px(a),px(b)),fill='#ef9a44',width=5)
    pic=shot('right',605)
    sheet.paste(pic,(630,40),pic)
    d.text((20,646),'Manually traced from the supplied image. Positions and scale are approximate.',
           fill=INK,font=ImageFont.load_default(size=16))
    sheet.save(OUT/'reference-comparison.png')


if __name__=='__main__':
    board('review-views',[('front','Front'),('right','True right'),('left','True left'),
        ('rear','Rear'),('oblique','45-degree oblique'),('connection','Rear / connection')])
    board('tail-details',[('tail-only','Tail only'),('segment-detail','Segment edges'),
        ('fin-detail','Rounded dorsal fins'),('worn-rear','Body proxy / rear'),
        ('worn-side','Body proxy / side')])
    compare()

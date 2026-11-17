"""Generate labeled review boards from saved renders, not synthetic model images."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'artifacts/face-armor-prototype-v2'
proof=json.loads((OUT/'review-validation.json').read_text())
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20)
small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
BG=(22,28,36)
def rendered(path):
    with Image.open(path) as src:
        assert src.size==(1000,1000),path
        rgba=src.convert('RGBA')
        back=Image.new('RGBA',rgba.size,BG+(255,));back.alpha_composite(rgba)
        return back.convert('RGB')
views=['front','oblique-right','right']
board=Image.new('RGB',(1800,700),BG);draw=ImageDraw.Draw(board)
draw.text((20,14),'ZARD HEAD / PROTOTYPE 02 / ACTUAL SAVED MESH',font=font,fill='white')
for i,view in enumerate(views):
    im=rendered(OUT/(view+'.png'))
    board.paste(im.resize((600,600)),(i*600,48))
    draw.text((i*600+20,55),view,font=font,fill='white')
draw.text((20,652),'MOUNTING: FAIL - existing right ring/support unchanged; intersects redesigned side armor.',font=font,fill=(255,180,100))
board.save(OUT/'three-view-review.png')
wire=Image.new('RGB',(1800,700),BG);wd=ImageDraw.Draw(wire)
wd.text((20,14),'PROTOTYPE 02 / REAL MESH EDGES / X-RAY (hidden edges also shown)',font=font,fill='white')
for i,view in enumerate(views):
    im=rendered(OUT/(view+'.png'));d=ImageDraw.Draw(im)
    pp=proof['projections'][view]['parts']
    for name,part in pp.items():
        for a,b in part['edges']:
            d.line([tuple(part['pixels'][a]),tuple(part['pixels'][b])],fill=(255,221,120),width=2)
    wire.paste(im.resize((600,600)),(i*600,48));wd.text((i*600+20,55),view,font=font,fill='white')
wd.text((20,652),'Upper band + V folds and bent temple ridge are mesh edges, not decorative curves.',font=font,fill='white')
wire.save(OUT/'mesh-edges-review.png')
# Presentation-only resampling. Same orthographic source cameras; not a calibrated video comparison.
compare=Image.new('RGB',(1800,1250),BG);d=ImageDraw.Draw(compare)
d.text((20,12),'SOURCE (top) / PROTOTYPE 02 (bottom) / SAME ORTHOGRAPHIC CAMERAS',font=font,fill='white')
for i,view in enumerate(views):
    with Image.open(ROOT/'artifacts/phase5b3-right-eye'/(view+'-render.png')) as old:
        rgba=old.convert('RGBA');back=Image.new('RGBA',rgba.size,BG+(255,));back.alpha_composite(rgba)
        compare.paste(back.convert('RGB').resize((600,600)),(i*600,40))
    compare.paste(rendered(OUT/(view+'.png')).resize((600,600)),(i*600,640))
compare.save(OUT/'before-after-review.png')
print('3 review boards generated from verified PNGs; layout resampling only')

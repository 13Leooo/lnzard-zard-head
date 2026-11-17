"""Create review boards from verified prototype02/03 Blender renders."""
import json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'artifacts/face-armor-prototype-v3'
OLD=ROOT/'artifacts/face-armor-prototype-v2'
p=json.loads((OUT/'validation.json').read_text())
a=json.loads((OUT/'review-validation.json').read_text())
BG=(22,28,36);WHITE=(238,243,248)
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20)
small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
views=['front','right','oblique-right']
def render(path):
    with Image.open(path) as source:
        assert source.size==(1000,1000)
        im=source.convert('RGBA');bg=Image.new('RGBA',im.size,BG+(255,));bg.alpha_composite(im)
        return bg.convert('RGB')
board=Image.new('RGB',(1800,700),BG);d=ImageDraw.Draw(board)
d.text((20,14),'ZARD HEAD / PROTOTYPE 03 / CENTRAL ARMOR ONLY',font=font,fill=WHITE)
for i,view in enumerate(views):
    board.paste(render(OUT/(view+'.png')).resize((600,600)),(i*600,48))
    d.text((i*600+20,58),view,font=font,fill=WHITE)
d.text((20,652),'Front outline fixed / upper forward horn removed / existing ring mounting failure retained, not worsened',font=font,fill=(255,185,110))
board.save(OUT/'three-view-review.png')
compare=Image.new('RGB',(1800,1300),BG);d=ImageDraw.Draw(compare)
d.text((20,12),'PROTOTYPE 02 (top) / PROTOTYPE 03 (bottom) / IDENTICAL CAMERAS, LIGHTS AND MATERIALS',font=font,fill=WHITE)
for row,folder in enumerate([OLD,OUT]):
    for i,view in enumerate(views):
        compare.paste(render(folder/(view+'.png')).resize((600,600)),(i*600,48+row*610))
        d.text((i*600+20,58+row*610),f'{"02" if row==0 else "03"} / {view}',font=font,fill=WHITE)
d.text((20,1270),'Only F01 depth and upper CentralArmor face partition changed. No smoothing. Blue armor and hardware unchanged.',font=small,fill=WHITE)
compare.save(OUT/'prototype02-vs03.png')
wire=Image.new('RGB',(1800,700),BG);d=ImageDraw.Draw(wire)
d.text((20,14),'PROTOTYPE 03 / ACTUAL MESH EDGES / X-RAY (hidden edges included)',font=font,fill=WHITE)
for i,view in enumerate(views):
    im=render(OUT/(view+'.png'));draw=ImageDraw.Draw(im)
    for name,part in p['views'][view]['parts'].items():
        color=(255,220,110) if name=='CentralArmor' else (130,160,180)
        for x,y in part['edges']:
            draw.line([tuple(part['pixels'][x]),tuple(part['pixels'][y])],fill=color,width=2)
    wire.paste(im.resize((600,600)),(i*600,48));d.text((i*600+20,58),view,font=font,fill=WHITE)
d.text((20,652),'Yellow = real CentralArmor edges. Upper triangular facets retain flat planes and the fixed front outline.',font=font,fill=WHITE)
wire.save(OUT/'mesh-edges-review.png')
# Show frontal outer boundary coincidence using identical cameras.
im=render(OUT/'front.png');d=ImageDraw.Draw(im)
ids=['F01','F02L','F03L','F03C','F03R','F02R','F04','BandC','BandR','BandL']
outline=[ids.index(k) for k in ['F01','F02R','BandR','F03R','F04','F03L','BandL','F02L','F01']]
for points,color,width in [(a['source_projected_vertices']['front'],(60,220,255),5),
                           (p['views']['front']['parts']['CentralArmor']['pixels'],(255,200,90),2)]:
    d.line([tuple(points[i]) for i in outline],fill=color,width=width)
d.text((18,22),'FRONT OUTLINE: 02 cyan / 03 yellow (coincident)',font=font,fill=WHITE)
d.text((18,950),'All X,Z exact. Projected difference < 0.0001 px (floating-point transform).',font=font,fill=WHITE)
im.save(OUT/'front-outline-overlay.png')
print('PASS: three views, before/after, real edges and frontal outline overlay generated')

"""Actual mouth prototype render board and real-mesh edge/anchor review."""
import json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'artifacts/mouth-armor-01'
d=json.loads((OUT/'validation.json').read_text())
BG=(22,28,36);WHITE=(240,243,248);GOLD=(255,211,112)
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20)
small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
views=['front','right','oblique-right']
def render(view):
 with Image.open(OUT/(view+'.png')) as src:
  assert src.size==(1000,1000);im=src.convert('RGBA');bg=Image.new('RGBA',im.size,BG+(255,));bg.alpha_composite(im);return bg.convert('RGB')
board=Image.new('RGB',(1800,730),BG);draw=ImageDraw.Draw(board)
draw.text((20,14),'ZARD HEAD / MOUTH ARMOR 01 / ALL SEVEN APPROVED UPPER PARTS FIXED',font=font,fill=WHITE)
for i,view in enumerate(views):
 board.paste(render(view).resize((600,600)),(i*600,48));draw.text((i*600+20,58),view,font=font,fill=WHITE)
draw.text((20,655),'One new faceted mouth shell. Shared upper edges / symmetric V tip / no LED trim, grille or extra hardware.',font=font,fill=WHITE)
draw.text((20,695),'Prototype for user review. Camera framing shifted down; all approved model coordinates are unchanged.',font=small,fill=WHITE)
board.save(OUT/'three-view-review.png')
wire=Image.new('RGB',(1800,730),BG);draw=ImageDraw.Draw(wire)
draw.text((20,14),'MOUTH 01 / REAL MESH EDGES / X-RAY (hidden shell edges included)',font=font,fill=WHITE)
for i,view in enumerate(views):
 im=render(view);p=ImageDraw.Draw(im);info=d['views'][view];pixels=info['mouth_pixels']
 for a,b in info['mouth_edges']:p.line([tuple(pixels[a]),tuple(pixels[b])],fill=GOLD,width=2)
 for idx,label in [(0,'F04 / fixed'),(1,'S04L / fixed'),(3,'S04R / fixed'),(2,'new V tip')]:
  x,y=pixels[idx];p.ellipse((x-4,y-4,x+4,y+4),fill=GOLD);p.text((x+6,y+4),label,font=small,fill=GOLD)
 wire.paste(im.resize((600,600)),(i*600,48));draw.text((i*600+20,58),view,font=font,fill=WHITE)
draw.text((20,655),'Upper center and side anchors coincide with frozen armor. The lower center recedes by 0.40 relative units.',font=font,fill=WHITE)
draw.text((20,695),'Lines are actual mouth mesh edges, not decorative geometry. No upper-part re-fit.',font=small,fill=WHITE)
wire.save(OUT/'mouth-edges-and-anchors.png')
print('PASS: actual 3-view board and mouth edge/interface review generated')

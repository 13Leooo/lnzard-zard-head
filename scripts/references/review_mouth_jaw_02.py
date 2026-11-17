"""Actual render review, real jaw edges and independent-part composition board."""
import json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'artifacts/mouth-jaw-02'
a=json.loads((OUT/'validation.json').read_text());b=json.loads((OUT/'build-proof.json').read_text())
BG=(22,28,36);WHITE=(240,243,248);RED=(255,88,96);GRAY=(118,135,150)
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20)
small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
views=['front','right','oblique-right']
def render(name):
 with Image.open(OUT/(name+'.png')) as src:
  im=src.convert('RGBA');bg=Image.new('RGBA',im.size,BG+(255,));bg.alpha_composite(im);return bg.convert('RGB')
board=Image.new('RGB',(1800,740),BG);d=ImageDraw.Draw(board)
d.text((20,14),'ZARD HEAD / MOUTH + CHIN PROTOTYPE 02 / APPROVED UPPER SEVEN FIXED',font=font,fill=WHITE)
for i,view in enumerate(views):
 board.paste(render(view).resize((600,600)),(i*600,48));d.text((i*600+20,58),view,font=font,fill=WHITE)
d.text((20,655),'Independent shader-mesh insert + non-emissive orange frame + deep faceted chin volume.',font=font,fill=WHITE)
d.text((20,695),'Appearance trial only. No LEDs, wiring, visibility design, fixing hardware or opening mechanism.',font=small,fill=WHITE)
board.save(OUT/'three-view-review.png')
# Actual edge classes: reference-driven external faces 0..5, rear closure gray.
chin=b['geometry']['ChinArmor02'];external=set()
for f in chin['faces'][:6]:
 for i,j in zip(f,f[1:]+f[:1]):external.add(tuple(sorted((i,j))))
wire=Image.new('RGB',(1800,750),BG);d=ImageDraw.Draw(wire)
d.text((20,14),'CHIN 02 / ACTUAL MESH EDGES / RED: EXTERNAL RIDGES / GRAY: HIDDEN CLOSURE',font=font,fill=WHITE)
for i,view in enumerate(views):
 im=render(view);p=ImageDraw.Draw(im);v=a['views'][view]['ChinArmor02'];pixels=v['pixels']
 for x,y in v['edges']:
  if tuple(sorted((x,y))) not in external:p.line([tuple(pixels[x]),tuple(pixels[y])],fill=GRAY,width=2)
 for x,y in v['edges']:
  if tuple(sorted((x,y))) in external:p.line([tuple(pixels[x]),tuple(pixels[y])],fill=RED,width=3)
 for idx,label in [(0,'mouth V'),(4,'chin tip'),(6,'lower fold'),(7,'rear join')]:
  x,y=pixels[idx];p.ellipse((x-3,y-3,x+3,y+3),fill=RED)
  if view!='front' or idx in (0,4):p.text((x+6,y+3),label,font=small,fill=RED)
 wire.paste(im.resize((600,600)),(i*600,48));d.text((i*600+20,58),view,font=font,fill=WHITE)
d.text((20,655),'Red lines are projected real mesh edges, not curves painted onto the surface. X-ray includes hidden edges.',font=font,fill=WHITE)
d.text((20,695),'Large side / small rear triangle / lower fold / central ridge are distinct physical mesh facets.',font=small,fill=WHITE)
wire.save(OUT/'chin-real-edges.png')
# Isolated renders of the three actual objects; crop/scale is presentation only.
components=Image.new('RGB',(1800,790),BG);d=ImageDraw.Draw(components)
d.text((20,14),'PART COMPOSITION / THREE INDEPENDENT MESH OBJECTS / ACTUAL ISOLATED RENDERS',font=font,fill=WHITE)
items=[('MouthMesh02','1 / REPLACEABLE MESH-LOOK INSERT','Opaque geometry, procedural grid only'),('MouthFrame02','2 / MOUTH PERIMETER FRAME','Orange material only; emission = 0'),('ChinArmor02','3 / INDEPENDENT DEEP CHIN','Large side + small rear + lower facets')]
for col,(name,label,note) in enumerate(items):
 with Image.open(OUT/('part-'+name+'.png')) as src:
  rgba=src.convert('RGBA');box=rgba.getchannel('A').getbbox();assert box
  crop=rgba.crop(box);crop.thumbnail((540,490));back=Image.new('RGBA',crop.size,BG+(255,));back.alpha_composite(crop);components.paste(back.convert('RGB'),(col*600+(600-crop.width)//2,90+(490-crop.height)//2))
 d.text((col*600+20,55),label,font=small,fill=WHITE);d.text((col*600+20,615),name,font=font,fill=WHITE);d.text((col*600+20,650),note,font=small,fill=WHITE)
 stats=a['parts'][name];d.text((col*600+20,685),f"{stats['vertices']} vertices / {stats['polygons']} faces / closed mesh",font=small,fill=WHITE)
d.text((20,745),'Per-panel display crop/scaling only. Saved assembly positions are unchanged; no exploded model was saved.',font=small,fill=WHITE)
components.save(OUT/'part-composition.png')
# Zoom of the real woven appearance and finite frame, no physical perforation claim.
im=render('front');panel=a['views']['front']['MouthFrame02']['pixels']
box=(int(min(p[0] for p in panel))-20,int(min(p[1] for p in panel))-20,int(max(p[0] for p in panel))+20,int(max(p[1] for p in panel))+35)
crop=im.crop(box);crop.save(OUT/'mouth-detail.png')
print('PASS: real 3-view renders, jaw ridge diagram, independent-part composition and mouth detail generated')

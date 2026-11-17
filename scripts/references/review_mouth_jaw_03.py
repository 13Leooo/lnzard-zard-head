"""Review boards from saved renders and independently verified mesh projections."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
R=Path(__file__).resolve().parents[2]; O=R/'artifacts/mouth-jaw-03'
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',22)
def board(rows,name):
 im=Image.new('RGB',(1800,80+620*len(rows)),(22,29,36));d=ImageDraw.Draw(im)
 d.text((20,16),'ZARD HEAD / CHIN PROTOTYPE 03 / REVIEW PENDING',font=font,fill='white')
 for row,(folder,label) in enumerate(rows):
  for col,v in enumerate(['front','right','oblique-right']):
   pic=Image.open(folder/(v+'.png')).convert('RGB').resize((600,600))
   y=80+620*row;im.paste(pic,(col*600,y));d.text((col*600+15,y+8),label+' / '+v,font=font,fill='white')
 im.save(O/name)
board([(O,'03')],'three-view.png')
board([(R/'artifacts/mouth-jaw-02','02 BEFORE'),(O,'03 AFTER')],'before-after.png')
v=json.loads((O/'validation.json').read_text()); proof=json.loads((O/'build-proof.json').read_text())
im=Image.new('RGB',(1600,800),(22,29,36));d=ImageDraw.Draw(im)
d.text((20,15),'SIDE REFERENCE INTERPRETATION / ACTUAL SAVED MESH',font=font,fill='white')
d.text((20,65),'Manual redline schematic (uncalibrated)',font=font,fill='white')
d.text((820,65),'Same camera: 02 grey / 03 red',font=font,fill='white')
ref={'M':[191,477],'U':[355,330],'K':[317,462],'R':[512,311],'D':[342,461]}
def drawpaths(points,paths,offset,scale,color,width):
 conv=lambda p:(offset[0]+p[0]*scale,offset[1]+p[1]*scale)
 for path in paths:d.line([conv(points[k]) for k in path],fill=color,width=width)
 for key,p in points.items():
  x,y=conv(p);d.ellipse((x-4,y-4,x+4,y+4),fill=color);d.text((x+7,y+5),str(key),font=font,fill=color)
drawpaths(ref,[['M','U','R','D','K','M'],['U','K']],(-220,-250),1.8,'#ff514e',4)
data=v['views']['right']; old=data['before_pixels'];new=data['pixels']
paths=[[0,5,7,6,4,0],[5,6]]
drawpaths({k:old[i] for k,i in {'M':0,'U':5,'K':6,'R02':7,'J':4}.items()},[['M','U','R02','K','J','M'],['U','K']],(500,-510),1.4,'#7d8791',3)
drawpaths({k:new[i] for k,i in {'M':0,'U':5,'K':6,'R03':7,'D':10,'J':4}.items()},[['M','U','R03','D','K','J','M'],['U','K']],(500,-510),1.4,'#ff514e',4)
d.text((20,710),'Front anchors fixed. Compare rear extension and crease layout; no pixel registration claimed.',font=font,fill='white')
d.text((20,750),'Reference coordinates read manually from user inline image; original bitmap not stored locally.',font=font,fill='white')
im.save(O/'side-reference-comparison.png')
im=Image.new('RGB',(1800,740),(22,29,36));d=ImageDraw.Draw(im)
d.text((20,15),'ACTUAL MESH EDGES / orange: rear surface / grey: unchanged front / blue: rear closure (X-ray)',font=font,fill='white')
for col,view in enumerate(['front','right','oblique-right']):
 dat=v['views'][view]; ps=dat['pixels'];d.text((col*600+20,65),view,font=font,fill='white')
 # Zoom lower face only, with a uniform scale per panel.
 xs=[p[0] for p in ps];ys=[p[1] for p in ps];sc=min(550/(max(xs)-min(xs)),530/(max(ys)-min(ys)))
 conv=lambda p:(col*600+25+(p[0]-min(xs))*sc,130+(p[1]-min(ys))*sc)
 for a,b in dat['edges']:
  color='#54849c' if 8 in [a,b] else '#ffad55' if any(i in [3,7,9,10] for i in [a,b]) or set([a,b]) in [set([5,6]),set([1,2])] else '#ced3d8'
  d.line([conv(ps[a]),conv(ps[b])],fill=color,width=3)
 for i,p in enumerate(ps):d.text(conv(p),str(i),font=font,fill='white')
im.save(O/'mesh-edges.png')
(O/'reference-interpretation.json').write_text(json.dumps({'source':'current user inline annotated side image','original_bitmap_available_locally':False,'manual_pixel_coordinates_approximate':ref,'red_paths':[['M','U','R','D','K','M'],['U','K']],'comparison':'independent schematic; no calibrated registration','fixed_front_priority':True},indent=2)+'\n')

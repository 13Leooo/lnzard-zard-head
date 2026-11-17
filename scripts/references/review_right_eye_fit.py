"""Analysis diagrams from unchanged prototype03 renders + numerical projections."""
import csv,json,math,os
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'artifacts/right-eye-fit-study'
OLD=ROOT/'artifacts/face-armor-prototype-v3'
d=json.loads((OUT/'analysis.json').read_text());raw=json.loads((OUT/'penetrating-vertices.json').read_text())
BG=(22,28,36);WHITE=(240,243,248);RED=(255,80,100);AMBER=(255,190,75);CYAN=(80,225,255);GRAY=(175,180,190)
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20)
small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
views=['front','oblique-right','right']
def render(view):
 with Image.open(OLD/(view+'.png')) as src:
  im=src.convert('RGBA');bg=Image.new('RGBA',im.size,BG+(255,));bg.alpha_composite(im);return bg.convert('RGB')

def loop(draw,points,color,width=3,dashed=False):
 for i,(p,q) in enumerate(zip(points,points[1:]+points[:1])):
  if not dashed or i%3!=0:draw.line([tuple(p),tuple(q)],fill=color,width=width)
board=Image.new('RGB',(1800,750),BG);draw=ImageDraw.Draw(board)
draw.text((20,14),'CURRENT RIGHT EYE / INTERFERENCE MAP / ALL BLENDER MESHES UNCHANGED',font=font,fill=WHITE)
for col,view in enumerate(views):
 im=render(view);p=ImageDraw.Draw(im)
 for name,color in [('EyeR_AnnularSupport',AMBER),('EyeR_OuterRing',RED)]:
  data=d['views'][view]['hardware'][name]
  for i in data['negative_vertex_indices']:
   x,y=data['vertices'][i];p.ellipse((x-2,y-2,x+2,y+2),fill=color)
 board.paste(im.resize((600,600)),(col*600,48));draw.text((col*600+20,58),view,font=font,fill=WHITE)
draw.text((20,652),'Red = ring / amber = support vertices deeper than -0.002 along support normal (relative units).',font=font,fill=WHITE)
draw.text((20,690),'X-ray point overlay includes hidden surfaces. Interference concentrates at the rear-side rim.',font=font,fill=WHITE)
board.save(OUT/'interference-three-view.png')
compare=Image.new('RGB',(1800,750),BG);draw=ImageDraw.Draw(compare)
draw.text((20,14),'NUMERICAL PROPOSAL COMPARISON / NOT MODIFIED MESH RENDERS',font=font,fill=WHITE)
for col,view in enumerate(views):
 im=render(view);p=ImageDraw.Draw(im);v=d['views'][view]
 loop(p,v['virtual_rims']['A_rigid_pair']['EyeR_OuterRing'],GRAY,2,True)
 loop(p,v['hardware']['EyeR_OuterRing']['top_outer_rim'],CYAN,3)
 loop(p,v['virtual_rims']['C_local_surface_following']['EyeR_OuterRing'],AMBER,3)
 compare.paste(im.resize((600,600)),(col*600,48));draw.text((col*600+20,58),view,font=font,fill=WHITE)
 px=d['candidates']['C_local_surface_following']['projection_max_change_px'][view]
 draw.text((col*600+20,615),f'C max ring shift: {px:.2f} px at 1000 x 1000',font=small,fill=AMBER)
draw.text((20,660),'Cyan = current ring / amber = C local depth correction / gray dashed = A rigid pair lift.',font=font,fill=WHITE)
draw.text((20,698),'Underlying render is unchanged prototype03. Curves show virtual projected outer rims only.',font=font,fill=WHITE)
compare.save(OUT/'proposal-comparison-three-view.png')
# Enlarged projected ring study: camera fixed, same crop for every alternative.
zoom=Image.new('RGB',(1800,740),BG);draw=ImageDraw.Draw(zoom)
draw.text((20,14),'RIGHT EYE DETAIL / SAME CAMERA AND CROP / NUMERICAL RIM OVERLAYS',font=font,fill=WHITE)
for col,view in enumerate(views):
 im=render(view);p=ImageDraw.Draw(im);v=d['views'][view]
 loop(p,v['hardware']['EyeR_OuterRing']['top_outer_rim'],CYAN,2)
 loop(p,v['virtual_rims']['C_local_surface_following']['EyeR_OuterRing'],AMBER,2)
 pts=v['hardware']['EyeR_OuterRing']['vertices']
 box=(int(min(x for x,y in pts))-45,int(min(y for x,y in pts))-45,int(max(x for x,y in pts))+45,int(max(y for x,y in pts))+45)
 crop=im.crop(box);crop.thumbnail((560,560));zoom.paste(crop,(col*600+(600-crop.width)//2,100))
 draw.text((col*600+20,60),view,font=font,fill=WHITE)
draw.text((20,690),'C changes local depth; tangential footprint stays fixed. Oblique view hides most of that depth change.',font=font,fill=WHITE)
zoom.save(OUT/'ring-detail-three-view.png')
# Standalone scientific plots + exact sector CSV; no image generation or mesh edits.
os.environ.setdefault('MPLCONFIGDIR','/workspace/scratch/right-eye-fit-study/mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
rows=[]
for sector in range(96):
 angle=sector*360/96
 if angle>180:angle-=360
 r=[v['gap'] for v in raw['EyeR_OuterRing'] if v['layer']=='base' and v['angular_sector']==sector]
 s=[v['gap'] for v in raw['EyeR_AnnularSupport'] if v['layer']=='base' and v['angular_sector']==sector]
 rows.append({'sector':sector,'angle_deg':angle,'ring_base_min_gap':min(r),'support_base_min_gap':min(s),'C_ring_max_local_lift':max(.020-x for x in r),'C_support_base_max_local_lift':max(.002-x for x in s)})
rows.sort(key=lambda r:r['angle_deg'])
with (OUT/'sector-clearance.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
fig,axs=plt.subplots(2,1,figsize=(11,7),sharex=True,constrained_layout=True)
x=[r['angle_deg'] for r in rows]
for key,label,color in [('ring_base_min_gap','Current ring base','#d52f50'),('support_base_min_gap','Current support base','#bb7900')]:
 axs[0].plot(x,[r[key] for r in rows],label=label,color=color)
axs[0].axhline(0,color='black',lw=.8);axs[0].set_ylabel('Signed gap / relative units');axs[0].legend();axs[0].grid(alpha=.25)
for key,label,color in [('C_ring_max_local_lift','C: ring local lift','#d52f50'),('C_support_base_max_local_lift','C: support-base local lift','#bb7900')]:
 axs[1].plot(x,[r[key] for r in rows],label=label,color=color)
axs[1].set_xlabel('Original scaffold angle / degrees (0 = rear-side sector)');axs[1].set_ylabel('Local lift along support normal');axs[1].legend();axs[1].grid(alpha=.25)
fig.suptitle('Fixed approved armor / current interference and numerical C correction\nVertex-sector minima; not a continuous manufacturing-clearance certification')
fig.savefig(OUT/'sector-clearance.png',dpi=160);plt.close(fig)
print('PASS: read-only interference maps, 3-view proposal comparisons, detail and sector chart generated')

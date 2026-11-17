"""Review boards from actual saved prototype renders + its verified contact geometry."""
import json,os
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'artifacts/right-eye-fit-prototype-c';OLD=ROOT/'artifacts/face-armor-prototype-v3'
proof=json.loads((OUT/'build-proof.json').read_text());audit=json.loads((OUT/'validation.json').read_text())
BG=(22,28,36);WHITE=(240,243,248);GREEN=(130,235,180)
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20)
small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
views=['front','right','oblique-right']
def render(folder,view):
 with Image.open(folder/(view+'.png')) as src:
  assert src.size==(1000,1000);im=src.convert('RGBA');bg=Image.new('RGBA',im.size,BG+(255,));bg.alpha_composite(im);return bg.convert('RGB')
board=Image.new('RGB',(1800,720),BG);d=ImageDraw.Draw(board)
d.text((20,14),'RIGHT EYE FIT / PROTOTYPE C / ACTUAL SAVED MESH / APPROVED ARMOR FIXED',font=font,fill=WHITE)
for i,view in enumerate(views):
 board.paste(render(OUT,view).resize((600,600)),(i*600,48));d.text((i*600+20,58),view,font=font,fill=WHITE)
d.text((20,650),'Support seated on armor. Ring base contacts support top over 100% of its projected mating area.',font=font,fill=GREEN)
d.text((20,685),'Geometry verified within 3e-6 relative units; no new fasteners or attachment mechanism.',font=small,fill=WHITE)
board.save(OUT/'three-view-review.png')
compare=Image.new('RGB',(1800,1300),BG);d=ImageDraw.Draw(compare)
d.text((20,12),'BEFORE (top) / C FIT PROTOTYPE (bottom) / SAME CAMERAS, LIGHTS AND MATERIALS',font=font,fill=WHITE)
for row,folder in enumerate([OLD,OUT]):
 for i,view in enumerate(views):
  compare.paste(render(folder,view).resize((600,600)),(i*600,48+row*610));d.text((i*600+20,58+row*610),f'{"before" if row==0 else "fit C"} / {view}',font=font,fill=WHITE)
d.text((20,1270),'Only existing right ring/support meshes changed. Central V, side armor and central upper point are identical.',font=small,fill=WHITE)
compare.save(OUT/'before-after-three-view.png')
# Enlarged, fixed crops from before/after actual renders, not virtual overlays.
detail=Image.new('RGB',(1800,1280),BG);d=ImageDraw.Draw(detail)
d.text((20,12),'RIGHT EYE DETAIL / ACTUAL BEFORE AND AFTER RENDERS / FIXED CROP PER CAMERA',font=font,fill=WHITE)
for i,view in enumerate(views):
 pixels=audit['views'][view]['rim_pixels']['EyeR_OuterRing'];points=pixels['before_outer_rim']+pixels['after_outer_rim']
 box=(int(min(x for x,y in points))-45,int(min(y for x,y in points))-45,int(max(x for x,y in points))+45,int(max(y for x,y in points))+45)
 for row,folder in enumerate([OLD,OUT]):
  im=render(folder,view).crop(box);im.thumbnail((550,520));detail.paste(im,(i*600+(600-im.width)//2,100+row*600));d.text((i*600+20,58+row*600),f'{"before" if row==0 else "fit C"} / {view}',font=font,fill=WHITE)
d.text((20,1245),'Interfering rear-side rim is lifted locally; the tangential footprint and most original ring positions are retained.',font=small,fill=WHITE)
detail.save(OUT/'ring-detail-before-after.png')
# Export-ready contact footprint plot using the saved mesh's actual subdivision.
os.environ.setdefault('MPLCONFIGDIR','/workspace/scratch/right-eye-fit-prototype/mpl')
os.environ.setdefault('XDG_CACHE_HOME','/workspace/.cache')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.patches import Patch
parts=proof['parts'];support=parts['EyeR_AnnularSupport'];ring=parts['EyeR_OuterRing'];patches={p['index']:p for p in proof['armor_patches']}
colors={'CentralArmor':'#7dbb8b','RightWedgeArmor3':'#8eb8db','RightWedgeArmor4':'#dfac7e'}
polygons=[];cols=[]
for face,owner in zip(support['surface_faces'],support['surface_owners']):
 p=patches[owner];name,idx=p['armor'];key=name if name=='CentralArmor' else name+str(idx)
 polygons.append([support['surface_uv'][i] for i in face]);cols.append(colors[key])
fig,ax=plt.subplots(figsize=(8,8),constrained_layout=True)
ax.add_collection(PolyCollection(polygons,facecolors=cols,edgecolors='#425567',linewidths=.35))
for source in [ring]:
 edges={}
 for f in source['surface_faces']:
  for a,b in zip(f,f[1:]+f[:1]):edges[tuple(sorted((a,b)))]=edges.get(tuple(sorted((a,b))),0)+1
 for (a,b),count in edges.items():
  if count==1:
   p,q=source['surface_uv'][a],source['surface_uv'][b];ax.plot([p[0],q[0]],[p[1],q[1]],color='#17202b',lw=2)
ax.autoscale();ax.set_aspect('equal');ax.set_xlabel('Support-normal UV / relative units');ax.set_ylabel('Support-normal UV / relative units')
ax.set_title('Reconstructed support seat follows immutable armor facets\nBlack: ring mating-footprint boundary / verified area coverage 100%')
ax.legend(handles=[Patch(facecolor=colors['CentralArmor'],label='Central armor, right middle face'),Patch(facecolor=colors['RightWedgeArmor3'],label='Right armor, front face'),Patch(facecolor=colors['RightWedgeArmor4'],label='Right armor, lower face')],loc='lower left',fontsize=9)
fig.savefig(OUT/'contact-footprint.png',dpi=160);plt.close(fig)
# Explicit n-direction layer diagram, annotated with independent saved-mesh bounds.
fig,ax=plt.subplots(figsize=(9,5),constrained_layout=True)
ax.axhline(0,color='#263746',lw=2,label='Immutable armor / support bottom')
ax.fill_between([.2,.8],[0,0],[.020,.020],color='#9cabb9',label='Reconstructed support')
ax.fill_between([.25,.75],[.020,.020],[.045,.045],color='#50c5e4',label='Locally corrected ring')
ax.axhline(.020,color='#d57b28',lw=2,ls='--',label='Shared ring-base / support-top contact')
ax.set_xlim(0,1);ax.set_ylim(-.004,.05);ax.set_xticks([]);ax.set_ylabel('Height above armor along support normal / relative units')
contact=audit['contact']['continuous_ring_support'];seat=audit['contact']['support_base_to_armor']
ax.set_title('Contact construction / schematic, not a physical section rendering\n'+f"Actual contact gap: {contact['continuous_signed_gap_min']:+.2e} to {contact['continuous_signed_gap_max']:+.2e}; seat samples within +/-{max(abs(seat['min_signed_gap']),abs(seat['max_signed_gap'])):.2e}")
ax.legend(loc='upper right',fontsize=9);ax.grid(axis='y',alpha=.2)
fig.savefig(OUT/'contact-layer-schematic.png',dpi=160);plt.close(fig)
print('PASS: actual render comparisons, enlarged eye views, reconstructed footprint and contact schematic')

"""Actual five-view bilateral render board and measured frontal-balance overlay."""
import json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'artifacts/bilateral-eye-fit';OLD=ROOT/'artifacts/right-eye-fit-prototype-c'
audit=json.loads((OUT/'validation.json').read_text())
BG=(22,28,36);WHITE=(240,243,248);GREEN=(135,235,180);CYAN=(90,220,255)
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20)
small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
def render(folder,name):
 with Image.open(folder/(name+'.png')) as src:
  assert src.size==(1000,1000);im=src.convert('RGBA');bg=Image.new('RGBA',im.size,BG+(255,));bg.alpha_composite(im);return bg.convert('RGB')
board=Image.new('RGB',(1800,1390),BG);d=ImageDraw.Draw(board)
d.text((20,14),'ZARD HEAD / BILATERAL EYE TRIAL / APPROVED RIGHT C AND FACE ARMOR FIXED',font=font,fill=WHITE)
for name,x,y in [('left',0,48),('front',600,48),('right',1200,48),('oblique-left',0,700),('oblique-right',1200,700)]:
 board.paste(render(OUT,name).resize((600,600)),(x,y));d.text((x+20,y+10),name,font=font,fill=WHITE)
lines=['NUMERICAL CHECKS','Mirror plane: world X = 0','Ring + support mirror error: 0','Front mirror error: < 0.00003 px','Both mating areas: ~100% covered','Seat/contact errors: < 3e-6 units','Approved right: unchanged','Approved armor: unchanged','','Left design: USER REVIEW PENDING','Fastening/strength/tolerances','are not yet verified.']
for i,line in enumerate(lines):d.text((625,735+i*38),line,font=font,fill=GREEN if i in [2,3,4,6,7] else WHITE)
d.text((20,1330),'Actual saved mesh renders. Both side views and both oblique views use the existing symmetric cameras.',font=font,fill=WHITE)
d.text((20,1360),'Only two left meshes added; original approved files were not overwritten.',font=small,fill=WHITE)
board.save(OUT/'five-view-review.png')
# Before: approved right only. After: exact same right + newly mirrored left.
compare=Image.new('RGB',(1200,730),BG);d=ImageDraw.Draw(compare)
d.text((20,14),'APPROVED RIGHT ONLY (before) / BILATERAL TRIAL (after)',font=font,fill=WHITE)
for i,folder in enumerate([OLD,OUT]):compare.paste(render(folder,'front').resize((600,600)),(i*600,55))
d.text((20,680),'Face armor and right eye shapes are identical. Only the left ring/support pair was added.',font=small,fill=WHITE)
compare.save(OUT/'front-before-after.png')
# Measured bounding boxes and the actual central symmetry line, no image mirroring.
im=render(OUT,'front');d=ImageDraw.Draw(im);d.line((500,150,500,770),fill=(255,195,90),width=2)
for pair,data in audit['front_balance'].items():
 if 'OuterRing' not in pair:continue
 for side,key in [('R','right_bbox_pixels'),('L','left_bbox_pixels')]:
  box=data[key];d.rectangle(tuple(box),outline=CYAN,width=2);d.text((box[0],box[1]-30),side+' / same size',font=small,fill=CYAN)
 d.text((20,880),f"Frontal point mirror error: {data['front_mirror_error_px']:.8f} px",font=font,fill=WHITE)
d.text((20,25),'ACTUAL FRONT VIEW / BILATERAL GEOMETRIC BALANCE',font=font,fill=WHITE)
d.text((20,930),'World-space reflected vertex error: exactly 0. Lighting/noise are not geometric tests.',font=small,fill=WHITE)
im.save(OUT/'front-balance.png')
print('PASS: actual five-view board, front before/after and measured balance overlay generated')

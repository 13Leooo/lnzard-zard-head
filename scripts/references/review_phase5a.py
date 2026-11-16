"""Render and validate Phase 5A image annotations. No Blender/model IO.

Usage: .venv/bin/python scripts/references/review_phase5a.py --output-dir outputs/phase5a-review
Output must be new/empty. Sources and Concept A are read-only hash inputs.
"""
import argparse,csv,hashlib,json,math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'design/phase5a/annotations.json'
COLORS={'forehead':'#50d9ff','central_armor':'#ffb84d','eye_L':'#88ff88','eye_R':'#88ff88','eye_surround_L':'#f3ef61','eye_surround_R':'#f3ef61','cheek_L':'#ff72e4','cheek_R':'#ff72e4','mouth_jaw':'#fcff80','rear_shell':'#cfcfcf'}
for s in 'LR':
 for i in range(1,4):COLORS[f'spike_{s}{i}']=['#7affef','#9facff','#ffb0b0'][i-1]
def font(n):return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def validate(data):
 observed=hidden=edges=0
 for name,d in data['images'].items():
  im=Image.open(ROOT/d['path']);assert list(im.size)==[d['width'],d['height']]
  assert digest(ROOT/d['path'])==d['sha256']
  for k,o in d['observations'].items():
   assert o['part'] in data['parts']
   if o['xy'] is None:
    hidden+=1;assert o['state']=='unobserved'
   else:
    observed+=1;x,y=o['xy'];assert 0<=x<im.width and 0<=y<im.height
    assert o['state']=='observed_manual' and o['uncertainty_px']>0 and o['evidence']
    a,b,c,e=o['evidence_crop_xyxy'];assert a<=x<c and b<=y<e
  for e in d['polylines']:
   edges+=1;assert len(e['vertices'])>=2 and all(d['observations'][k]['xy'] is not None for k in e['vertices'])
  assert d['observations']['B01']['xy'] is None
 protected=json.loads((ROOT/'design/phase5a/protected-inputs.json').read_text())['sha256']
 for p,h in protected.items():assert digest(ROOT/p)==h,p
 return {'observed_manual_points':observed,'unobserved_records':hidden,'polylines':edges,'protected_files_unchanged':len(protected),'annotation_accuracy':'NOT established by these checks; visual review required','models_opened_or_changed':False}
def draw_overlay(im,d,local=False):
 out=im.convert('RGB').copy();dr=ImageDraw.Draw(out);occupied=[]
 for e in d['polylines']:
  pts=[tuple(d['observations'][k]['xy']) for k in e['vertices']]
  if e['closed']:pts.append(pts[0])
  dr.line(pts,fill=COLORS[e['part']],width=2)
 for k,o in d['observations'].items():
  if o['xy'] is None:continue
  x,y=o['xy'];color=COLORS[o['part']];dr.ellipse((x-3,y-3,x+3,y+3),fill=color,outline='black')
  # Local curve/root labels are placed on the detail image / eye sheets.
  if ':' in k and not local:continue
  label=k.split(':')[-1];f=font(12 if im.width>1000 else 10)
  best=None
  for dx,dy in [(7,-15),(7,4),(-45,-16),(-45,5),(8,-30),(8,17),(-53,18),(18,-7)]:
   box=dr.textbbox((x+dx,y+dy),label,font=f,stroke_width=1)
   if box[0]<0 or box[1]<0 or box[2]>=im.width or box[3]>=im.height:continue
   cost=sum(not (box[2]<b[0] or box[0]>b[2] or box[3]<b[1] or box[1]>b[3]) for b in occupied)
   if best is None or cost<best[0]:best=(cost,dx,dy,box)
  if best:
   _,dx,dy,box=best;occupied.append(box);dr.line((x,y,x+dx,y+dy),fill=color,width=1);dr.text((x+dx,y+dy),label,font=f,fill=color,stroke_width=2,stroke_fill='#151515')
 return out

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--output-dir',required=True);args=ap.parse_args();out=Path(args.output_dir)
 if not out.is_absolute():out=ROOT/out
 if out.exists() and any(out.iterdir()):raise SystemExit('Output must be new/empty; do not overwrite review evidence')
 data=json.loads(DATA.read_text());proof=validate(data);out.mkdir(parents=True,exist_ok=True)
 thumbs=[];csvrows=[];maprows=[];partrows=[]
 for name,d in data['images'].items():
  im=Image.open(ROOT/d['path']).convert('RGB');overlay=draw_overlay(im,d);overlay.save(out/f'{name}-overlay.png')
  detail=draw_overlay(im,d,True).crop(d['display']['detail']['crop_xyxy']).resize(((d['display']['detail']['crop_xyxy'][2]-d['display']['detail']['crop_xyxy'][0])*2,(d['display']['detail']['crop_xyxy'][3]-d['display']['detail']['crop_xyxy'][1])*2))
  detail.save(out/f'{name}-detail.png')
  assert Image.open(out/f'{name}-overlay.png').size==im.size
  thumb=detail.copy();thumb.thumbnail((640,560));tile=Image.new('RGB',(660,610),'#181e28');tile.paste(thumb,((660-thumb.width)//2,35));ImageDraw.Draw(tile).text((12,8),name+' / original-pixel annotations',font=font(18),fill='white');thumbs.append(tile)
  observed=[(k,o) for k,o in d['observations'].items() if o['xy'] is not None]
  # Unscaled raw local patches beside crosshair copy, every point reviewable.
  cells=[]
  for k,o in observed:
   patch=im.crop(o['evidence_crop_xyxy']);p=patch.resize((92,92),Image.Resampling.NEAREST);cell=Image.new('RGB',(210,130),'#202630');cell.paste(p,(4,30));cell.paste(p,(110,30));cd=ImageDraw.Draw(cell);cd.text((4,4),k,font=font(11),fill='white');a,b,c,e=o['evidence_crop_xyxy'];x,y=o['xy'];cx=110+(x-a)*92/(c-a);cy=30+(y-b)*92/(e-b);cd.line((cx-7,cy,cx+7,cy),fill='#ffff00');cd.line((cx,cy-7,cx,cy+7),fill='#ffff00');cells.append(cell)
  atlas=Image.new('RGB',(210*4,130*math.ceil(len(cells)/4)),'#10141a')
  for i,c in enumerate(cells):atlas.paste(c,((i%4)*210,(i//4)*130))
  atlas.save(out/f'{name}-evidence.png')
  for k,o in d['observations'].items():
   xy=o['xy'] or ['',''];csvrows.append([name,k,o['part'],*xy,o['state'],o['coordinate_confidence'],o['correspondence_confidence'],o.get('uncertainty_px',''),o.get('evidence',o.get('reason',''))])
 for k,f in data['features'].items():
  maprows.append([f['part'],k,f['description_ja']]+['unobserved' if d['observations'][k]['xy'] is None else str(d['observations'][k]['xy'])+' / '+d['observations'][k]['correspondence_confidence'] for d in data['images'].values()])
 for part,label in data['parts'].items():
  cells=[]
  for name,d in data['images'].items():
   r=next(r for r in d['regions'] if r['part']==part)
   cells.append(('unobserved' if r['coverage']=='unobserved' else ', '.join(r['vertices'])+' ; edges: '+', '.join(r['boundary_polylines'])).rstrip())
  partrows.append([part,label]+cells)
 overview=Image.new('RGB',(660*3,610*2),'#10141a')
 for i,t in enumerate(thumbs):overview.paste(t,((i%3)*660,(i//3)*610))
 dr=ImageDraw.Draw(overview);dr.multiline_text((1340,670),'Phase 5A - 2D candidates only\nColored chords = sampled boundaries\nNo hidden-point completion\nCommon ID != proven 3D identity\nL/R = red-front image side\nEyes: LOCAL contour sample IDs\nB01 rear shell: unobserved\nReview detail + raw evidence sheets',font=font(18),fill='white',spacing=12)
 overview.save(out/'overview.png')
 # A part relation is deliberately not drawn as vertex-to-vertex arrows.
 sheet=Image.new('RGB',(1600,1040),'#10141a');sd=ImageDraw.Draw(sheet)
 for i,name in enumerate(['red-front','7034']):
  pic=Image.open(out/f'{name}-detail.png');pic.thumbnail((770,790));sheet.paste(pic,(i*800+(800-pic.width)//2,50));sd.text((i*800+15,12),name+' / cheek + side armor PART relation',font=font(18),fill='white')
 sd.multiline_text((20,860),'MAGENTA: cheek_R part in both images; posterior S02R has NO observed red-front counterpart.\n7034: F02R -> S02R -> S03R -> S04R bounds the rearward wedge.\nred-front: F02R / S01R / OR / M01R / F04 / F03R delimit visible frontal support.\nSame PART != same polygon or proven same physical vertices. Near-side handedness is tentative.\nYellow: eye-surround support. Green: image-local eye-rim samples; do not match sample indices.',font=font(20),fill='white',spacing=10)
 sheet.save(out/'red-front-7034-part-map.png')
 for filename,header,rows in [('observations.csv',['image','vertex_id','part','x_px','y_px','state','coordinate_confidence','correspondence_confidence','uncertainty_px','evidence'],csvrows),('correspondence.csv',['part','feature_id','description']+list(data['images']),maprows),('part-correspondence.csv',['part','description']+list(data['images']),partrows)]:
  with (out/filename).open('w',newline='') as f:wr=csv.writer(f,lineterminator="\n");wr.writerow(header);wr.writerows(rows)
 lines=['# パーツ別・共通特徴点対応表','', '座標は原本のx,y px。unobservedは未観測。tentativeは同じ3D頂点との対応を保証しない。','', '|パーツ|ID|特徴|'+'|'.join(data['images'])+'|','|---|---|---|'+'|'.join(['---']*5)+'|']
 lines+=['|'+'|'.join(row)+'|' for row in maprows]
 lines+=['','## 全パーツの頂点・辺対応','','眼・眼周囲を含むパーツ単位の対応。共通パーツ名は同一3D面の確定ではない。','','|パーツ|説明|'+'|'.join(data['images'])+'|','|---|---|'+'|'.join(['---']*5)+'|']
 lines+=['|'+'|'.join(row)+'|' for row in partrows]
 lines+=['','## 画像固有の輪郭点','','眼外周は画像名:ELnn/ERnn、トゲの見える縁の終端は画像名:RLnA/B・RRnA/B。対応は頂点単位でなくパーツ／曲線単位。全座標と辺・領域はannotations.jsonとobservations.csvを参照。','', '## 未確定対応','']
 for u in data['unresolved']:lines+=['- **'+u['id']+'** '+u['issue']+' '+u['action']]
 (out/'correspondence.md').write_text('\n'.join(lines)+'\n')
 proof['annotation_data_sha256']=digest(DATA);proof['protected_inputs_sha256']=digest(ROOT/'design/phase5a/protected-inputs.json');proof['overlay_sizes']={n:[d['width'],d['height']] for n,d in data['images'].items()};proof['generated_files_sha256']={p.name:digest(p) for p in sorted(out.iterdir()) if p.is_file()}
 (out/'validation.json').write_text(json.dumps(proof,indent=2)+'\n');print(json.dumps(proof,indent=2)[:500])
if __name__=='__main__':main()

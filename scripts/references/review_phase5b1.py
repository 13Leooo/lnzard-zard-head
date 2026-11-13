"""Make native-pixel source/projection comparisons without changing any mesh."""
import csv,json,hashlib,math,argparse
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2];ap=argparse.ArgumentParser();ap.add_argument('--output-dir',default='artifacts/phase5b1-armor-reconstruction');args=ap.parse_args();out=ROOT/args.output_dir
if (out/'validation.json').exists():raise SystemExit('Preserve existing review; use a new --output-dir containing new trial renders')
c=json.loads((ROOT/'design/phase5b1/reconstruction.json').read_text());a=json.loads((ROOT/'design/phase5a/annotations.json').read_text());proof=json.loads((out/'render-proof.json').read_text())
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def font(n):return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
# Projected-XZ triangle separation is a sufficient (not necessary) check for
# absence of 3D interior crossings, for these nondegenerate open patches.
def cross(x,y):return x[0]*y[1]-x[1]*y[0]
def clip(subject,tri):
 if cross(tri[1]-tri[0],tri[2]-tri[0])<0:tri=tri[::-1]
 poly=list(subject)
 for aa,bb in zip(tri,tri[1:]+tri[:1]):
  src=poly;poly=[]
  if not src:break
  for p,q in zip(src,src[1:]+src[:1]):
   d=cross(bb-aa,p-aa);e=cross(bb-aa,q-aa)
   if d>=-1e-10:poly.append(p)
   if (d>0 and e<0) or (d<0 and e>0):poly.append(p+(q-p)*d/(d-e))
 return abs(sum(cross(poly[i],poly[(i+1)%len(poly)]) for i in range(len(poly)))/2) if len(poly)>=3 else 0
tris=[]
for part,fs in c['parts'].items():
 for f in fs:
  for j in range(1,len(f)-1):tris.append((part,[f[0],f[j],f[j+1]]))
areas=[]
for i,(part,ids) in enumerate(tris):
 for pp,jds in tris[i+1:]:
  if part==pp:continue
  t=[np.array(c['vertices'][k]['xyz'])[[0,2]] for k in ids];u=[np.array(c['vertices'][k]['xyz'])[[0,2]] for k in jds];areas.append(clip(t,u))
maxoverlap=max(areas);assert maxoverlap<1e-8,maxoverlap
protected=json.loads((ROOT/'design/phase5b1/protected-baseline.json').read_text())
for p,h in protected.items():assert digest(ROOT/p)==h,p
summaries={};tiles=[]
for n,d in a['images'].items():
 ref=Image.open(ROOT/d['path']).convert('RGBA');render=Image.open(out/(n+'-render.png')).convert('RGBA');assert ref.size==render.size
 xy=proof['views'][n]['projected_pixels'];ori=ref.copy();overlay=ref.copy()
 translucent=render.copy();translucent.putalpha(render.getchannel('A').point(lambda v:int(v*.20)));overlay=Image.alpha_composite(ref,translucent)
 od=ImageDraw.Draw(ori);dr=ImageDraw.Draw(overlay)
 allowed=set(c['vertices']);localO={k for k in d['observations'] if ':O' in k};allowed_ref=allowed|localO
 for e in d['polylines']:
  if e['part'] not in ('forehead','central_armor','cheek_R'):continue
  if all(k in allowed_ref and d['observations'][k]['xy'] for k in e['vertices']):
   pts=[tuple(d['observations'][k]['xy']) for k in e['vertices']]
   if e['closed']:pts.append(pts[0])
   od.line(pts,fill='#ffb94b',width=2);dr.line(pts,fill='#ffb94b',width=2)
 # Reference-supported perimeter and central boundaries, no invented image creases.
 paths=[['F02L','F01','F02R'],['F02L','F03L','F04','F03R','F02R'],['F03L','F03C','F03R'],['F03C','F04'],['F02R','S02R','S03R','S04R','F02R']]
 for ids in paths:dr.line([tuple(xy[k]) for k in ids],fill='#49ffff',width=2)
 # connector seam is a design hypothesis, shown as a separate color.
 dr.line([tuple(xy[k]) for k in c['seam']['chain']],fill='#ff7af5',width=2)
 rows=[r for r in c['residuals'] if r['image']==n]
 for r in rows:
  k=r['feature_id'];ox,oy=r['observed_xy'];px,py=r['projected_xy'];rad=4
  for dd in [od,dr]:dd.ellipse((ox-rad,oy-rad,ox+rad,oy+rad),outline='#ffb94b',width=2)
  dr.line((ox,oy,px,py),fill='white',width=1);dr.line((px-4,py,px+4,py),fill='#49ffff',width=2);dr.line((px,py-4,px,py+4),fill='#49ffff',width=2);dr.text((px+5,py+4),k,font=font(12),fill='#49ffff',stroke_width=1,stroke_fill='black')
 ori.convert('RGB').save(out/(n+'-reference-points.png'));overlay.convert('RGB').save(out/(n+'-projection-overlay.png'))
 # Camera-only diagnostic: same shape, alignment fixed, yaw +/-7 degrees.
 sensitivity=ref.copy();dd=ImageDraw.Draw(sensitivity)
 for r in rows:
  pts=[tuple(v['projected_xy']) for v in r['yaw_only_sensitivity']];dd.line([pts[0],tuple(r['projected_xy']),pts[1]],fill='#ffffff',width=1)
  for x,y in pts:dd.ellipse((x-3,y-3,x+3,y+3),outline='#c080ff')
 sensitivity.convert('RGB').save(out/(n+'-camera-sensitivity.png'))
 crop=d['display']['detail']['crop_xyxy'];crop=[max(0,crop[0]-10),max(0,crop[1]-10),min(d['width'],crop[2]+10),min(d['height'],crop[3]+10)]
 sheet=Image.new('RGB',(1800,720),'#121821');sd=ImageDraw.Draw(sheet)
 flat=Image.alpha_composite(Image.new('RGBA',render.size,(22,28,38,255)),render)
 for j,(im,label) in enumerate([(ori,'SOURCE: orange = observations'),(flat,'TRIAL: exactly two open armor parts'),(overlay,'OVERLAY: cyan = projection / pink = inferred seam')]):
  im=im.crop(crop).convert('RGB');im.thumbnail((580,595));sheet.paste(im,(j*600+(600-im.width)//2,55));sd.text((j*600+10,16),label,font=font(15),fill='white')
 sd.text((10,675),n+' | Same native pixels & crop in all panes. No per-pane alignment. Source identity / camera remain tentative.',font=font(16),fill='white');sheet.save(out/(n+'-comparison.png'));thumb=sheet.resize((1500,600));tiles.append(thumb)
 errs=[r['residual_px'] for r in rows];summaries[n]={'observations':len(errs),'mean_px':sum(errs)/len(errs),'max_px':max(errs),'warning':'training-set soft reprojection residual; not independent geometry validation'}
allim=Image.new('RGB',(1500,600*5),'#121821')
for i,t in enumerate(tiles):allim.paste(t,(0,600*i))
allim.save(out/'comparison-overview.png')
with (out/'control-point-correspondence.csv').open('w',newline='') as f:
 wr=csv.writer(f,lineterminator='\n');wr.writerow(['control_id','x','y','z','coordinate_status','source_observation','source_x','source_y','identity_status','soft_weight'])
 for k,v in c['vertices'].items():
  for s in v['sources']:wr.writerow([k,*v['xyz'],v['coordinate_status'],s['observation_id'],*s['xy'],s['identity_status'],s['soft_weight']])
with (out/'reprojection-residuals.csv').open('w',newline='') as f:
 wr=csv.writer(f,lineterminator='\n');wr.writerow(['image','feature','observed_x','observed_y','projected_x','projected_y','residual_px','soft_weight','identity_status'])
 for r in c['residuals']:wr.writerow([r['image'],r['feature_id'],*r['observed_xy'],*r['projected_xy'],r['residual_px'],r['soft_weight'],r['identity_status']])
build=json.loads((out/'build-proof.json').read_text());meshmap={}
for name,g in build['geometry'].items():
 for i,k in enumerate(g['ids']):
  assert math.dist(g['vertices'][i],c['vertices'][k]['xyz'])<1e-6
  meshmap.setdefault(k,[]).append({'object':name,'vertex_index':i,'xyz_saved_float32':g['vertices'][i]})
(out/'mesh-vertex-map.json').write_text(json.dumps(meshmap,indent=2)+'\n')
lines=['# 2D特徴点 ↔ 3D制御点（すべて推定座標）','','座標は無次元。共通IDは設計仮説で、同一物理点の確定ではない。','','|ID|仮XYZ|画像の根拠（括弧内は対応信頼度）|','|---|---|---|']
for k,v in c['vertices'].items():lines.append('|'+k+'|'+', '.join(f'{x:.4f}' for x in v['xyz'])+'|'+'; '.join(s['observation_id']+' ('+s['identity_status']+')' for s in v['sources'])+'|')
lines+=['','## 面構成','','中央装甲：'+str(c['parts']['CentralArmor']),'','右側面装甲：'+str(c['parts']['RightWedgeArmor']),'','後方楔の四辺は7034のF02R/S02R/S03R/S04Rに対応。内部の対角分割は描画のための仮分割。F02R/F03R/F04の共有辺とS04Rへ至る接続面は設計仮説で、写真から確定した接合線ではない。左側面、眼、口、顎、トゲ、後頭部のメッシュは存在しない。']
(out/'control-point-correspondence.md').write_text('\n'.join(lines)+'\n')
validation={'protected_baseline_files_unchanged':len(protected),'cross_part_max_XZ_triangle_overlap_area':maxoverlap,'intersection_interpretation':'Disjoint projected interiors imply no cross-part interior intersection for these patches; shared boundary is intentional. Open surfaces have no wall/clearance validation.','shared_seam_max_gap':proof['shared_seam_max_gap'],'native_vs_analytic_projection_max_px':max(p['analytic_projection_max_difference_px'] for p in proof['views'].values()),'reprojection':summaries,'reconstruction_sha256':digest(ROOT/'design/phase5b1/reconstruction.json'),'blender_sha256':digest(out/'zard-phase5b1-two-armor-trial.blend'),'stop':'No Phase5B-2 without review.'}
validation['files_sha256']={p.name:digest(p) for p in out.iterdir() if p.is_file() and p.name!='validation.json'}
(out/'validation.json').write_text(json.dumps(validation,indent=2)+'\n');print(json.dumps({k:v for k,v in validation.items() if k!='files_sha256'},indent=2))

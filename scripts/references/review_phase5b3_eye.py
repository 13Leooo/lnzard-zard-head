"""Native-pixel eye comparisons, curve correspondences and immutable armor audit."""
import json,hashlib,subprocess,csv,math,argparse
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2];ap=argparse.ArgumentParser();ap.add_argument('--output-dir',default='artifacts/phase5b3-right-eye');arg=ap.parse_args();out=ROOT/arg.output_dir;assert not (out/'validation.json').exists(),'Use new output directory'
BASE='e039fde0ae77c98258f1168a31d747d004e07e3f';cfg=json.loads((ROOT/'design/phase5b3/eye-placement.json').read_text());a=json.loads((ROOT/'design/phase5a/annotations.json').read_text());bp=json.loads((out/'build-proof.json').read_text());rp=json.loads((out/'render-proof.json').read_text());old=json.loads((ROOT/'artifacts/phase5b2-symmetric-armor/build-proof.json').read_text())['geometry'];sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
paths=subprocess.check_output(['git','ls-tree','-r','--name-only',BASE],cwd=ROOT,text=True).splitlines();subprocess.run(['git','diff','--exit-code',BASE,'--',*paths],cwd=ROOT,check=True,stdout=subprocess.DEVNULL);protected={p:sha(ROOT/p) for p in paths}
assert bp['armor_before']==bp['armor_after']
for name,g in old.items():
 for k in ['vertices','faces','normals']:assert g[k]==bp['armor_after'][name][k]
coords={name:dict(zip(gg['ids'],bp['armor_after'][name]['vertices'])) for name,gg in old.items()}
mirror=lambda p:[-p[0],p[1],p[2]];mid=lambda k:k[:-1]+'L' if k.endswith('R') else k
err=max(math.dist(mirror(v),coords['LeftWedgeArmor'][mid(k)]) for k,v in coords['RightWedgeArmor'].items());assert err==0
cg=coords['CentralArmor'];cerr=max(math.dist(mirror(v),cg[mid(k)]) for k,v in cg.items() if not k.endswith('L'));assert cerr==0
seam=max(math.dist(cg[k],coords[part][k]) for part,side in [('RightWedgeArmor','R'),('LeftWedgeArmor','L')] for k in ['F02'+side,'F03'+side,'F04']);assert seam==0
for view in cfg['cameras']:assert rp['views'][view]['armor_projection_change_px']==0
summaries={};layout={};tiles=[];rows=[];max_outline_diff=0
for name,d in a['images'].items():
 ref=Image.open(ROOT/d['path']).convert('RGBA');render=Image.open(out/(name+'-render.png')).convert('RGBA');assert ref.size==render.size
 points=rp['views'][name]['outer_rim_projected_pixels'];ori=ref.copy();overlay=ref.copy();od=ImageDraw.Draw(ori);dr=ImageDraw.Draw(overlay)
 source=[m for m in cfg['mapping'] if m['image']==name];obspts=[tuple(m['observed_xy']) for m in source];od.line(obspts+[obspts[0]],fill='#ffba55',width=2);dr.line(obspts+[obspts[0]],fill='#ffba55',width=2);dr.line([tuple(p) for p in points]+[tuple(points[0])],fill='#42ffff',width=2)
 errors=[]
 for m in source:
  k=m['observation_id'];assert a['images'][name]['observations'][k]['xy']==m['observed_xy'];idx=int(m['control_segment'][0].split('_')[-1]);t=m['segment_fraction'];q=[(1-t)*points[idx][i]+t*points[(idx+1)%len(points)][i] for i in range(2)];diff=math.dist(q,m['projected_xy']);max_outline_diff=max(max_outline_diff,diff);assert diff<.005
  x,y=m['observed_xy'];qx,qy=q;error=math.dist(q,m['observed_xy']);errors.append(error)
  for dd in [od,dr]:dd.ellipse((x-3,y-3,x+3,y+3),outline='#ffba55',width=2)
  dr.line((x,y,qx,qy),fill='white');label=k.split(':')[-1];ff=font(11 if ref.width>1000 else 8);bb=od.textbbox((0,0),label,font=ff);mx=sum(p[0] for p in obspts)/len(obspts);my=sum(p[1] for p in obspts)/len(obspts);lx=x+7 if x>=mx else x-7-(bb[2]-bb[0]);ly=y+5 if y>=my else y-6-(bb[3]-bb[1]);od.text((lx,ly),label,font=ff,fill='#ffba55',stroke_width=1,stroke_fill='black');dr.ellipse((qx-2,qy-2,qx+2,qy+2),fill='#42ffff')
  rows.append([name,k,*m['observed_xy'],*m['control_segment'],t,m['angle_candidate_rad'],*m['xyz_candidate'],*q,error,m['identity']])
 ori.convert('RGB').save(out/(name+'-reference-rim.png'));overlay.convert('RGB').save(out/(name+'-contour-overlay.png'))
 summaries[name]={'samples':len(errors),'mean_px':sum(errors)/len(errors),'max_px':max(errors),'interpretation':'fitted point-to-projected-curve discrepancy; not physical shape error or independent validation'}
 nativecrop=d['display']['detail']['crop_xyxy'];allpts=obspts+[tuple(p) for p in points];margin=42 if ref.width>1000 else 30;eyecrop=[max(0,math.floor(min(p[0] for p in allpts))-margin),max(0,math.floor(min(p[1] for p in allpts))-margin),min(d['width'],math.ceil(max(p[0] for p in allpts))+margin),min(d['height'],math.ceil(max(p[1] for p in allpts))+margin)]
 flat=Image.alpha_composite(Image.new('RGBA',render.size,(20,26,35,255)),render);scales={}
 for suffix,crop in [('comparison',nativecrop),('eye-detail',eyecrop)]:
  sheet=Image.new('RGB',(1800,710),'#141a23');sd=ImageDraw.Draw(sheet);imdata=[(ori,'SOURCE / orange = sampled rim'),(flat,'TRIAL / only right outer ring + support'),(overlay,'OVERLAY / cyan = actual saved rim')]
  for j,(im,label) in enumerate(imdata):
   im=im.crop(crop).convert('RGB');factor=min(580/im.width,580/im.height);im=im.resize((round(im.width*factor),round(im.height*factor)),Image.Resampling.LANCZOS);sheet.paste(im,(j*600+(600-im.width)//2,55));sd.text((j*600+10,14),label,font=font(16),fill='white')
  scales[suffix]={'crop_original_xyxy':crop,'display_factor':factor,'map':'u=factor*(x-crop_x0), v=factor*(y-crop_y0); pane centering is display only'}
  sd.multiline_text((12,650),name+' | Same native camera, crop and factor in all panes. Fixed inherited orthographic camera.\nCircle-based surface-following rim; internal lens / LED hardware absent. Matching remains uncertain.',font=font(17),fill='white',spacing=8);sheet.save(out/(name+'-'+suffix+'.png'))
  if suffix=='comparison':tiles.append(sheet.resize((1500,592)))
 layout[name]=scales
allim=Image.new('RGB',(1500,len(tiles)*592),'#141a23')
for i,tile in enumerate(tiles):allim.paste(tile,(0,i*592))
allim.save(out/'reference-comparisons.png');(out/'comparison-layout.json').write_text(json.dumps(layout,indent=2)+'\n')
# Canonical views are not source-photo registrations.
canonical=Image.new('RGB',(1800,650),'#141a23');dd=ImageDraw.Draw(canonical)
for i,name in enumerate(['front','oblique-right','right']):
 im=Image.open(out/(name+'-render.png')).convert('RGBA');im=Image.alpha_composite(Image.new('RGBA',im.size,(20,26,35,255)),im).convert('RGB').resize((600,600));canonical.paste(im,(i*600,35));dd.text((i*600+15,8),name+' / same saved trial',font=font(18),fill='white')
canonical.save(out/'three-view-overview.png')
with (out/'rim-observation-correspondence.csv').open('w',newline='') as f:
 wr=csv.writer(f,lineterminator='\n');wr.writerow(['image','source_observation','source_x','source_y','control_start','control_end','segment_fraction','scaffold_angle_rad','candidate_x','candidate_y','candidate_z','projected_x','projected_y','curve_residual_px','identity']);wr.writerows(rows)
ring=bp['all_geometry']['EyeR_OuterRing']['vertices'];contacts={x['sample']:x for x in cfg['contacts'] if x['band']=='ring_outer_top'}
with (out/'outer-rim-controls.csv').open('w',newline='') as f:
 wr=csv.writer(f,lineterminator='\n');wr.writerow(['control_id','mesh','vertex_index','x','y','z','angle_rad','support_armor','support_triangle','foot_x','foot_y','foot_z','evidence_status'])
 for i,v in enumerate(ring[:cfg['parameters']['segments']]):
  con=contacts[i];wr.writerow([f'ER_OUT_{i:03}','EyeR_OuterRing',i,*v,i*2*math.pi/cfg['parameters']['segments'],con['armor'],con['triangle'],*con['foot_xyz'],'estimated curve sample; correspondence via image-local projected curve nearest point'])
lines=['# 右眼輪郭観測 ↔ 3Dリング制御点（対応候補）','','各ER番号は画像固有。異なる画像のER01を同じ実物頂点として扱わない。2つの制御点と補間率は、投影輪郭上の最近接位置を示す仮対応。全3D座標・支持点はouter-rim-controls.csv、全補間座標はrim-observation-correspondence.csv。','','|画像観測ID|原画xy|制御点区間|補間率|仮角度rad|投影残差px|','|---|---|---|---:|---:|---:|']
for row in rows:lines.append('|'+row[1]+'|'+str(row[2:4])+'|'+row[4]+' → '+row[5]+'|'+f'{row[6]:.4f}|{row[7]:.4f}|{row[13]:.2f}'+'|')
(out/'rim-correspondence.md').write_text('\n'.join(lines)+'\n')
(out/'protected-baseline.json').write_text(json.dumps(protected,indent=2)+'\n')
validation={'armor_exactly_unchanged':bp['armor_before']==bp['armor_after'],'armor_mirror_error':err,'central_mirror_error':cerr,'armor_shared_seam_gap':seam,'source_camera_armor_projection_change_px':{n:rp['views'][n]['armor_projection_change_px'] for n in cfg['cameras']},'reload_unchanged':rp['reload_unchanged'],'only_right_eye_added':rp['one_right_ring_no_left_eye'],'mounting_samples':rp['mounting_sample_check'],'ring_support_contact':json.loads((out/'support-contact.json').read_text()),'outline_native_vs_fit_max_px':max_outline_diff,'source_contour_residuals':summaries,'protected_baseline_files':len(protected),'eye_data_sha256':sha(ROOT/'design/phase5b3/eye-placement.json'),'new_blend_sha256':sha(out/'zard-phase5b3-right-eye-trial.blend'),'stop':'Review by L-Nzard and ChatGPT required; no5B4'};validation['files_sha256']={p.name:sha(p) for p in out.iterdir() if p.is_file() and p.name!='validation.json'};(out/'validation.json').write_text(json.dumps(validation,indent=2)+'\n');print(json.dumps({k:v for k,v in validation.items() if k!='files_sha256'},indent=2))

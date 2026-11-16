"""Read-only baseline checks, mirror provenance and review sheets for Phase5B2.
python scripts/references/review_phase5b2.py --output-dir NEW_RENDER_DIR
"""
import json,hashlib,subprocess,math,csv,argparse
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2];ap=argparse.ArgumentParser();ap.add_argument('--output-dir',default='artifacts/phase5b2-symmetric-armor');args=ap.parse_args();out=ROOT/args.output_dir
assert not (out/'validation.json').exists(),'Preserve review evidence; use a new directory'
BASE='5769edc89ae237a2cd9cd5e36f137b06043d385e';old=ROOT/'artifacts/phase5b1-armor-reconstruction';bp=json.loads((out/'build-proof.json').read_text());rp=json.loads((out/'render-proof.json').read_text());g=bp['geometry'];cfg=json.loads((ROOT/'design/phase5b1/reconstruction.json').read_text());obs=json.loads((ROOT/'design/phase5a/annotations.json').read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
paths=subprocess.check_output(['git','ls-tree','-r','--name-only',BASE],cwd=ROOT,text=True).splitlines();subprocess.run(['git','diff','--exit-code',BASE,'--',*paths],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
protected={p:sha(ROOT/p) for p in paths}
# Actual Blender tessellation is tested in 3D. Projected overlap alone is
# not treated as physical intersection; shared boundaries are intentional.
cross=lambda x,y:x[0]*y[1]-x[1]*y[0]
def intersect_area(t,u):
 if cross(u[1]-u[0],u[2]-u[0])<0:u=u[::-1]
 p=t[:]
 for a,b in zip(u,u[1:]+u[:1]):
  q=p;p=[]
  if not q:break
  for x,y in zip(q,q[1:]+q[:1]):
   d=cross(b-a,x-a);e=cross(b-a,y-a)
   if d>=-1e-12:p.append(x)
   if (d>0 and e<0) or (d<0 and e>0):p.append(x+(y-x)*d/(d-e))
 return abs(sum(cross(p[i],p[(i+1)%len(p)]) for i in range(len(p)))/2) if len(p)>2 else 0
tess=json.loads((out/'evaluated-triangles.json').read_text());assert tess['blend_sha256']==bp['new_blend_sha256']
tris=[]
for name,gg in tess['geometry'].items():
 for f in gg['triangles']:
  tri=[np.array(gg['vertices'][j]) for j in f];assert np.linalg.norm(np.cross(tri[1]-tri[0],tri[2]-tri[0]))>1e-8;tris.append((name,tri))
def triangle_inside(p,t):
 v,w,q=t[1]-t[0],t[2]-t[0],p-t[0];uv=np.linalg.solve(np.array([[v@v,v@w],[v@w,w@w]]),np.array([v@q,w@q]));return uv[0]>=-1e-7 and uv[1]>=-1e-7 and sum(uv)<=1+1e-7
def crossing(t,u):
 nt=np.cross(t[1]-t[0],t[2]-t[0]);nt/=np.linalg.norm(nt);nu=np.cross(u[1]-u[0],u[2]-u[0]);nu/=np.linalg.norm(nu)
 if np.linalg.norm(np.cross(nt,nu))<1e-7:
  if abs(nt@(u[0]-t[0]))>1e-7:return False
  axes=[i for i in range(3) if i!=int(np.argmax(np.abs(nt)))];return intersect_area([p[axes] for p in t],[p[axes] for p in u])>1e-9
 common=[p for p in t if any(np.linalg.norm(p-q)<1e-7 for q in u)]
 def allowed(p):
  if any(np.linalg.norm(p-q)<1e-6 for q in common):return True
  if len(common)==2:
   v=common[1]-common[0];r=float((p-common[0])@v/(v@v));return -1e-7<=r<=1+1e-7 and np.linalg.norm(p-common[0]-r*v)<1e-6
  return False
 for a,b,n in [(t,u,nu),(u,t,nt)]:
  for p,q in zip(a,a[1:]+a[:1]):
   den=n@(q-p)
   if abs(den)<1e-10:continue
   v=float(n@(b[0]-p)/den)
   if -1e-7<=v<=1+1e-7:
    hit=p+v*(q-p)
    if triangle_inside(hit,b) and not allowed(hit):return True
 return False
crossings=[(i,j) for i,(_,t) in enumerate(tris) for j,(_,u) in enumerate(tris) if j>i and crossing(t,u)];assert not crossings,crossings
# Central mirrored normals include faces, not just vertex positions.
cg=g['CentralArmor'];ids=cg['ids'];normals={frozenset(ids[i] for i in f):n for f,n in zip(cg['faces'],cg['normals'])};mirrorid=lambda k:k[:-1]+('L' if k[-1]=='R' else 'R') if k.endswith(('L','R')) else k
cnerr=max(math.dist([-n[0],n[1],n[2]],normals[frozenset(mirrorid(k) for k in ks)]) for ks,n in normals.items());assert cnerr<1e-6
controls={};rows=[]
for part,gg in g.items():
 for i,(k,v) in enumerate(zip(gg['ids'],gg['vertices'])):
  mirrored=k.endswith('L');src=k[:-1]+'R' if mirrored else k
  status='mirror_estimate_not_left_observation' if mirrored else 'unchanged_5B1_3D_estimate_from_2D_constraints'
  ent=controls.setdefault(k,{'xyz':v,'status':status,'source_control':src,'source_phase5b1_observations':cfg['vertices'][src]['sources'],'object_vertices':[]})
  assert ent['xyz']==v;ent['object_vertices'].append({'object':part,'index':i});rows.append([part,i,k,*v,status,src])
policy={'phase':'5B-2','baseline':BASE,'mirror_plane':'X=0','transform':'x_left=-x_right; y_left=y_right; z_left=z_right','face_rule':'mirror positions and reverse vertex order; no normal flip modifier','central_changes':bp['changes'],'controls':controls,'no_refit':True,'left_observations_used':False,'right_evidence':'2D manually observed anchors from5A; all3D depths remain5B1 estimates','scope':'3 open armor surfaces only; no eyes/mouth/chin/spikes/rear/manufacturing','source_blend_sha256':bp['source_blend_sha256'],'new_blend_sha256':bp['new_blend_sha256'],'7034_camera':'copied unchanged from5B1 Ref_7034; same native658x1536; same5B1 lights; samples16 vs12','regular_views':'front0/0; oblique +/-45/8; sides +/-90/0; target(0,.7,0), orthographic4.6,960x960; symmetric lighting','caution':'Left points reference mirrored R source controls; existing5A L observations are preserved but not fitted.'}
# This export is a derived snapshot beside each new review; authoritative new
# model provenance is copied to design/phase5b2 during initial task assembly.
(out/'symmetry-provenance.json').write_text(json.dumps(policy,indent=2)+'\n');(out/'protected-baseline.json').write_text(json.dumps(protected,indent=2)+'\n')
with (out/'control-point-map.csv').open('w',newline='') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(['object','vertex_index','control_id','x','y','z','status','source5B1_control']);w.writerows(rows)
# Five standardized camera directions, common framing.
views=['front','oblique-right','oblique-left','right','left'];canvas=Image.new('RGB',(1800,1280),'#141a23');draw=ImageDraw.Draw(canvas)
for i,n in enumerate(views):
 im=Image.open(out/(n+'-render.png')).convert('RGBA');im=Image.alpha_composite(Image.new('RGBA',im.size,(20,26,35,255)),im).convert('RGB');im=im.resize((600,600));canvas.paste(im,((i%3)*600,(i//3)*640+30));draw.text(((i%3)*600+12,(i//3)*640+8),n+' / same symmetric trial',font=font(18),fill='white')
draw.multiline_text((1220,720),'Phase 5B-2\n3 open armor surfaces\nRed: central / Blue: L + R\nX=0 exact mirror\nLeft = mirror estimate\nNo left-image measurement\nNo added face features',font=font(22),fill='white',spacing=14);canvas.save(out/'five-view-overview.png')
# Native 7034 overlay: observed anchors, old/new projected R perimeter.
ref=Image.open(ROOT/obs['images']['7034']['path']).convert('RGBA');rxy=rp['views']['7034']['projected_pixels']['RightWedgeArmor'];bxy=json.loads((old/'render-proof.json').read_text())['views']['7034']['projected_pixels'];overlay=ref.copy();d=ImageDraw.Draw(overlay)
perimeter=['F02R','S02R','S03R','S04R','F02R'];d.line([tuple(bxy[k]) for k in perimeter],fill='#ffb45a',width=4);d.line([tuple(rxy[k]) for k in perimeter],fill='#4fffff',width=2)
for k in perimeter[:-1]:
 x,y=obs['images']['7034']['observations'][k]['xy'];d.ellipse((x-4,y-4,x+4,y+4),outline='#80ff70',width=2);x,y=rxy[k];d.text((x+5,y+5),k,font=font(12),fill='#4fffff',stroke_width=1,stroke_fill='black')
overlay.convert('RGB').save(out/'7034-right-projection-overlay.png')
crop=[85,395,510,810];sheet=Image.new('RGB',(2000,700),'#141a23');sd=ImageDraw.Draw(sheet)
for i,(im,label) in enumerate([(ref,'7034 ORIGINAL'),(Image.open(old/'7034-render.png'),'5B1 APPROVED BASELINE'),(Image.open(out/'7034-render.png'),'5B2 + MIRRORED LEFT'),(overlay,'R PROJECTION: old orange / new cyan')]):
 im=im.convert('RGBA').crop(crop);im=Image.alpha_composite(Image.new('RGBA',im.size,(20,26,35,255)),im).convert('RGB');im.thumbnail((480,560));sheet.paste(im,(i*500+(500-im.width)//2,65));sd.text((i*500+8,15),label,font=font(15),fill='white')
sd.multiline_text((12,590),'All panes: same native7034 pixel coordinates, crop and display scale. Right control projections unchanged: 0px.\nNew left armor may appear behind the right lower edge; full-frame color/occlusion need not match.\nGreen rings = original observations; cyan lines = unchanged right model prediction. Left remains inferred.',font=font(18),fill='white',spacing=12);sheet.save(out/'7034-comparison.png')
# Geometric front symmetry with control IDs, no stochastic image-symmetry claim.
front=Image.open(out/'front-render.png').convert('RGBA');front=Image.alpha_composite(Image.new('RGBA',front.size,(20,26,35,255)),front);d=ImageDraw.Draw(front);d.line((480,0,480,960),fill='#ffffff',width=1)
for part,pp in rp['views']['front']['projected_pixels'].items():
 for k,(x,y) in pp.items():d.ellipse((x-3,y-3,x+3,y+3),fill='#70ffea');d.text((x+5,y+4),k,font=font(13),fill='#70ffea',stroke_width=1,stroke_fill='black')
front.convert('RGB').save(out/'front-symmetry-overlay.png')
validation={k:rp[k] for k in ['mirror_vertex_error','central_mirror_vertex_error','mirror_normals_max_error','opposite_shared_edge_winding','normals_forward_or_outward','front_projection_mirror_error_px','7034_right_projection_max_change_px','reload_unchanged']};validation.update({'central_mirror_normals_max_error':cnerr,'non_degenerate_evaluated_triangles':len(tris),'unexpected_triangle_intersections':crossings,'intersection_check':'Saved Blender tessellation checked in3D, every triangle pair including same-object pairs. Coplanar positive-area overlaps and noncoplanar crossings outside shared boundaries rejected. Positional tolerance1e-6 units, coplanar overlap area1e-9. No solid/thickness test.','protected_baseline_files':len(protected),'protected_baseline_unchanged':True,'seam_max_gap':max(x['gap'] for x in rp['seams']),'exactly_three_meshes':set(g)=={'CentralArmor','LeftWedgeArmor','RightWedgeArmor'},'new_blend_sha256':sha(out/'zard-phase5b2-symmetric-armor.blend'),'stop':'Await L-Nzard and ChatGPT; no5B3'})
validation['files_sha256']={p.name:sha(p) for p in out.iterdir() if p.is_file() and p.name!='validation.json'};(out/'validation.json').write_text(json.dumps(validation,indent=2)+'\n');print(json.dumps({k:v for k,v in validation.items() if k!='files_sha256'},indent=2))

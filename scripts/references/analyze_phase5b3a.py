import json,math
from pathlib import Path
import numpy as np
import argparse
ap=argparse.ArgumentParser();ap.add_argument('--output-dir',default='artifacts/phase5b3a-geometry-analysis');args=ap.parse_args()
R=Path(__file__).resolve().parents[2];o=R/args.output_dir
assert not (o/'validation.json').exists(),'Preserve STEP1 results; use new output directory'
d=json.load(open(o/'mesh-audit.json'));g=d['parts'];V={v['feature']:np.array(v['xyz']) for p in g.values() for v in p['vertices']}
def project(p,view):
 c=d['views'][view];m=np.array(c['camera_matrix_world']);r,u=m[:3,0],m[:3,1];pos=m[:3,3];w,h=c['resolution'];s=max(w,h)/c['ortho_scale'];return np.array([w/2+s*((p-pos)@r),h/2-s*((p-pos)@u)])
def ray(xy,view):
 c=d['views'][view];m=np.array(c['camera_matrix_world']);w,h=c['resolution'];s=max(w,h)/c['ortho_scale'];origin=m[:3,3]+m[:3,0]*(xy[0]-w/2)/s+m[:3,1]*(h/2-xy[1])/s;return origin,-m[:3,2]
def hit(xy):
 ori,di=ray(xy,'red-front');hits=[]
 for name,p in g.items():
  if name=='LeftWedgeArmor':continue
  for ti,tri in enumerate(p['triangles']):
   a,b,c=[np.array(p['vertices'][j]['xyz']) for j in tri];e,f=b-a,c-a;cr=np.cross(di,f);det=e@cr
   if abs(det)<1e-9:continue
   aa=ori-a;u=aa@cr/det;cr2=np.cross(aa,e);v=di@cr2/det;t=f@cr2/det
   if u>=0 and v>=0 and u+v<=1 and t>0:hits.append((t,ori+t*di,name,ti))
 return min(hits,key=lambda x:x[0])
I=hit([705,610]);top,bot=V['F02R'],V['S04R'];sview=np.array(d['views']['7034']['camera_matrix_world'])[:3,2];qtop=project(top,'red-front');qdelta=project(bot,'red-front')-qtop;qr=project(top+sview,'red-front')-qtop
solution=np.linalg.solve(np.stack([qdelta,qr],axis=1),np.array([890,565])-qtop);t,lam=solution;U0=top+t*(bot-top);UB=U0+lam*sview
# A uses same height as B, with unmodified silhouette ridge.
ta=(565-qtop[1])/qdelta[1];UA=top+ta*(bot-top)
print('I',I,'U0',U0,'UB',UB,'t/lambda',solution,'UA',UA)
print('native A/B',project(UA,'red-front'),project(UB,'red-front'),'7034shift',np.linalg.norm(project(UB,'7034')-project(U0,'7034')))
def inside(p,poly):
 xs=[]
 for a,b in zip(poly,poly[1:]+poly[:1]):xs.append(np.cross(np.r_[b-a,0],np.r_[p-a,0])[2])
 return min(xs)>=-1e-6 or max(xs)<=1e-6
for name,U in [('A',UA),('B',UB)]:
 poly=[project(V['F04'],'red-front'),project(I[1],'red-front'),project(U,'red-front'),project(bot,'red-front')];rim=d['views']['red-front']['eye_outer_curve'];print(name,'outside frozen rim',sum(not inside(np.array(p),poly) for p in rim),'of',len(rim));print('poly',poly)
proposal={'scope':'STEP1 numeric design sketches only, no geometry generated or mesh edited','white_line_image':{'found':False,'direct_comparison':False,'search':'registered references/manifest; repository names and docs; available library/shared upload dirs; no user white-line instruction input identified','do_not_confuse':'prior residual/camera diagnostic white lines are not user correction image'},'boundary_interpretation':{'V':'central V/nose anchor F04, not mouth/chin V','I':'new inner upper junction; design hypothesis on existing central surface','U':'new upper outer corner on/near frontal silhouette ridge','B':'S04R retained bottom outer anchor; source red mouth corner is not forced to same point','reference_red_template_I_xy':[705,610],'reference_red_template_U_xy':[890,565],'template_status':'inferred schematic from textual four boundaries and eye placement, NOT traced user white line; no manufacturing dimensions; corners require review'},'anchor_coordinates':{k:V[k].tolist() for k in ['F01','F02R','F03R','F03C','F04','S02R','S03R','S04R']},'I_design_point':{'xyz':I[1].tolist(),'surface_object':I[2],'triangle_index':I[3],'construction':'ray from red-front template pixel intersects current surface; not a new measurement'},'A':{'upper_outer_xyz':UA.tolist(),'front_polygon':[project(V['F04'],'red-front').tolist(),project(I[1],'red-front').tolist(),project(UA,'red-front').tolist(),project(bot,'red-front').tolist()],'construction':'add I and U_A on current surface/ridge; repartition existing C/R surface regions, keep all surface folds/positions; old F03R can remain internal','effect':'four-sided surface REGION possible; visual outer contour, ridge and ring kink unchanged; not necessarily full eye containment'},'B':{'original_edge_point_xyz':U0.tolist(),'proposed_upper_outer_xyz':UB.tolist(),'design_displacement_xyz':(UB-U0).tolist(),'displacement_magnitude':float(abs(lam)),'edge_fraction':float(t),'camera7034_outward_ray':sview.tolist(),'front_polygon':[project(V['F04'],'red-front').tolist(),project(I[1],'red-front').tolist(),project(UB,'red-front').tolist(),project(bot,'red-front').tolist()],'construction':'split R:E03, move NEW split vertex along fixed7034 orthographic viewing ray; preserve original anchor coordinates; repartition incident existing faces, not overlay a plate','7034_candidate_point_projection_change_px':float(np.linalg.norm(project(UB,'7034')-project(U0,'7034'))),'caution':'sketch not implementation; full shape/occlusion and fixed ring support compatibility not verified'},'views':{}}
for view in d['views']:
 proposal['views'][view]={'I':project(I[1],view).tolist(),'V':project(V['F04'],view).tolist(),'bottom':project(bot,view).tolist(),'A_U':project(UA,view).tolist(),'B_U':project(UB,view).tolist(),'B_original_edge_point':project(U0,view).tolist()}

# Numerical risk sketch only: split current incident triangles at U0 and move
# the new split point to UB. NO Blender geometry created or edited.
current=[];hypothetical=[]
for name,part in g.items():
 for tri in part['triangles']:
  kk=[part['vertices'][j]['feature'] for j in tri];pts=[np.array(part['vertices'][j]['xyz']) for j in tri];current.append(pts)
  if name=='RightWedgeArmor' and set(kk)=={'F02R','S03R','S04R'}:
   hypothetical.extend([[V['F02R'],V['S03R'],UB],[UB,V['S03R'],V['S04R']]])
  elif name=='RightWedgeArmor' and set(kk)=={'F02R','F03R','S04R'}:
   hypothetical.extend([[V['F02R'],V['F03R'],UB],[UB,V['F03R'],V['S04R']]])
  else:hypothetical.append(pts)
eye=json.load(open(R/'design/phase5b3/eye-placement.json'));nf=np.array(eye['support_facet']['normal'])
def distance_to_candidate(point,tris):
 origin=np.array(point)+nf;di=-nf;hits=[]
 for aa,bb,cc in tris:
  ee,ff=bb-aa,cc-aa;cr=np.cross(di,ff);det=ee@cr
  if abs(det)<1e-9:continue
  tv=origin-aa;u=tv@cr/det;cr2=np.cross(tv,ee);v=di@cr2/det;tt=ff@cr2/det
  if u>=-1e-7 and v>=-1e-7 and u+v<=1+1e-7 and tt>=0:hits.append(tt-1)
 return min(hits) if hits else None
frozen_geometry=json.load(open(R/'artifacts/phase5b3-right-eye/build-proof.json'))['all_geometry'];N=eye['parameters']['segments']
def frozen_points(band):
 name='EyeR_OuterRing' if band.startswith('ring') else 'EyeR_AnnularSupport';vs=frozen_geometry[name]['vertices'];base=len(vs)//2
 if band.endswith('outer_top'):return vs[:N]
 if band.endswith('outer_base'):return vs[base:base+N]
 return vs[-N:]
risk={}
for band in ['ring_outer_top','ring_outer_base','ring_inner_base','support_outer_base','support_inner_base']:
 before=[distance_to_candidate(x,current) for x in frozen_points(band)];after=[distance_to_candidate(x,hypothetical) for x in frozen_points(band)]
 risk[band]={'current_min':min(x for x in before if x is not None),'candidate_B_min':min(x for x in after if x is not None),'candidate_B_missing_count':sum(x is None for x in after),'current_missing_count':sum(x is None for x in before),'candidate_B_negative_count':sum(x is not None and x<0 for x in after),'sample_count':len(after),'meaning':'numeric split-point displacement sketch; signed distance along support normal; not an implemented or rendered mesh'}
proposal['B']['fixed_ring_risk_numeric_only']=risk
proposal['B']['displacement_dot_support_normal']=float((UB-U0)@nf)
# Feature-angle/collinearity and coverage are image-space diagnostics only.
right=g['RightWedgeArmor'];faces={x['id']:np.array(x['normal']) for x in right['faces']}
ang=lambda a,b:math.degrees(math.acos(np.clip(a@b/(np.linalg.norm(a)*np.linalg.norm(b)),-1,1)))
proposal['diagnostics']={'internal_triangulation_angle_deg':ang(faces['R:P02'],faces['R:P03']),'front_side_ridge_angle_deg':ang(faces['R:P01'],faces['R:P02']),'front_collinearity_F03R_to_F02R_F04_px':float(abs(np.cross(np.r_[project(V['F02R'],'front')-project(V['F04'],'front'),0],np.r_[project(V['F03R'],'front')-project(V['F04'],'front'),0])[2])/np.linalg.norm(project(V['F02R'],'front')-project(V['F04'],'front'))),'coverage':{}}
for name,which in [('A',UA),('B',UB)]:
 poly=[project(V['F04'],'red-front'),project(I[1],'red-front'),project(which,'red-front'),project(bot,'red-front')]
 frozen=d['views']['red-front']['eye_outer_curve'];source=[x['xy'] for k,x in json.load(open(R/'design/phase5a/annotations.json'))['images']['red-front']['observations'].items() if ':ER' in k]
 proposal['diagnostics']['coverage'][name]={'frozen_ring_curve_samples_outside':sum(not inside(np.array(p),poly) for p in frozen),'frozen_ring_samples':len(frozen),'source_observations_outside':sum(not inside(np.array(p),poly) for p in source),'source_observations':len(source),'caution':'2D region inclusion for this provisional template only; not 3D fit or support clearance'}
proposal['B']['bbox_preserved_if_only_this_split_point_moves']=all(min(v[i] for v in V.values())<=UB[i]<=max(v[i] for v in V.values()) for i in range(3))

print('DIAGNOSTICS',proposal['diagnostics']);print('B RISK',risk)
# Review artifacts below are raster annotations only. There is no geometry API.
import csv,hashlib,subprocess,shutil
from PIL import Image,ImageDraw,ImageFont
font=lambda n:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',n)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
oldart=R/'artifacts/phase5b3-right-eye'
for view in ['front','oblique-right','right']:shutil.copyfile(oldart/(view+'-render.png'),o/('current-'+view+'.png'))
shutil.copyfile(oldart/'three-view-overview.png',o/'current-three-view.png')
def background(view):
 im=Image.open(oldart/(view+'-render.png')).convert('RGBA');return Image.alpha_composite(Image.new('RGBA',im.size,(23,29,39,255)),im).convert('RGB')
def dash(dr,pts,color,width=3,closed=False):
 if closed:pts=list(pts)+[pts[0]]
 for aa,bb in zip(pts,pts[1:]):
  aa=np.array(aa);bb=np.array(bb);dist=np.linalg.norm(bb-aa)
  for pos in np.arange(0,max(dist,.01),12):
   pa=aa+(bb-aa)*pos/max(dist,.01);pb=aa+(bb-aa)*min(dist,pos+7)/max(dist,.01);dr.line([tuple(pa),tuple(pb)],fill=color,width=width)
def shape_path(view,option):
 q=proposal['views'][view];return [q['V'],q['I'],q[option+'_U'],q['bottom']]
def label(dr,xy,text,color,size=14):
 ff=font(size);box=dr.textbbox((0,0),text,font=ff,stroke_width=2);w,h=dr._image.size;x=max(3,min(float(xy[0]),w-(box[2]-box[0])-4));y=max(3,min(float(xy[1]),h-(box[3]-box[1])-6));dr.text((x,y),text,font=ff,fill=color,stroke_width=2,stroke_fill='#121721')
# Exact Blender index map, with source polygons and x-ray edges identified.
board=Image.new('RGB',(2400,1560),'#151b25');bd=ImageDraw.Draw(board)
for row,view in enumerate(['front','oblique-right']):
 for col,kind in enumerate(['VERTEX','EDGE','POLYGON']):
  im=background(view);dd=ImageDraw.Draw(im)
  for name in ['CentralArmor','RightWedgeArmor']:
   part=g[name];points=d['views'][view]['armor_points'][name];colr='#ffbf68' if name=='CentralArmor' else '#82e8ff'
   for edge in part['edges']:
    pp=[tuple(points[k]) for k in edge['features']];dd.line(pp,fill=colr,width=2)
    if kind=='EDGE':label(dd,np.mean(pp,axis=0),edge['id'],colr,14)
   if kind=='POLYGON':
    for face in part['faces']:
     pp=[points[k] for k in face['features']];pos=np.mean(pp,axis=0);label(dd,pos,face['id'],colr,19)
  if kind=='VERTEX':
   shared={}
   for name in ['CentralArmor','RightWedgeArmor']:
    for v in g[name]['vertices']:
     p=d['views'][view]['armor_points'][name][v['feature']];k=tuple(round(x,2) for x in p);shared.setdefault(k,[]).append((v['id'],v['feature']))
   for p,vs in shared.items():
    x,y=p;dd.ellipse((x-4,y-4,x+4,y+4),fill='#f2ef76');name='/'.join(v[0] for v in vs)+' '+vs[0][1];label(dd,(x+7,y-19),name,'#f2ef76',13)
  im=im.resize((780,780));board.paste(im,(col*800+10,row*780));bd.text((col*800+18,row*780+12),view+' / '+kind+' IDs (actual mesh, X-ray)',font=font(16),fill='white')
board.save(o/'vertex-edge-face-map.png')
with (o/'mesh-id-map.csv').open('w',newline='') as f:
 wr=csv.writer(f,lineterminator='\n');wr.writerow(['object','element','id','blender_index','semantic_features','vertex_indices','xyz_or_normal'])
 for name,part in g.items():
  for v in part['vertices']:wr.writerow([name,'vertex',v['id'],v['index'],v['feature'],v['index'],v['xyz']])
  for e in part['edges']:wr.writerow([name,'edge',e['id'],e['index'],' / '.join(e['features']),e['vertices'],''])
  for face in part['faces']:wr.writerow([name,'polygon',face['id'],face['index'],' / '.join(face['features']),face['vertices'],face['normal']])
# Boundary hypotheses on actual red original, not a replacement white-line input.
photo=Image.open(R/'references/zard-front-red.jpg').convert('RGB');crop=[540,470,1000,940];boundary=Image.new('RGB',(2000,1170),'#151b25');bd=ImageDraw.Draw(boundary)
for i,opt in enumerate(['A','B']):
 im=photo.copy();dd=ImageDraw.Draw(im);src=d['views']['red-front']['armor_points']['RightWedgeArmor'];dd.line([tuple(src['F02R']),tuple(src['S04R'])],fill='#ffbd4b',width=3);pts=shape_path('red-front',opt);color='#79ff99' if opt=='A' else '#ff82ee';dash(dd,pts,color,4,True)
 for nm,p in zip(['V=F04','I ?','U_'+opt+' ?','B=S04R'],pts):label(dd,(p[0]+4,p[1]+4),nm,color,13)
 dd.line([tuple(p) for p in d['views']['red-front']['eye_outer_curve']]+[tuple(d['views']['red-front']['eye_outer_curve'][0])],fill='#4fefff',width=2)
 # Explicit design uncertainty boxes around new template points.
 for p in [pts[1],pts[2]]:dd.rectangle((p[0]-10,p[1]-10,p[0]+10,p[1]+10),outline=color,width=1)
 im=im.crop(crop).resize((940,960));boundary.paste(im,(i*1000+30,70));bd.text((i*1000+20,15),'OPTION '+opt+' / inferred four-boundary sketch',font=font(24),fill=color)
bd.multiline_text((25,1050),'No user white-line image available. Dashed lines / boxes = design hypotheses, NOT observed vertices.\nYellow = current projected fold. Cyan = frozen ring projection. Same original crop/scale in both panes.\nV is central armor/nose F04, not the mouth/chin V. Bottom anchor retains the approved model.',font=font(21),fill='white',spacing=9);boundary.save(o/'front-boundary-proposals.png')
# Candidate outlines annotated on the SAME approved raster in all panes.
comp=Image.new('RGB',(2400,1000),'#151b25');cd=ImageDraw.Draw(comp)
for i,opt in enumerate(['CURRENT','A','B']):
 im=background('front');dd=ImageDraw.Draw(im);p0=d['views']['front']['armor_points']['RightWedgeArmor'];dd.line([tuple(p0['F02R']),tuple(p0['S04R'])],fill='#ffbd4b',width=4)
 for face in g['RightWedgeArmor']['faces']:label(dd,np.mean([p0[k] for k in face['features']],axis=0),face['id'],'#ffbd4b',13)
 if opt!='CURRENT':
  pts=shape_path('front',opt);color='#79ff99' if opt=='A' else '#ff82ee';dash(dd,pts,color,4,True)
  for nm,p in zip(['V','I*','U*','B'],pts):label(dd,(p[0]+6,p[1]-18),nm,color,16)
  if opt=='B':
   q=proposal['views']['front'];dd.line([tuple(q['B_original_edge_point']),tuple(q['B_U'])],fill='#ff5757',width=5);dash(dd,[p0['F02R'],q['B_U'],p0['S04R']],'#ff82ee',3)
 im=im.resize((800,800));comp.paste(im,(i*800,45));cd.text((i*800+18,12),opt+' / SAME existing mesh raster',font=font(20),fill='white')
cd.multiline_text((20,865),'A: repartition existing surface; no outline change. 23/96 frozen rim samples outside illustrative quad.\nB: local projected-fold expansion; 0/96 outside, BUT naive split-point displacement penetrates frozen ring.\nAll colored candidate lines are annotations only. No candidate Blender mesh, overlay plate or deformation created.',font=font(24),fill='white',spacing=11);comp.save(o/'option-a-b-comparison.png')
# Show all5 original references alongside current projected armor, camera ambiguity retained.
a=json.load(open(R/'design/phase5a/annotations.json'));refs=Image.new('RGB',(1600,5*620),'#151b25');rd=ImageDraw.Draw(refs)
for row,view in enumerate(['red-front','silver-side','7030','7032','7034']):
 ref=Image.open(R/a['images'][view]['path']).convert('RGB');im=ref.copy();dd=ImageDraw.Draw(im);pp=d['views'][view]['armor_points']['RightWedgeArmor'];dash(dd,[pp['F02R'],pp['S04R']],'#ffb851',3);dd.line([tuple(pp[k]) for k in ['F02R','S02R','S03R','S04R','F02R']],fill='#f08df6',width=2)
 for k in ['F02R','F04','S02R','S03R','S04R']:label(dd,(pp[k][0]+5,pp[k][1]+5),k,'#6cecff',11)
 crop=a['images'][view]['display']['detail']['crop_xyxy']
 for col,x in enumerate([ref,im]):
  x=x.crop(crop);x.thumbnail((780,565));refs.paste(x,(col*800+(800-x.width)//2,row*620+35));rd.text((col*800+12,row*620+8),view+(' / original' if col==0 else ' / current mesh projection, no refit'),font=font(18),fill='white')
refs.save(o/'reference-evidence.png')
# Inferred corner coordinates and contact risk diagram in the side projection.
side=background('right');dd=ImageDraw.Draw(side);q=proposal['views']['right'];dash(dd,[q['V'],q['I'],q['B_U'],q['bottom']],'#ff82ee',3,True);dd.line([tuple(q['B_original_edge_point']),tuple(q['B_U'])],fill='#ff4d4d',width=3);side.save(o/'right-side-proposal-annotation.png')
# Full baseline protection, including every existing ring/support mesh and input.
BASE='2f6926dccd45006c597169eb6023d559d0266ec3';paths=subprocess.check_output(['git','ls-tree','-r','--name-only',BASE],cwd=R,text=True).splitlines();subprocess.run(['git','diff','--exit-code',BASE,'--',*paths],cwd=R,stdout=subprocess.DEVNULL,check=True);protected={p:sha(R/p) for p in paths};assert sha(R/d['source_blend'])==d['source_sha256_before']==d['source_sha256_after'];(o/'protected-baseline.json').write_text(json.dumps(protected,indent=2)+'\n')
(o/'analysis-validation.json').write_text(json.dumps({'baseline':BASE,'protected_files_unchanged':len(protected),'approved_blend_sha256':d['source_sha256_after'],'mesh_edits':False,'blend_saves':False,'candidate_meshes_created':False,'white_line_direct_comparison':False,'current_raster_copies_match':{v:sha(o/('current-'+v+'.png'))==sha(oldart/(v+'-render.png')) for v in ['front','oblique-right','right']},'numeric_proposal_only':True,'STOP':'STEP1 only; no STEP2 without review'},indent=2)+'\n')
print('PASS: read-only mesh audit, design overlays and all baseline files unchanged')
# Color-code changed topology vs protected geometry on current oblique raster.
change=Image.new('RGB',(2000,1180),'#151b25');ch=ImageDraw.Draw(change)
for col,opt in enumerate(['A','B']):
 im=background('oblique-right').convert('RGBA');layer=Image.new('RGBA',im.size);ld=ImageDraw.Draw(layer)
 affected={'C:P01','C:P03','R:P01','R:P02','R:P03'}
 for name in ['CentralArmor','RightWedgeArmor']:
  pp=d['views']['oblique-right']['armor_points'][name]
  for face in g[name]['faces']:
   color=(255,105,207,85) if opt=='B' and face['id'] in {'R:P01','R:P02'} else ((255,195,66,70) if face['id'] in affected else (54,220,244,40));points=[tuple(pp[k]) for k in face['features']];ld.polygon(points,fill=color);ld.line(points+[points[0]],fill=color[:3]+(220,),width=2)
 im=Image.alpha_composite(im,layer).convert('RGB');dr=ImageDraw.Draw(im)
 for name in ['CentralArmor','RightWedgeArmor']:
  pp=d['views']['oblique-right']['armor_points'][name]
  for face in g[name]['faces']:label(dr,np.mean([pp[k] for k in face['features']],axis=0),face['id'],'#ffd370' if face['id'] in affected else '#73edff',15)
 dash(dr,shape_path('oblique-right',opt),'#80ff95' if opt=='A' else '#ff8dee',4,True);im=im.resize((960,960));change.paste(im,(col*1000+20,50));ch.text((col*1000+20,12),'OPTION '+opt+' / topology scope, NOT implemented',font=font(24),fill='white')
ch.multiline_text((25,1030),'AMBER = repartition / local edit scope. CYAN = preserve. All existing anchors are retained in this sketch.\nA: R:P01 needs edge insertion only. B: pink R:P01/P02 also change shape. Ring + support stay frozen.\nFace highlights are X-ray annotations on actual projected polygons, not a new layer of armor.',font=font(23),fill='white',spacing=10);change.save(o/'change-protection-map.png')
proposal['B']['other_view_projection_changes_px']={view:float(np.linalg.norm(np.array(q['B_U'])-q['B_original_edge_point'])) for view,q in proposal['views'].items()}
proposal['B']['camera_yaw_plus_minus7deg_sensitivity_px_approx']=float(105.4806275868388*abs(lam)*math.sin(math.radians(7)))
proposal['recommendation']={'design_direction':'B only as a constrained design direction if full four-boundary coverage is required; naive B split-point deformation is rejected','A_use':'conservative topology/region prototype, cannot claim full target or unchanged ring fit improvement','next_step_minimum':'approval of boundary interpretation; preserve all old anchor coordinates and fixed ring/support contact cage; limit edit design to C:P01/C:P03 and R:P01/P02/P03 with mirror counterpart; reject new geometry if contact cannot be retained','not_ready_for_unconditional_implementation':True}
(o/'design-proposals.json').write_text(json.dumps(proposal,indent=2,default=lambda v:v.item())+'\n')

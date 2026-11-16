"""Read-only STEP1B numerical analysis and scientific plots. No bpy/mesh writes."""
import json, hashlib, subprocess
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
R=Path(__file__).resolve().parents[2]; O=Path(__file__).resolve().parent
BASE='2a2476eda4fc767f2e3fc3bc6fd834a2d5221d0a'
load=lambda p:json.loads((R/p).read_text())
a=load('artifacts/phase5b3a-geometry-analysis/mesh-audit.json'); parts=a['parts']
eye=load('design/phase5b3/eye-placement.json'); nf=np.array(eye['support_facet']['normal'])
V={v['feature']:np.array(v['xyz']) for v in parts['RightWedgeArmor']['vertices']}
s=1536/1800; fac=580/770
# Coordinates manually read from the actual inline user attachment, not auto-traced.
trace={'source':[[410,87],[431,134],[447,182],[455,215],[458,265],[458,313]],'trial':[[924,92],[944,151],[963,193],[978,213],[976,256],[975,316]]}
def native(q,pane):
 return (np.array(q)/s-np.array([10+600*pane,55]))/fac+np.array([220,450])
paths={k:native(v,0 if k=='source' else 1) for k,v in trace.items()}
info={'authority':'User inline white-line three-panel attachment supplied in this conversation, STEP1B formal shape criterion','attachment_local_file_available':False,'provenance':'Direct visual manual digitization of the inline image; original attachment bytes are not present on disk, so no original-file hash is claimed. Do not treat archived unmarked image as the submitted original.','inline_display_width_px':1536,'estimated_reading_uncertainty_display_px':5,'registration':'Width scale 1536/1800 against existing red-front-comparison.png; pane image origins (10+600*j,55), native crop [220,450,990,1110], scale 580/770. No camera refit. Height not used to infer scale.','manual_display_polylines':trace,'native_polylines':{k:v.tolist() for k,v in paths.items()},'excluded_marks':'Large arrow and white ring outlines are not armor edges. Right overlay pane has no armor correction trace.','anchor_policy':'F04, F02R, S04R and full lower edge fixed; white stroke offsets at endpoints are not applied as anchor motion. No new inner corner I inferred.'}
(O/'white-line-observation.json').write_text(json.dumps(info,indent=2)+'\n')
def project(p,view='red-front'):
 c=a['views'][view];m=np.array(c['camera_matrix_world']);w,h=c['resolution'];scale=max(w,h)/c['ortho_scale'];p=np.asarray(p)
 return np.stack([w/2+(p-m[:3,3])@m[:3,0]*scale,h/2-(p-m[:3,3])@m[:3,1]*scale],axis=-1)
view=a['views']['red-front'];m=np.array(view['camera_matrix_world']);scale=max(view['resolution'])/view['ortho_scale'];J=np.array([m[:3,0]*scale,-m[:3,1]*scale])
T,B=V['F02R'],V['S04R'];top,bot=project(T),project(B)
# Trial knee is representative, source knee retained separately as sensitivity case.
K=paths['trial'][3];t=(K[1]-top[1])/(bot[1]-top[1]);U0=T+t*(B-T)
# D: minimal screen displacement, free depth. T: preserve current front-plane offset.
deltaD=np.linalg.lstsq(J,K-project(U0),rcond=None)[0]
deltaT=np.linalg.solve(np.vstack([J,nf]),np.r_[K-project(U0),0.])
old=load('artifacts/phase5b3a-geometry-analysis/design-proposals.json')['B']
UB=np.array(old['proposed_upper_outer_xyz']); Uold=np.array(old['original_edge_point_xyz'])
current=[]
for name,p in parts.items():
 for tri in p['triangles']:current.append(np.array([p['vertices'][j]['xyz'] for j in tri]))
current=np.array(current)
def candidate(U):
 tris=[]
 for name,p in parts.items():
  for tri in p['triangles']:
   keys=[p['vertices'][j]['feature'] for j in tri];pts=np.array([p['vertices'][j]['xyz'] for j in tri])
   if name=='RightWedgeArmor' and set(keys)=={'F02R','S03R','S04R'}:tris += [[T,V['S03R'],U],[U,V['S03R'],B]]
   elif name=='RightWedgeArmor' and set(keys)=={'F02R','F03R','S04R'}:tris += [[T,V['F03R'],U],[U,V['F03R'],B]]
   else:tris.append(pts)
 return np.array(tris)
def distances(points,tris):
 # Full vectorized ray/triangle test, signed displacement along support normal.
 points=np.asarray(points); origin=points+nf;di=-nf;aa=tris[:,0];ee=tris[:,1]-aa;ff=tris[:,2]-aa;cr=np.cross(di,ff);det=np.einsum('ij,ij->i',ee,cr);safe=np.where(abs(det)>1e-10,det,np.nan)
 tv=origin[:,None,:]-aa;u=np.einsum('nti,ti->nt',tv,cr)/safe;cr2=np.cross(tv,ee);v=np.einsum('i,nti->nt',di,cr2)/safe;tt=np.einsum('ti,nti->nt',ff,cr2)/safe
 valid=(u>=-1e-7)&(v>=-1e-7)&(u+v<=1+1e-7)&(tt>=0)&np.isfinite(tt)
 return np.min(np.where(valid,tt-1,np.inf),axis=1)
contacts=np.array([x['world_xyz'] for x in eye['contacts']]);feet=np.array([x['foot_xyz'] for x in eye['contacts']]);d0=distances(contacts,current)
assert np.isfinite(d0).all()
models={'screen_minimum_D':(U0+deltaD,deltaD),'front_plane_tangent_T':(U0+deltaT,deltaT),'previous_naive_B':(UB,UB-Uold)}
report={}; clearances={}
for name,(u,delta) in models.items():
 tris=candidate(u);d=distances(contacts,tris);f=distances(feet,tris);finite=np.isfinite(d);clearances[name]=d
 bands={}
 for band in sorted(set(x['band'] for x in eye['contacts'])):
  ix=np.array([i for i,x in enumerate(eye['contacts']) if x['band']==band]); z=d[ix];zz=z[np.isfinite(z)]
  bands[band]={'samples':len(ix),'missing_hits':int((~np.isfinite(z)).sum()),'minimum':float(zz.min()) if len(zz) else None,'new_or_worsened_penetration_over_1e-5':int(((z<d0[ix]-1e-5)&(z< -1e-5)).sum()),'max_absolute_contact_change':float(np.max(abs(z-d0[ix])))}
 report[name]={'new_split_point_xyz':u.tolist(),'displacement_xyz':delta.tolist(),'displacement_magnitude':float(np.linalg.norm(delta)),'dot_support_normal':float(delta@nf),'bands':bands,'contact_feet_moved_surface_over_1e-5':int((abs(f)>1e-5).sum()),'ray_test_only_not_full_collision':True,'view_displacement_px':{v:float(np.linalg.norm(project(u,v)-project(U0 if name!='previous_naive_B' else Uold,v))) for v in a['views']}}
assert abs(report['previous_naive_B']['bands']['ring_outer_top']['minimum'] - old['fixed_ring_risk_numeric_only']['ring_outer_top']['candidate_B_min']) < 1e-6
assert report['previous_naive_B']['bands']['ring_outer_top']['new_or_worsened_penetration_over_1e-5'] == 37
assert max(abs(d0[i]-c['surface_offset_along_support_normal']) for i,c in enumerate(eye['contacts'])) < 1e-5
assert np.max(abs(distances(contacts,candidate(U0))-d0)) < 1e-6
source_knee_checks={}
ks=paths['source'][3];ts=(ks[1]-top[1])/(bot[1]-top[1]);us=T+ts*(B-T)
for key,dd in [('screen_minimum_D',np.linalg.lstsq(J,ks-project(us),rcond=None)[0]),('front_plane_tangent_T',np.linalg.solve(np.vstack([J,nf]),np.r_[ks-project(us),0.]))]:
 z=distances(contacts,candidate(us+dd));source_knee_checks[key]={'displacement_xyz':dd.tolist(),'new_or_worsened_penetration_samples':int(((z<d0-1e-5)&(z< -1e-5)).sum()),'ring_outer_top_min':float(z[[i for i,c in enumerate(eye['contacts']) if c['band']=='ring_outer_top']].min())}
# 5px manual uncertainty at knee, native = ~7.78px; evaluate four corners.
sensitivity=[]
for dx in [-5,5]:
 for dy in [-5,5]:
  k=K+np.array([dx,dy])/(s*fac);tt=(k[1]-top[1])/(bot[1]-top[1]);uu=T+tt*(B-T);dd=np.linalg.solve(np.vstack([J,nf]),np.r_[k-project(uu),0.]);z=distances(contacts,candidate(uu+dd))
  sensitivity.append({'display_offset':[dx,dy],'new_or_worsened_penetration':int(((z<d0-1e-5)&(z< -1e-5)).sum()),'contact_change_max':float(np.max(abs(z-d0)))})
# Candidate C is a constrained field, not a solved triangle mesh: exact zero
# within a conservative contact-footprint disk, blend only outside its margin.
center=feet.mean(axis=0);radii=np.linalg.norm(feet-center,axis=1);radius=float(radii.max()+0.03);width=0.15
rad=np.linalg.norm(feet-center,axis=1);w=np.clip((rad-radius)/width,0,1);w=w*w*(3-2*w);assert (w==0).all()
uRadius=float(np.linalg.norm(U0-center));uWeight=float(np.clip((uRadius-radius)/width,0,1))
report['contact_cage_C']={'status':'Constraint sketch only, no completed surface or topology; cannot claim collision-free or white-line matched','construction':'Freeze the UNION of all ring/support contact footprints (including side facet), with a conservative 3D ball radius max distance to mean contact +0.03 relative units. Zero displacement throughout that ball; smooth falloff width 0.15 outside. Also pin all old anchors and full central/lower seams.','frozen_foot_samples':len(feet),'sample_displacement_max':float(np.linalg.norm(w[:,None]*deltaT,axis=1).max()),'ball_center_xyz':center.tolist(),'ball_radius':radius,'knee_seed_distance_to_center':uRadius,'unblended_knee_weight':uWeight,'interpretation':'If knee is inside protected ball, desired movement is forbidden by this conservative construction; refine exact footprint boundaries only in later approved design, never shrink actual contact protection to force fit.','no_mesh_created':True}
# Comparison at common native y; independent source/trial paths, not averaged.
residual=[]
for panel,pts in paths.items():
 for i,q in enumerate(pts):
  frac=(q[1]-top[1])/(bot[1]-top[1]);xx=top[0]+frac*(bot[0]-top[0]);residual.append({'panel':panel,'sample':i,'target_native_xy':q.tolist(),'current_fold_x_same_y':float(xx),'horizontal_delta_native_px':float(q[0]-xx),'within_anchor_vertical_span':bool(0<=frac<=1)})
result={'baseline':BASE,'mode':'Pure array calculations from saved STEP1 audit and saved eye proof; Blender not executed','knee_native_xy':K.tolist(),'ridge_fraction':float(t),'ridge_seed_xyz':U0.tolist(),'candidates':report,'independent_source_knee_checks':source_knee_checks,'tangent_knee_reading_sensitivity':sensitivity,'trace_residuals':residual,'uncertainty':'Hand-read image marks, +/-5 display pixels; source/trial strokes do not specify identical exact geometry. 2D orthographic depth nullspace remains. No manufacturing units.','constraints':'Left/central armor and all existing vertices fixed; only right R:E03 split/ridge neighborhood considered. Full support contacts include R:P01 as well as R:P02/P03. No left mirroring in this task.'}
(O/'analysis.json').write_text(json.dumps(result,indent=2)+'\n')
# Scientific overlays: unchanged source render/reference as raster, actual mesh
# projection and manually observed data plotted as vector lines. Not edited photos.
plt.rcParams.update({'font.size':10})
img=plt.imread(R/'artifacts/phase5b3-right-eye/red-front-render.png');photo=plt.imread(R/'references/zard-front-red.jpg')
fig,axs=plt.subplots(1,3,figsize=(17,7))
for ax,bg,title in zip(axs,[photo,img,img],['Source: observed white path vs saved fold','Saved mesh: manual trial-path overlay','Array-only candidates, NOT new render']):
 ax.imshow(bg);ax.plot(*np.array([top,bot]).T,color='orange',label='Current R:E03')
 pp=np.array([project(V[k]) for k in ['F02R','F03R','F04','S04R']]);ax.plot(*pp.T,color='lime',lw=1,label='Pinned central / lower boundaries')
 rim=np.array(a['views']['red-front']['eye_outer_curve']);ax.plot(*np.vstack([rim,rim[0]]).T,color='cyan',lw=1,label='Fixed saved rim')
 ax.set(xlim=(570,1010),ylim=(925,465),title=title);ax.set_aspect('equal');ax.set_xlabel('Native source pixel x');ax.set_ylabel('Native source pixel y')
for ax,k in zip(axs[:2],['source','trial']):
 p=paths[k];line,_,_=ax.errorbar(p[:,0],p[:,1],xerr=5/(s*fac),yerr=5/(s*fac),color='white',ecolor='#555555',marker='o',markeredgecolor='#333333',lw=2,label='Direct manual white-line reading');line.set_path_effects([pe.Stroke(linewidth=4,foreground='#333333'),pe.Normal()]);ax.legend(loc='lower left',fontsize=7)
for name,color in [('screen_minimum_D','magenta'),('front_plane_tangent_T','yellow')]:
 q=project(models[name][0]);axs[2].plot(*np.array([top,q,bot]).T,'--',color=color,label=name)
axs[2].legend(loc='lower left',fontsize=7)
fig.suptitle('STEP 1B | Fixed camera and fixed V/lower seam | White strokes sampled from user attachment, +/-5 display px')
fig.tight_layout();fig.savefig(O/'white-line-mesh-overlay.png',dpi=150);plt.close(fig)
fig,axs=plt.subplots(1,2,figsize=(14,5))
for name,d in clearances.items():axs[0].plot(d-d0,label=name,alpha=.8)
axs[0].axhline(0,color='black',lw=.7);axs[0].set(title='768 frozen ring/support samples: clearance change',xlabel='Stored contact sample index',ylabel='Delta signed clearance (relative units)');axs[0].legend(fontsize=8)
pts=project(feet);axs[1].scatter(*pts.T,s=5,label='All frozen contact feet');axs[1].plot(*np.array([top,bot]).T,color='orange',label='Current fold');axs[1].plot(*K,'rx',ms=10,label='White-line knee');axs[1].invert_yaxis();axs[1].set_aspect('equal');axs[1].set(title='Contact footprint vs requested knee (native pixels)',xlabel='x',ylabel='y');axs[1].legend(fontsize=8)
fig.tight_layout();fig.savefig(O/'contact-risk.png',dpi=150);plt.close(fig)
# Nonfrontal impacts plotted without implying a rendered candidate.
fig,axs=plt.subplots(1,3,figsize=(15,5))
for ax,view in zip(axs,['front','oblique-right','right']):
 ax.imshow(plt.imread(R/f'artifacts/phase5b3-right-eye/{view}-render.png'))
 for k,color in [('screen_minimum_D','magenta'),('front_plane_tangent_T','yellow')]:
  ax.plot(*project(np.array([T,models[k][0],B]),view).T,'--',color=color,label=k)
 ax.set(title=view+' / outlines only',xlim=(0,960),ylim=(960,0));ax.legend(fontsize=7)
fig.suptitle('Same approved raster; dashed candidates are projections of NUMERICAL points, not modified meshes')
fig.tight_layout();fig.savefig(O/'three-view-candidate-overlay.png',dpi=150);plt.close(fig)
# Protect ALL baseline tracked bytes; retain explicit hashes for audit.
files=subprocess.check_output(['git','ls-tree','-r','--name-only',BASE],cwd=R,text=True).splitlines();sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();protected={p:sha(R/p) for p in files}
for p in files:
 oldbytes=subprocess.check_output(['git','show',f'{BASE}:{p}'],cwd=R)
 assert hashlib.sha256(oldbytes).hexdigest()==protected[p],p
(O/'protected-baseline.json').write_text(json.dumps(protected,indent=2)+'\n')
validation={'baseline':BASE,'baseline_files_checked':len(files),'all_baseline_bytes_unchanged':True,'blender_executed':False,'mesh_edited':False,'candidate_mesh_created':False,'blend_saved':False,'direct_white_line_visual_comparison':True,'original_attachment_bytes_archived':False,'method':'manual inline-image measurements registered against existing unmarked comparison layout; uncertainty explicitly retained','contacts_evaluated':len(contacts),'step2_started':False,'full_collision_check':False,'stop':'STEP1B review required; no geometry implementation authorized'}
validation['review_document_sha256']=sha(R/'docs/phase5b3a-step1b-review.md')
validation['files_sha256']={p.name:sha(p) for p in O.iterdir() if p.is_file() and p.name!='validation.json'}
(O/'validation.json').write_text(json.dumps(validation,indent=2)+'\n')
print(json.dumps({'candidates':report,'sensitivity':sensitivity,'baseline_files_checked':len(files)},indent=2))

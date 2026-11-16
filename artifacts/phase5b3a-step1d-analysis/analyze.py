"""STEP1D numerical experiments. Read existing inputs; write only this directory.
No Blender/mesh APIs. Imports audited STEP1C functions without executing its run.
"""
import ast,os,json,hashlib,subprocess,csv
from pathlib import Path
os.environ.setdefault('MPLCONFIGDIR','/tmp/zard-step1d-mpl')
import numpy as np
from scipy.optimize import least_squares
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection,LineCollection
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
BASE='36372ec29335385e097b28ab0e548b9c056a6276'
source=ROOT/'artifacts/phase5b3a-step1c-analysis/analyze.py'
tree=ast.parse(source.read_text());prefix=[]
for node in tree.body:
 if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='configs' for t in node.targets):break
 prefix.append(node)
else:raise RuntimeError('Expected STEP1C execution boundary missing')
ns={'__file__':str(source),'__name__':'step1c_readonly_functions'}
exec(compile(ast.Module(body=prefix,type_ignores=[]),str(source),'exec'),ns)
# Prefix contains input reads, geometry helpers and predicate tests; no output writes.
for key in ['old','oldtris','basis','n','hull','sideuv','side','contacts','feet','proof','a','obs','seeds','project','make_sheet','poly_distance','signed_distance','sample_height','metrics','path_for','tri_intersection']:
 globals()[key]=ns[key]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

# Diagnose saved C5, not a resimulated surrogate.
def topology(q,tr):
 normals=np.cross(q[tr[:,1]]-q[tr[:,0]],q[tr[:,2]]-q[tr[:,0]]);area=np.linalg.norm(normals,axis=1)/2;normals/=np.maximum(2*area[:,None],1e-30);edges={}
 for i,t in enumerate(tr):
  for x,y in zip(t,np.roll(t,-1)):edges.setdefault(tuple(sorted((int(x),int(y)))),[]).append(i)
 angles=[];segments=[];fslist=[]
 for edge,fs in edges.items():
  if len(fs)==2:angles.append(float(np.degrees(np.arccos(np.clip(normals[fs[0]]@normals[fs[1]],-1,1)))));segments.append(edge);fslist.append(fs)
 return normals,area,np.array(segments),np.array(angles),np.array(fslist)
basefile=ROOT/'artifacts/phase5b3a-step1c-analysis/C5_biharmonic-numeric.json';base=json.loads(basefile.read_text());bq=np.array(base['vertices_before']);br=np.array(base['vertices_after']);bt=np.array(base['triangles']);bn,ba,be,bangles,bfs=topology(br,bt);order=np.argsort(bangles)[::-1][:12]
diagnosis=[]
for ix in order:
 edge=be[ix];mid=bq[edge].mean(0);disp=np.linalg.norm(br[edge]-bq[edge],axis=1)
 diagnosis.append({'angle_deg':float(bangles[ix]),'edge_vertex_ids':edge.tolist(),'midpoint_before_xyz':mid.tolist(),'uv_hardware_hull_distance':float(signed_distance(mid@basis.T,hull)[0]),'source_face_boundary_distance':-float(signed_distance(mid@basis.T,sideuv)[0]),'edge_displacements':disp.tolist(),'neighbor_areas':ba[bfs[ix]].tolist()})
(OUT/'c5-diagnosis.json').write_text(json.dumps({'source':str(basefile.relative_to(ROOT)),'sha256':sha(basefile),'worst_edges':diagnosis,'interpretation':'STEP1C hard interior path constraints meet exact zero-displacement footprint/boundary collar over short distances; irregular control-path tessellation changes those distances. Max normal angle is not solely caused by the smallest triangles. No existing vertices are edited.'},indent=2)+'\n')

# Fixed low-dimensional Gaussian fields with smooth zero collars. No hard nodal
# pins along the interior path. Coefficients are shared across validation grids.
centers4=np.array([c['seed_xyz'] for c in seeds['trial']])@basis.T
centers6=np.array([c['seed_xyz'] for c in seeds['trial_full']])@basis.T
sideedges=np.roll(sideuv,-1,axis=0)-sideuv
orientation=np.sign(sideedges[0,0]*(sideuv[2]-sideuv[0])[1]-sideedges[0,1]*(sideuv[2]-sideuv[0])[0])
def smoothstep(x):
 x=np.clip(x,0,1);return x*x*x*(10+x*(-15+6*x))
def feature(z,centers,radius,collar):
 z=np.atleast_2d(z);boundary=orientation*(sideedges[None,:,0]*(z[:,None,1]-sideuv[None,:,1])-sideedges[None,:,1]*(z[:,None,0]-sideuv[None,:,0]))/np.linalg.norm(sideedges,axis=1)
 bm=np.prod(smoothstep(boundary/collar),axis=1);hm=smoothstep((signed_distance(z,hull)-.02)/collar);mask=bm*hm
 return mask[:,None]*np.exp(-np.sum((z[:,None,:]-centers[None,:,:])**2,axis=2)/(2*radius**2))

def grid(N):
 q,tr,owners=make_sheet(N,[]);z=q@basis.T
 clear=np.array([poly_distance(z[t],hull) if own==1 else 0 for t,own in zip(tr,owners)])
 locked=np.zeros(len(q),bool);locked[np.unique(tr[(owners!=1)|(clear<.02)])]=True
 locked|=(-signed_distance(z,sideuv)<1e-8)
 return q,tr,owners,clear,locked
cache={}
def field_model(spec,N,coef=None):
 if N not in cache:cache[N]=grid(N)
 q,tr,own,clear,lock=cache[N];centers=centers4 if spec['controls']==4 else centers6
 F=feature(q@basis.T,centers,spec['radius'],spec['collar']);F[lock]=0
 coef=np.array(spec['coefficients'] if coef is None else coef);d=F@coef
 return {'name':spec['name']+f'_N{N}','panel':'trial','N':N,'margin':.02,'width':spec['collar'],'kind':'smooth_low_control_field','before':q,'after':q+d[:,None]*n,'triangles':tr,'owners':own,'clear':clear,'locked':lock,'displacement':d,'basis':F,'spec':spec}

# Fast measurable contour evaluator used in optimization, including raw upper
# and lower samples. It does not assume that the control path is the silhouette.
def fast_envelope(model,coef,ys):
 q=model['before']+(model['basis']@coef)[:,None]*n;xy=project(q);tr=model['triangles'];edges=np.unique(np.sort(np.concatenate([tr[:,[0,1]],tr[:,[1,2]],tr[:,[2,0]]]),axis=1),axis=0);aa,bb=xy[edges[:,0]],xy[edges[:,1]];dy=bb[:,1]-aa[:,1];safe=np.where(abs(dy)>1e-12,dy,np.nan);t=(ys[:,None]-aa[None,:,1])/safe;valid=(t>=-1e-9)&(t<=1+1e-9);xx=aa[None,:,0]+t*(bb-aa)[None,:,0];return np.max(np.where(valid,xx,-np.inf),axis=1)

raw=np.array(obs['native_polylines']['trial']);ys=np.linspace(raw[0,1],raw[-1,1],65);target=np.interp(ys,raw[:,1],raw[:,0]);coef_reports=[]
# Sparse control basis reduction: soft-fit saved C5 in its old UV coordinates,
# then optimize actual contour with fairing penalties. Residual and bounded
# coefficients trade precision for regularity rather than force exact point pins.
def fit(spec):
 centers=centers4 if spec['controls']==4 else centers6
 z=bq@basis.T;F=feature(z,centers,spec['radius'],spec['collar']);desired=(br-bq)@n
 c=np.linalg.lstsq(np.vstack([F,np.eye(len(centers))*.03]),np.r_[desired,np.zeros(len(centers))],rcond=None)[0];c=np.clip(c,0,2)
 model=field_model(spec,16,c);q=model['before'];tr=model['triangles'];F=model['basis'];z=q@basis.T
 # Piecewise UV gradients are linear in coefficients. Adjacent gradient
 # differences regularize fold formation, without pretending to certify beauty.
 grads=[]
 for tri in tr:
  M=np.stack([z[tri[1]]-z[tri[0]],z[tri[2]]-z[tri[0]]]);grads.append(np.linalg.solve(M,F[tri[1:]]-F[tri[0]]))
 grads=np.array(grads);adj={}
 for i,t in enumerate(tr):
  for aa,bb in zip(t,np.roll(t,-1)):adj.setdefault(tuple(sorted((int(aa),int(bb)))),[]).append(i)
 pairs=np.array([v for v in adj.values() if len(v)==2]);G=(grads[pairs[:,0]]-grads[pairs[:,1]]).reshape(-1,len(centers));G/=max(np.sqrt(len(G)),1)
 # Optional angular screening penalizes a large existing/new fold explicitly.
 # Weights are exploratory objectives, not user-approved acceptance thresholds.
 def residual(coef):
  contour=(fast_envelope(model,coef,ys)-target)/10
  out=np.r_[contour/np.sqrt(len(contour)),spec['fairness']*(G@coef),.015*coef]
  if spec.get('angle_weight',0):
   rr=q+(F@coef)[:,None]*n;nn=np.cross(rr[tr[:,1]]-rr[tr[:,0]],rr[tr[:,2]]-rr[tr[:,0]]);nn/=np.linalg.norm(nn,axis=1)[:,None];angles=np.degrees(np.arccos(np.clip(np.einsum('ij,ij->i',nn[pairs[:,0]],nn[pairs[:,1]]),-1,1)))
   out=np.r_[out,spec['angle_weight']*(max(float(angles.max())-50.164,0)/45)**2]
  return out
 sol=least_squares(residual,c,bounds=(np.zeros(len(c)),np.ones(len(c))*2),max_nfev=100,ftol=1e-7,xtol=1e-7,gtol=1e-7)
 spec['coefficients']=sol.x.tolist();spec['fit_grid_N']=16;spec['solver']={'success':bool(sol.success),'status':int(sol.status),'function_evaluations':int(sol.nfev),'cost':float(sol.cost),'message':str(sol.message)}
 print('Fitted',spec['name'],spec['coefficients'],spec['solver'],flush=True)
 return spec
specs=[{'name':'D1_compact4','controls':4,'radius':.20,'collar':.08,'fairness':.12},
 {'name':'D2_smooth6','controls':6,'radius':.26,'collar':.12,'fairness':.18},
 {'name':'D3_fair6','controls':6,'radius':.26,'collar':.16,'fairness':.50},
 {'name':'D4_broad6','controls':6,'radius':.36,'collar':.18,'fairness':.25},
 {'name':'D5_contour_angle6','controls':6,'radius':.28,'collar':.18,'fairness':.18,'angle_weight':.6},
 {'name':'D6_gentle6','controls':6,'radius':.30,'collar':.22,'fairness':.35,'angle_weight':2.0}]
for sp in specs:fit(sp)
(OUT/'field-parameters.json').write_text(json.dumps({'baseline':BASE,'raw_image_remeasured':False,'provisional_observations':'artifacts/phase5b3a-step1b-analysis/white-line-observation.json','source_c5_sha256':sha(basefile),'basis':'Gaussian coefficients times smooth quintic zero collars at all side-face edges and full-hardware convex hull. Coefficients frozen across density checks. Whole-triangle .02 safety guard may additionally clip coarse-grid vertices; its effects are measured, not hidden.','candidates':specs},indent=2)+'\n')
models=[]
for spec in specs:
 for N in [12,16,24,32]:
  print('Evaluating',spec['name'],N,flush=True);c=field_model(spec,N);metrics(c);models.append(c)
# Low-density test only on the strongest smoothness-regularized field.
c=field_model(specs[2],8);metrics(c);models.append(c)
# Independent values against original C5, with 1C metrics retained for context.
old_results=json.loads((ROOT/'artifacts/phase5b3a-step1c-analysis/analysis.json').read_text())['candidates']
for c in models:
 s=c['summary'];q,r,tr=c['before'],c['after'],c['triangles'];norm,area,edges,angles,fs=topology(r,tr);s['basis_control_coefficients']=c['spec']['controls'];s['field_parameters_ref']=c['spec']['name'];s['max_new_interference_count']=s['new_central_left_intersection_pairs']+sum(x['new_or_worsened_penetration_count'] for x in s['contact_bands'].values())
 # Density-invariant probes use the original 768 feet and a common UV lattice.
 # For views, numerical displacement is measured in each fixed camera.
 s['view_displacement_px']={view:{'max':float(np.linalg.norm(project(r,view)-project(q,view),axis=1).max()),'rms':float(np.sqrt(np.mean(np.sum((project(r,view)-project(q,view))**2,axis=1))))} for view in ['front','right','oblique-right']}
 s['angle_95_percentile_deg']=float(np.percentile(angles,95));s['mean_adjacent_angle_deg']=float(np.mean(angles));s['edges_over_60deg']=int((angles>60).sum())
 assert s['new_central_left_intersection_pairs']==0
 assert s['all_modified_triangle_uv_domains_outside_full_hardware_hull_plus_margin']
 assert max(v['max_clearance_change'] for v in s['contact_bands'].values())<1e-8
 (OUT/(c['name']+'-numeric.json')).write_text(json.dumps({'not_formal_mesh':True,'vertices_before':q.tolist(),'vertices_after':r.tolist(),'triangles':tr.tolist(),'original_face':c['owners'].tolist()},separators=(',',':'))+'\n')
 print(c['name'], 'raw',s['raw_white_polyline_max_abs_error_150_scanlines'],'angle',s['max_modified_edge_dihedral_deg'],'controls',s['basis_control_coefficients'],flush=True)
summary={'baseline':BASE,'reference_c5':old_results['C5_biharmonic'],'reference_c5_N32':old_results['C5_trial_32'],'provisional_white_image':True,'candidates':{c['name']:c['summary'] for c in models},'decision':'No automatic aesthetics decision from metrics. STEP2 remains unstarted. See review for feasibility.'}
(OUT/'analysis.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
# Compare same analytic coefficient field at increasing grid densities via the
# original-side height interpolated at a common grid. All grids retain guard.
probe=grid(32)[0];probeown=grid(32)[2];density=[]
for sp in specs:
 family=[c for c in models if c['spec']['name']==sp['name']];finest=next(c for c in family if c['N']==32);hfin=sample_height(probe,finest['after'],finest['triangles'])
 for c in family:
  h=sample_height(probe,c['after'],c['triangles']);diff=h-hfin
  density.append({'candidate':c['name'],'relative_to_N32_max_height_error':float(np.nanmax(abs(diff))),'relative_to_N32_rms_height_error':float(np.sqrt(np.nanmean(diff**2))),'points':len(probe),'missing':int((~np.isfinite(h)).sum())})
(OUT/'density-comparison.json').write_text(json.dumps(density,indent=2)+'\n')
# Figures are scientific X-ray projections, not generated photos or final renders.
selected=[next(c for c in models if c['spec']['name']==sp['name'] and c['N']==24) for sp in specs]
fig,axs=plt.subplots(len(selected)+1,3,figsize=(15,4*(len(selected)+1)))
for row,c in enumerate([{'name':'Saved C5 N24','after':br,'before':bq,'triangles':bt,'displacement':(br-bq)@n}]+selected):
 for col,view in enumerate(['front','right','oblique-right']):
  ax=axs[row,col];xy=project(c['after'],view);tr=c['triangles'];pc=PolyCollection(xy[tr],array=c['displacement'][tr].mean(1),cmap='viridis',edgecolors='#777777',linewidths=.15,clim=(0,.45));ax.add_collection(pc)
  for part in ['CentralArmor','LeftWedgeArmor']:
   pp=a['parts'][part];pr=project(np.array([v['xyz'] for v in pp['vertices']]),view);ax.add_collection(PolyCollection(pr[np.array(pp['triangles'])],facecolors='none',edgecolors='#aaaaaa',linewidths=.5))
  for key in ['EyeR_OuterRing','EyeR_AnnularSupport']:
   pr=project(np.array(proof[key]['vertices']),view);ax.scatter(pr[:,0],pr[:,1],s=.1,color='#00bdcf')
  ax.set(xlim=(0,960),ylim=(960,0),title=c['name']+' / '+view);ax.set_aspect('equal')
fig.suptitle('STEP1D numerical X-ray surfaces; fixed central/left wireframe and frozen cyan hardware',y=.999);fig.tight_layout();fig.savefig(OUT/'candidate-three-views.png',dpi=130);plt.close(fig)
fig,axs=plt.subplots(1,2,figsize=(14,6))
for c in selected:
 axs[0].plot(c['raw_y'],c['raw_error'],label=c['name'])
 axs[1].plot(c['raw_y'],np.interp(c['raw_y'],raw[:,1],raw[:,0])+c['raw_error'],label=c['name'])
axs[0].axhspan(-7.78,7.78,color='grey',alpha=.2,label='Reading interval, not pass tolerance');axs[0].set(title='Measured outer contour vs raw white-line polyline',xlabel='Native source y',ylabel='Horizontal error px');axs[0].legend(fontsize=8)
axs[1].plot(raw[:,1],raw[:,0],'ko--',label='Stored manual white points');axs[1].set(title='Actual rightmost contour, fixed red-front camera',xlabel='Native source y',ylabel='Rightmost source x');axs[1].legend(fontsize=8);fig.tight_layout();fig.savefig(OUT/'white-line-comparison.png',dpi=150);plt.close(fig)
fig,axs=plt.subplots(1,len(selected)+1,figsize=(4*(len(selected)+1),6))
for ax,c in zip(axs,[{'name':'Saved C5','after':br,'triangles':bt}]+selected):
 q=c['after'];tr=c['triangles'];_,_,ed,ang,_=topology(q,tr);xy=project(q);ax.add_collection(PolyCollection(xy[tr],facecolors='#eeeeee',edgecolors='none'));lc=LineCollection(xy[ed],array=ang,cmap='inferno',linewidths=1,clim=(0,120));ax.add_collection(lc);ax.set(xlim=(790,980),ylim=(910,480),title=c['name']);ax.set_aspect('equal')
fig.colorbar(lc,ax=axs.ravel().tolist(),label='Adjacent face-normal difference (degrees)',shrink=.6);fig.suptitle('Normal changes near fixed old fold and newly shaped outer surface; no cosmetic smoothing');fig.savefig(OUT/'normal-angle-map.png',dpi=150);plt.close(fig)
fig,axs=plt.subplots(1,3,figsize=(16,5))
for sp in specs:
 family=sorted([c for c in models if c['spec']['name']==sp['name']],key=lambda c:c['N']);N=[c['N'] for c in family]
 for ax,key in zip(axs,['raw_white_polyline_max_abs_error_150_scanlines','max_modified_edge_dihedral_deg','auxiliary_numeric_vertices_total']):ax.plot(N,[c['summary'][key] for c in family],'o-',label=sp['name']);ax.set_xlabel('Subdivision N');ax.set_title(key.replace('_',' '),fontsize=9)
axs[0].legend(fontsize=7);fig.tight_layout();fig.savefig(OUT/'density-stability.png',dpi=150);plt.close(fig)
# Continuous hardware separation and unchanged contact samples per candidate.
fig,axs=plt.subplots(1,2,figsize=(14,5))
axs[0].plot(*np.vstack([hull,hull[0]]).T,'k-',label='ALL hardware polygon projection hull')
for c in selected:
 z=c['before']@basis.T;active=np.max(abs(c['displacement'][c['triangles']]),axis=1)>1e-10;axs[0].scatter(*z[np.unique(c['triangles'][active])].T,s=3,label=c['name'])
axs[0].set_aspect('equal');axs[0].legend(fontsize=7);axs[0].set(title='Modified numerical domains remain outside protected hardware',xlabel='u relative',ylabel='v relative')
for c in selected:
 diff=sample_height(contacts,c['after'],c['triangles'])-sample_height(contacts,c['before'],c['triangles']);axs[1].plot(diff,label=c['name'])
axs[1].set(title='All 768 contacts: signed clearance difference',xlabel='Stored sample index',ylabel='Relative units');axs[1].legend(fontsize=7);fig.tight_layout();fig.savefig(OUT/'contact-protection.png',dpi=150);plt.close(fig)
# Protect every baseline byte, including all previous analysis artifacts.
files=subprocess.check_output(['git','ls-tree','-r','--name-only',BASE],cwd=ROOT,text=True).splitlines();protected={}
for name in files:
 b=subprocess.check_output(['git','show',f'{BASE}:{name}'],cwd=ROOT);assert hashlib.sha256(b).hexdigest()==sha(ROOT/name),name;protected[name]=sha(ROOT/name)
(OUT/'protected-baseline.json').write_text(json.dumps(protected,indent=2)+'\n')
validation={'baseline':BASE,'existing_files_unchanged':len(files),'candidate_conditions':len(models),'all_old_anchors_boundaries_fixed':True,'contact_samples_each':768,'max_contact_change':max(v['max_clearance_change'] for c in models for v in c['summary']['contact_bands'].values()),'new_central_left_intersection_pairs':0,'continuous_hardware_separation':True,'blender_run':False,'formal_mesh_saved':False,'step2_started':False,'white_image_original_remeasured':False,'files_sha256':{p.name:sha(p) for p in OUT.iterdir() if p.is_file() and p.name!='validation.json'}}
review=ROOT/'docs/phase5b3a-step1d-review.md'
if review.exists():validation['review_sha256']=sha(review)
(OUT/'validation.json').write_text(json.dumps(validation,indent=2)+'\n')
print('PASS baseline protection',len(files),'STOP STEP1D',flush=True)

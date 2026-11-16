"""Soft-constrained multi-view armor hypothesis; requires system numpy/scipy.
No original input writes. All units arbitrary; no calibrated reconstruction claim.
"""
import json,hashlib,subprocess,argparse
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
ROOT=Path(__file__).resolve().parents[2]
A=json.loads((ROOT/'design/phase5a/annotations.json').read_text())
ap=argparse.ArgumentParser();ap.add_argument('--output-dir',default='design/phase5b1');args=ap.parse_args();OUT=ROOT/args.output_dir;OUT.mkdir(parents=True,exist_ok=True)
if (OUT/'reconstruction.json').exists():raise SystemExit('Preserve existing design; use a new --output-dir')
keys=['F01','F02L','F02R','F03L','F03C','F03R','F04','S02R','S03R','S04R']
views=list(A['images'])
# Gauge: F01=(0,0,1), F04=(0,-1,-1). All other coordinates are estimated.
def vertices(p):
 w,y,z,v,a,b,c,d,tx,ty,tz,lx,ly,lz,sx,sy,sz=p[:17]
 left_top=p[17:20];left_mid=p[20:23]
 return np.array([[0,0,1],left_top,[w,y,z],left_mid,[0,c,d],[v,a,b],[0,-1,-1],[tx,ty,tz],[lx,ly,lz],[sx,sy,sz]])
def project(x,c):
 yaw,el,roll,scale,cx,cy=c;ya,el,ro=np.radians([yaw,el,roll]);right=np.array([np.cos(ya),np.sin(ya),0]);up=np.array([-np.sin(el)*np.sin(ya),np.sin(el)*np.cos(ya),np.cos(el)])
 q=np.stack((x@right,-x@up),axis=1);rot=np.array([[np.cos(ro),-np.sin(ro)],[np.sin(ro),np.cos(ro)]]);return scale*(q@rot.T)+[cx,cy]
p0=[1.25,0,.9,.52,-.65,-.14,-.55,-.3,1.12,2.05,.0,1.08,1.5,-.65,1.1,-.05,-.65]
lo=[.65,-.6,.6,.2,-1.4,-.65,-1.4,-.8,.55,.8,-.5,.55,.4,-1.2,.55,-.65,-1.2]
hi=[1.8,.6,1.3,.9,.3,.3,.3,.1,1.6,3,.7,1.6,2.8,-.1,1.6,.8,-.2]
p0.extend([-1.25,0,.9,-.52,-.65,-.14]);lo.extend([-1.8,-.6,.6,-.9,-1.4,-.65]);hi.extend([-.65,.6,1.3,-.2,.3,.3])
cam0={'red-front':[0,0,0,181,600,662], 'silver-side':[43,9,0,250,750,730], '7030':[48,9,0,105,330,690], '7032':[65,8,0,96,290,690], '7034':[85,2,0,100,275,582]}
for n in views:
 p0.extend(cam0[n]);yaw=cam0[n][0];lo.extend([max(-4,yaw-15),-12,-12,40,0,0]);hi.extend([min(98,yaw+15),28,12,500,1600,1500])
p0=np.array(p0,float);lo=np.array(lo);hi=np.array(hi)
obs=[]
for vi,n in enumerate(views):
 for i,k in enumerate(keys):
  o=A['images'][n]['observations'][k]
  if o['xy'] is None:continue
  # tentative identity is not a hard equality. Robust residual saturates outliers.
  identity=1 if o['correspondence_confidence']=='medium' else .18
  priority={'7034':3,'silver-side':1.3,'7030':1,'7032':1,'red-front':1}[n]
  weight=identity*priority
  obs.append((vi,i,np.array(o['xy']),max(5,o['uncertainty_px']),weight,o['correspondence_confidence']))
def residual(p):
 x=vertices(p);qs=[project(x,p[23+i*6:29+i*6]) for i in range(5)];rs=[]
 for vi,i,q,unc,w,_ in obs:rs.extend((qs[vi][i]-q)/unc*np.sqrt(w))
 # Weak compactness/depth prior regularizes an underdetermined problem.
 rs.extend((p[:23]-p0[:23])/.8*.25)
 for i in range(5):rs.extend((p[23+i*6:26+i*6]-p0[23+i*6:26+i*6])/np.array([15,15,12])*.2)
 return np.array(rs)
fit=least_squares(residual,p0,bounds=(lo,hi),loss='soft_l1',f_scale=2,max_nfev=2500,ftol=1e-10,xtol=1e-10,gtol=1e-10)
x=vertices(fit.x)
central=[['F01','F02L','F03L','F03C'],['F01','F03C','F03R','F02R'],['F03L','F04','F03C'],['F03C','F04','F03R']]
side=[['F02R','S02R','S03R'],['F02R','S03R','S04R'],['F02R','S04R','F03R'],['F03R','S04R','F04']]
config={'phase':'5B-1','baseline':'7ca2844c32a8ec8a840df0b5e16f78a1b2368c5c','coordinate_convention':'+X = red-front image R, +Y posterior, +Z up; near-side identity tentative','units':'arbitrary relative units; not manufacturing dimensions','vertices':{},'parts':{'CentralArmor':central,'RightWedgeArmor':side},'seam':{'chain':['F02R','F03R','F04'],'method':'identical shared endpoint coordinates across two object boundaries; no overlap/offset; no welded manufacturing solid','supported_side_perimeter':['F02R','S02R','S03R','S04R'],'inferred_connector_faces':side[2:],'caution':'Connector spans unmodeled front/eye-region support; a coarse surface hypothesis, no eye construction; not an observed seam topology.'},'cameras':{},'solver':{'method':'scipy least_squares soft_l1','success':bool(fit.success),'cost':fit.cost,'robust_scale':2,'tentative_identity_weight':.18,'prior_weight':.25,'prior_vector':p0.tolist(),'lower_bounds':lo.tolist(),'upper_bounds':hi.tolist(),'solution_vector':fit.x.tolist(),'gauge':'F01=(0,0,1), F04=(0,-1,-1); central L points are independent estimates; no mirrored left-side armor is created','identifiability':'NOT uniquely identifiable. Priors, camera bounds, orthographic assumption and semantic matching control depth.','projection':'orthographic candidate only; perspective/lens unknown'},'residuals':[]}
for i,k in enumerate(keys):
 sources=[]
 for vi,j,q,unc,w,c in obs:
  if j==i:sources.append({'observation_id':views[vi]+':'+k,'xy':q.tolist(),'identity_status':c,'soft_weight':w})
 config['vertices'][k]={'xyz':x[i].tolist(),'coordinate_status':'estimated_all_axes','sources':sources,'source_id_is_hypothesis':True,'note':'2D observations constrain projections only; no axis is a direct measured 3D coordinate.'}
for vi,n in enumerate(views):
 c=fit.x[23+vi*6:29+vi*6];config['cameras'][n]={'yaw_deg':c[0],'elevation_deg':c[1],'image_roll_deg':c[2],'pixels_per_unit':c[3],'image_translation_px':c[4:].tolist(),'projection':'ORTHO','original_resolution':[A['images'][n]['width'],A['images'][n]['height']],'camera_distance':10,'principal_point':'image_translation is alignment, not calibrated optical center'}
 q=project(x,c)
 for vj,i,xy,unc,w,status in obs:
  if vi!=vj:continue
  sensitivity=[]
  for delta in [-7,7]:
   cc=c.copy();cc[0]+=delta;sensitivity.append({'yaw_delta_deg':delta,'projected_xy':project(x,cc)[i].tolist()})
  config['residuals'].append({'image':n,'feature_id':keys[i],'observed_xy':xy.tolist(),'projected_xy':q[i].tolist(),'residual_px':float(np.linalg.norm(q[i]-xy)),'soft_weight':w,'identity_status':status,'yaw_only_sensitivity':sensitivity,'interpretation':'image reprojection discrepancy, not a physical shape error'})
config['inputs_sha256']={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in ['design/phase5a/annotations.json','artifacts/phase5a-reference-annotations/correspondence.md','docs/phase5a-reference-review.md']}
(OUT/'reconstruction.json').write_text(json.dumps(config,indent=2)+'\n')
paths=subprocess.check_output(['git','ls-tree','-r','--name-only',config['baseline']],cwd=ROOT,text=True).splitlines()
subprocess.run(['git','diff','--exit-code',config['baseline'],'--',*paths],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
protected={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths}
(OUT/'protected-baseline.json').write_text(json.dumps(protected,indent=2)+'\n')
print('fit',fit.success,fit.cost);print('vertices',dict(zip(keys,x.round(3).tolist())))
for n in views:
 rr=[o['residual_px'] for o in config['residuals'] if o['image']==n];print(n,'mean/max px',np.mean(rr),max(rr),'camera',config['cameras'][n])

"""Independent STEP1D output checks and continuous piecewise-linear contour audit.
Run after analyze.py. Writes only new STEP1D reports and validation manifest.
"""
import csv,json,hashlib
from pathlib import Path
import numpy as np
from PIL import Image
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
read=lambda p:json.loads(p.read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
a=read(R/'artifacts/phase5b3a-geometry-analysis/mesh-audit.json');n=np.array(read(R/'design/phase5b3/eye-placement.json')['support_facet']['normal']);u=np.cross(n,[0,0,1.]);u/=np.linalg.norm(u);basis=np.stack([u,np.cross(n,u)])
obs=np.array(read(R/'artifacts/phase5b3a-step1b-analysis/white-line-observation.json')['native_polylines']['trial'])
def project(q,view='red-front'):
 c=a['views'][view];m=np.array(c['camera_matrix_world']);w,h=c['resolution'];J=np.stack([m[:3,0],-m[:3,1]])*max(w,h)/c['ortho_scale'];return (q-m[:3,3])@J.T+np.array([w/2,h/2])
def height(points,q,tr):
 z=points@basis.T;uv=q@basis.T;out=np.full(len(z),np.nan)
 for t in tr:
  aa,bb,cc=uv[t];M=np.stack([bb-aa,cc-aa],axis=1);bc=np.linalg.solve(M,(z-aa).T).T;ok=(bc>=-1e-8).all(1)&(bc.sum(1)<=1+1e-8);h=q[t]@n;out[ok]=h[0]+bc[ok]@(h[1:]-h[0])
 return out

def exact_contour(q,tr):
 xy=project(q);ed=np.unique(np.sort(np.concatenate([tr[:,[0,1]],tr[:,[1,2]],tr[:,[2,0]]]),axis=1),axis=0);aa,bb=xy[ed[:,0]],xy[ed[:,1]];dy=bb[:,1]-aa[:,1];ok=abs(dy)>1e-11;aa,bb,dy=aa[ok],bb[ok],dy[ok];slopes=(bb[:,0]-aa[:,0])/dy;ints=aa[:,0]-slopes*aa[:,1];lo=np.minimum(aa[:,1],bb[:,1]);hi=np.maximum(aa[:,1],bb[:,1]);yl,yh=obs[0,1],obs[-1,1]
 breaks=np.unique(np.r_[yl,yh,obs[:,1],xy[(xy[:,1]>yl)&(xy[:,1]<yh),1]]);mx=0.;worst=None
 # Each interval has a fixed set of active edges and a linear target. The
 # rightmost edge is an upper envelope of lines, with changes only at computed
 # intersections. Checking those plus interval endpoints yields extrema.
 for left,right in zip(breaks[:-1],breaks[1:]):
  if right-left<1e-10:continue
  mid=(left+right)/2;active=(lo<=mid)&(hi>=mid);ids=np.flatnonzero(active);ids=ids[np.argsort(slopes[ids],kind='stable')];stack=[];starts=[]
  for i in ids:
   m,b=float(slopes[i]),float(ints[i])
   if stack and abs(m-stack[-1][0])<1e-12:
    if b<=stack[-1][1]:continue
    stack.pop();starts.pop()
   start=-np.inf
   while stack:
    start=(stack[-1][1]-b)/(m-stack[-1][0])
    if start>starts[-1]:break
    stack.pop();starts.pop()
   if not stack:start=-np.inf
   stack.append((m,b));starts.append(start)
  ys=np.r_[left,right,[v for v in starts if left<v<right]]
  # Select the active upper-envelope line via its interval start.
  ind=np.searchsorted(starts,ys,side='right')-1;coeff=np.array(stack);xs=coeff[ind,0]*ys+coeff[ind,1];target=np.interp(ys,obs[:,1],obs[:,0]);error=xs-target;j=int(np.argmax(abs(error)))
  if abs(error[j])>mx:mx=float(abs(error[j]));worst={'y':float(ys[j]),'signed_x_error_px':float(error[j]),'outer_x':float(xs[j]),'white_target_x':float(target[j])}
 return {'max_abs_error_px':mx,'worst_location':worst,'method':'Floating-point extrema of piecewise-linear outer envelope over all mesh-edge endpoints and upper-envelope line intersections, not only scanline samples'}

results=read(O/'analysis.json');base=read(R/'artifacts/phase5b3a-step1c-analysis/C5_biharmonic-numeric.json');baseq=np.array(base['vertices_after']);basetr=np.array(base['triangles']);audits={'saved_C5_N24':exact_contour(baseq,basetr)};rows=[]
for name,s in results['candidates'].items():
 data=read(O/(name+'-numeric.json'));q=np.array(data['vertices_before']);r=np.array(data['vertices_after']);tr=np.array(data['triangles']);owners=np.array(data['original_face']);d=r-q
 assert np.max(np.linalg.norm(d-(d@n)[:,None]*n,axis=1))<1e-9
 active=(np.linalg.norm(d[tr],axis=2)>1e-10).any(1);assert (owners[active]==1).all()
 assert s['all_old_vertices_fixed_max_error']==0
 assert s['edge_nonmanifold_count']==0 and s['euler_characteristic']==1
 assert s['new_central_left_intersection_pairs']==0
 assert sum(b['samples'] for b in s['contact_bands'].values())==768
 assert max(b['max_clearance_change'] for b in s['contact_bands'].values())<1e-8
 assert s['continuous_hardware_clearance_projection_lower_bound']>=.02
 # C5 reference is evaluated at the same original UV coordinates, avoiding a
 # misleading comparison between unrelated vertex IDs across subdivisions.
 reference_h=height(q,baseq,basetr);assert np.isfinite(reference_h).all();ref=q+((reference_h-q@n)[:,None])*n
 shape={}
 for view in ['front','right','oblique-right']:
  dd=np.linalg.norm(project(r,view)-project(ref,view),axis=1);shape[view]={'max_px':float(dd.max()),'rms_px':float(np.sqrt(np.mean(dd*dd)))}
 audits[name]=exact_contour(r,tr);assert audits[name]['max_abs_error_px']+1e-7>=s['raw_white_polyline_max_abs_error_150_scanlines']
 audits[name]['shape_difference_from_saved_C5']=shape
 rows.append([name,s['grid_subdivision_N'],s['basis_control_coefficients'],s['auxiliary_numeric_vertices_total'],s['changed_numeric_vertices'],audits[name]['max_abs_error_px'],s['raw_white_polyline_max_abs_error_150_scanlines'],s['max_modified_edge_dihedral_deg'],s['max_new_interference_count'],s['continuous_hardware_clearance_projection_lower_bound'],shape['front']['max_px'],shape['right']['max_px'],shape['oblique-right']['max_px']])
 print(name,'exact max',audits[name]['max_abs_error_px'],flush=True)
(O/'continuous-contour-audit.json').write_text(json.dumps(audits,indent=2)+'\n')
with (O/'metrics.csv').open('w',newline='') as f:
 w=csv.writer(f,lineterminator='\n');w.writerow(['candidate','N','basis_coefficients','auxiliary_numeric_vertices','changed_vertices','continuous_piecewise_max_error_px','sampled150_max_error_px','max_adjacent_normal_deg','new_interference_count','hardware_clearance_lower_bound','C5_front_max_difference_px','C5_right_max_difference_px','C5_oblique_max_difference_px']);w.writerows(rows)
for f in O.glob('*.png'):
 with Image.open(f) as im:im.verify()
protected=read(O/'protected-baseline.json')
for name,h in protected.items():assert sha(R/name)==h,name
validation=read(O/'validation.json');validation['independent_numeric_checks_passed']=True;validation['continuous_contour_audit_complete']=True;validation['files_sha256']={f.name:sha(f) for f in O.iterdir() if f.is_file() and f.name!='validation.json'}
review=R/'docs/phase5b3a-step1d-review.md'
if review.exists():validation['review_sha256']=sha(review)
(O/'validation.json').write_text(json.dumps(validation,indent=2)+'\n')
print('PASS independent outputs, continuous contour extrema, all baseline hashes; STOP STEP1D')

"""Fit a circle-based armor-following R rim; image samples are curve constraints.
Existing armor and inherited cameras are immutable. No manufacturing joint.
"""
import json,math,argparse
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
ROOT=Path(__file__).resolve().parents[2];ap=argparse.ArgumentParser();ap.add_argument('--output-dir',default='design/phase5b3');arg=ap.parse_args();out=ROOT/arg.output_dir;out.mkdir(parents=True,exist_ok=True);assert not (out/'eye-placement.json').exists()
a=json.loads((ROOT/'design/phase5a/annotations.json').read_text());bc=json.loads((ROOT/'design/phase5b1/reconstruction.json').read_text());bp=json.loads((ROOT/'artifacts/phase5b2-symmetric-armor/build-proof.json').read_text());tess=json.loads((ROOT/'artifacts/phase5b2-symmetric-armor/evaluated-triangles.json').read_text());rg=bp['geometry']['RightWedgeArmor'];vid=dict(zip(rg['ids'],rg['vertices']));A,B,C=[np.array(vid[k]) for k in ['F02R','S04R','F03R']];nf=np.array(rg['normals'][2]);nf/=np.linalg.norm(nf);ny=math.degrees(math.atan2(nf[0],-nf[1]));ne=math.degrees(math.asin(nf[2]));N=96;angles=np.arange(N)*2*np.pi/N
obs=[]
for name,d in a['images'].items():
 for k,o in d['observations'].items():
  if ':ER' in k and o['xy'] is not None:obs.append((name,k,np.array(o['xy'],float),o['uncertainty_px']))
triangles=[];trilabels=[]
for name,gg in tess['geometry'].items():
 if name=='LeftWedgeArmor':continue
 for i,f in enumerate(gg['triangles']):triangles.append(np.array([gg['vertices'][j] for j in f]));trilabels.append([name,i])
triangles=np.array(triangles);ta=triangles[:,0];e1=triangles[:,1]-ta;e2=triangles[:,2]-ta;direction=-nf;cr=np.cross(direction,e2);det=np.einsum('ij,ij->i',e1,cr)
def cast(points):
 tv=points[:,None,:]-ta;uv=np.einsum('nmj,mj->nm',tv,cr)/det;cr2=np.cross(tv,e1);vv=np.einsum('nmj,j->nm',cr2,direction)/det;depth=np.einsum('nmj,mj->nm',cr2,e2)/det;mask=(uv>=-1e-7)&(vv>=-1e-7)&(uv+vv<=1+1e-7)&(depth>=0);dist=np.where(mask,depth,np.inf);idx=np.argmin(dist,axis=1);z=dist[np.arange(len(points)),idx];ok=np.isfinite(z);foot=points-np.where(ok,z,1)[:,None]*nf;return foot,ok,idx,z

def proj(x,name):
 c=bc['cameras'][name];ya,ee,ro=np.radians([c['yaw_deg'],c['elevation_deg'],c['image_roll_deg']]);r=np.array([np.cos(ya),np.sin(ya),0]);u=np.array([-np.sin(ee)*np.sin(ya),np.sin(ee)*np.cos(ya),np.cos(ee)]);q=np.stack([x@r,-x@u],axis=-1);rot=np.array([[np.cos(ro),-np.sin(ro)],[np.sin(ro),np.cos(ro)]]);return c['pixels_per_unit']*(q@rot.T)+c['image_translation_px']
def params(p):
 b,c,r,yaw,el=p;mount=(1-b-c)*A+b*B+c*C;ya,ee=np.radians([yaw,el]);normal=np.array([np.sin(ya)*np.cos(ee),-np.cos(ya)*np.cos(ee),np.sin(ee)]);u=np.array([np.cos(ya),np.sin(ya),0]);v=np.cross(normal,u);v/=np.linalg.norm(v);return mount,r,normal,u,v
def curve(p,rad=None,height=.045):
 mount,r,n,u,v=params(p);rad=r if rad is None else rad;scaffold=mount+nf+rad*(np.cos(angles)[:,None]*u+np.sin(angles)[:,None]*v);foot,ok,idx,dist=cast(scaffold);return foot+height*nf,foot,ok,idx,scaffold

def nearest(q,points):
 p=points;edge=np.roll(p,-1,axis=0)-p;t=np.clip(np.einsum('ij,ij->i',q-p,edge)/np.einsum('ij,ij->i',edge,edge),0,1);x=p+t[:,None]*edge;d=np.linalg.norm(q-x,axis=1);j=int(np.argmin(d));return j,float(t[j]),float(d[j]),x[j]
def residual(p):
 world,foot,ok,idx,sc=curve(p);qs={name:proj(world,name) for name in bc['cameras']};rs=[]
 for name,k,q,unc in obs:
  _,_,d,_=nearest(q,qs[name]);w={'7034':3,'red-front':1.5,'silver-side':1,'7030':1,'7032':1}[name];rs.append(d/max(5,unc)*math.sqrt(w))
 rs.extend([(p[3]-ny)/8*.6,(p[4]-ne)/8*.6,max(0,p[0]+p[1]-.94)*30,float(np.sum(~ok))*10]);return np.array(rs)
p0=[.36,.30,.52,ny,ne];lo=[.12,.12,.38,ny-10,ne-8];hi=[.70,.65,.65,ny+8,ne+8];fit=least_squares(residual,p0,bounds=(lo,hi),loss='soft_l1',f_scale=2,max_nfev=1500);mount,r,n,u,v=params(fit.x)
bands={};contacts=[]
for band,rad,height in [('support_outer_base',r+.018,-.0015),('support_inner_base',r-.065,-.0015),('support_outer_top',r+.018,.022),('support_inner_top',r-.065,.022),('ring_outer_top',r,.045),('ring_inner_top',r-.055,.045),('ring_outer_base',r,.020),('ring_inner_base',r-.055,.020)]:
 world,foot,ok,idx,sc=curve(fit.x,rad,height);assert all(ok),(band,np.sum(~ok));bands[band]=world.tolist()
 for j in range(N):contacts.append({'band':band,'sample':j,'armor':trilabels[idx[j]][0],'triangle':trilabels[idx[j]][1],'foot_xyz':foot[j].tolist(),'surface_offset_along_support_normal':height,'scaffold_xyz':sc[j].tolist(),'world_xyz':world[j].tolist()})
world=np.array(bands['ring_outer_top']);mapping=[]
for name,k,q,unc in obs:
 j,t,err,xy=nearest(q,proj(world,name));pt=(1-t)*world[j]+t*world[(j+1)%N]
 mapping.append({'observation_id':k,'image':name,'observed_xy':q.tolist(),'curve_id':'RightEyeOuterSurfaceCurve','angle_candidate_rad':float((j+t)*2*np.pi/N),'xyz_candidate':pt.tolist(),'projected_xy':xy.tolist(),'residual_px':err,'control_segment':[f'ER_OUT_{j:03}',f'ER_OUT_{(j+1)%N:03}'],'segment_fraction':t,'identity':'nearest projected curve candidate, not a measured physical vertex match','coordinate_uncertainty_px':unc})
# Measure departure from a planar circle, rather than silently calling it exact.
nominal=mount+.045*nf+r*(np.cos(angles)[:,None]*u+np.sin(angles)[:,None]*v);departure=np.linalg.norm(world-nominal,axis=1)
config={'phase':'5B-3','baseline':'e039fde0ae77c98258f1168a31d747d004e07e3f','scope':'R outer rim + thin annular appearance support; no eye interior','units':'arbitrary relative units; appearance offsets are provisional, not manufacturing thickness','shape':'circle scaffold projected along supporting armor normal onto immutable armor; surface-following nonplanar ring, not an exact planar 3D circle','support_facet':{'object':'RightWedgeArmor','triangle_controls':['F02R','S04R','F03R'],'normal':nf.tolist()},'parameters':{'mount_center_xyz':mount.tolist(),'nominal_outer_radius':float(r),'nominal_inner_radius':float(r-.055),'normal':n.tolist(),'basis_u':u.tolist(),'basis_v':v.tolist(),'nominal_normal_yaw_deg':float(fit.x[3]),'nominal_normal_elevation_deg':float(fit.x[4]),'ring_top_surface_offset':.045,'ring_base_surface_offset':.020,'support_top_offset':.022,'support_base_offset':-.0015,'support_outer_radius':float(r+.018),'support_inner_radius':float(r-.065),'segments':N,'axis':'all offsets along unchanged supporting-facet normal','max_surface_following_departure_from_nominal_circle':float(max(departure))},'solver':{'success':bool(fit.success),'solution_vector':fit.x.tolist(),'lower_bounds':lo,'upper_bounds':hi,'initial_vector':p0,'method':'soft_l1 point-to-projected-polyline distances, fixed source cameras, facet-normal prior','camera_refit':False,'correspondence':'curve-distance constraints; no cross-view sample-index matching'},'bands':bands,'contacts':contacts,'mapping':mapping,'cameras':bc['cameras'],'uncertainty':['Uncalibrated inherited orthographic cameras and contradictory AI eye sizes','Scaffold orientation estimated; actual ring normals follow faceted armor','Surface-following contour departs from exact planar circle','Support is an appearance mock-up, no fixing hardware or manufacturing design']}
(out/'eye-placement.json').write_text(json.dumps(config,indent=2)+'\n');print('fit',fit.x,'departure',max(departure),'center',mount)
for name in a['images']:
 e=[x['residual_px'] for x in mapping if x['image']==name];print(name,'mean/max px',np.mean(e),max(e))

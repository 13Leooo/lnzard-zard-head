"""STEP1C: numerical replacement surfaces only. No bpy, no existing file writes.
System Python: NumPy, SciPy, Matplotlib. Generated outputs remain in this directory.
"""
import os
os.environ.setdefault('MPLCONFIGDIR','/tmp/zard-step1c-mpl')
import json,hashlib,subprocess,csv
from pathlib import Path
import numpy as np
from scipy.spatial import ConvexHull,Delaunay
from scipy.sparse import csr_matrix,diags
from scipy.sparse.linalg import spsolve
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
BASE='1bb0139e829f9791d4048b105b9145bf3a08500c'
read=lambda p:json.loads((R/p).read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
a=read('artifacts/phase5b3a-geometry-analysis/mesh-audit.json');e=read('design/phase5b3/eye-placement.json');proof=read('artifacts/phase5b3-right-eye/build-proof.json')['all_geometry'];obs=read('artifacts/phase5b3a-step1b-analysis/white-line-observation.json')
assert all(np.array_equal(np.array(gg['matrix_world']),np.eye(4)) for gg in proof.values()), 'World transform must be applied before comparison'
p=a['parts']['RightWedgeArmor'];old=np.array([x['xyz'] for x in p['vertices']]);oldtris=np.array(p['triangles']);n=np.array(e['support_facet']['normal']);u=np.cross(n,[0.,0.,1.]);u/=np.linalg.norm(u);v=np.cross(n,u);basis=np.stack([u,v]);uvold=old@basis.T
T,B=old[2],old[3];contacts=np.array([x['world_xyz'] for x in e['contacts']]);feet=np.array([x['foot_xyz'] for x in e['contacts']]);footuv=feet@basis.T
frozen=np.concatenate([np.array(proof[k]['vertices']) for k in ['EyeR_OuterRing','EyeR_AnnularSupport']]);fuv=frozen@basis.T;hull=fuv[ConvexHull(fuv).vertices]
# All frozen polygons lie inside this convex UV hull, not just the 768 samples.
def cross2(a,b):return a[...,0]*b[...,1]-a[...,1]*b[...,0]
def signed_distance(q,poly):
 q=np.atleast_2d(q);aa=poly;ed=np.roll(poly,-1,axis=0)-aa;z=q[:,None,:]-aa;tt=np.clip(np.sum(z*ed,axis=2)/np.sum(ed*ed,axis=1),0,1);dd=np.linalg.norm(z-tt[:,:,None]*ed,axis=2).min(axis=1);cc=cross2(ed,z);inside=(cc>=-1e-10).all(axis=1)|(cc<=1e-10).all(axis=1);return np.where(inside,-dd,dd)
def poly_distance(tri,poly):
 # Convex polygon SAT, then exact minimum vertex/edge distance if disjoint.
 edges=np.concatenate([np.roll(tri,-1,axis=0)-tri,np.roll(poly,-1,axis=0)-poly]);axes=np.stack([-edges[:,1],edges[:,0]],axis=1);q=tri@axes.T;z=poly@axes.T
 separate=(q.max(0)<z.min(0)-1e-12)|(z.max(0)<q.min(0)-1e-12)
 if not separate.any():return 0.
 return float(min(abs(signed_distance(tri,poly)).min(),abs(signed_distance(poly,tri)).min()))
def project(q,view='red-front'):
 c=a['views'][view];m=np.array(c['camera_matrix_world']);w,h=c['resolution'];J=np.stack([m[:3,0],-m[:3,1]])*max(w,h)/c['ortho_scale'];return (np.asarray(q)-m[:3,3])@J.T+np.array([w/2,h/2])
c=a['views']['red-front'];m=np.array(c['camera_matrix_world']);J=np.stack([m[:3,0],-m[:3,1]])*max(c['resolution'])/c['ortho_scale'];origin=np.array(c['resolution'])/2-J@m[:3,3]
side=old[oldtris[1]];sideuv=side@basis.T
# UV point in original side polygon, then lift along fixed normal to target pixel.
def seeds_for(panel):
 targets=np.array(obs['native_polylines'][panel.removesuffix('_full')]);targets=targets if panel.endswith('_full') else targets[1:-1];items=[]
 aa,bb,cc=side;ee=bb-aa;ff=cc-aa;M=J@np.stack([ee,ff],axis=1)
 for target in targets:
  opts=[]
  for amplitude in np.linspace(0,1.,2001):
   bc=np.linalg.solve(M,target-origin-J@aa-amplitude*(J@n))
   if bc.min()<-1e-10 or bc.sum()>1+1e-10:continue
   seed=aa+bc[0]*ee+bc[1]*ff;z=seed@basis.T;dh=float(signed_distance(z,hull)[0]);db=-float(signed_distance(z,sideuv)[0]);score=min(dh-.02,db)
   opts.append((score,amplitude,seed,dh,db))
  if not opts:raise ValueError('No side-face solution for observed target')
  score,amplitude,seed,dh,db=max(opts,key=lambda k:k[0]);items.append({'target_xy':target.tolist(),'seed_xyz':seed.tolist(),'amplitude':float(amplitude),'hull_clearance':dh,'side_edge_clearance':db,'score':float(score)})
 return items
seeds={k:seeds_for(k) for k in ['source','trial','trial_full']}
# Per-original-face continuous conservative footprint and contact spacing.
regions={}
for ti in [1,2,3]:
 mask=np.array([x['triangle']==ti for x in e['contacts']]);q=footuv[mask];h=q[ConvexHull(q).vertices];faceuv=uvold[oldtris[ti]];area=ConvexHull(q).volume;edge_clear=-signed_distance(q,faceuv)
 regions[f'R:P{ti:02}']={'samples':int(mask.sum()),'contact_hull_uv':h.tolist(),'convex_hull_area':float(area),'face_projected_area':float(abs(cross2(faceuv[1]-faceuv[0],faceuv[2]-faceuv[0]))/2),'minimum_foot_to_face_edge':float(edge_clear.min()),'note':'Per-face convex hull overprotects holes; adjacent facets must be protected together. Margin measured in support-plane relative units, not manufacturing clearance.'}
# A source-face segment interpolation may cross a facet boundary. Face samples
# alone do not define full swept hardware; full hardware UV hull protects it.
# Build a CONFORMING subdivided right-armor sheet in memory. Other three faces
# get only coplanar subdivision. All seam/old vertex coordinates are invariant.
def make_sheet(N,extra):
 vv=[];tt=[];owners=[];index={};centers={}
 def key(q):return tuple(np.round(q,10))
 def add(q):
  k=key(q)
  if k not in index:index[k]=len(vv);vv.append(np.array(q))
  return index[k]
 for ti,t in enumerate(oldtris):
  aa,bb,cc=old[t];pts=[aa+(bb-aa)*(i/N)+(cc-aa)*(j/N) for i in range(N+1) for j in range(N+1-i)]
  if ti==1:pts+=list(extra)
  # Dedup exact numerical nodes inside this face, shared nodes globally welded.
  pts=np.array(list({key(q):q for q in pts}.values()));z=pts@basis.T;dt=Delaunay(z)
  ids=np.array([add(q) for q in pts])
  for tri in dt.simplices:
   xyz=pts[tri]
   if abs(cross2(z[tri[1]]-z[tri[0]],z[tri[2]]-z[tri[0]]))<1e-12:continue
   if np.dot(np.cross(xyz[1]-xyz[0],xyz[2]-xyz[0]),n)<0:tri=tri[[0,2,1]]
   tt.append(ids[tri]);owners.append(ti)
 return np.array(vv),np.array(tt),np.array(owners)
def path_for(panel):
 ss=seeds[panel];xyz=np.vstack([T,*[x['seed_xyz'] for x in ss],B]);amp=np.array([0,*[x['amplitude'] for x in ss],0]);return xyz,amp

def generate(name,panel,N,margin,width,kind):
 line,amps=path_for(panel)
 # Include 6 samples along each path segment, so actual candidate contour is
 # evaluated from numerical triangles rather than assumed from control points.
 extra=np.concatenate([np.linspace(aa,bb,7) for aa,bb in zip(line[:-1],line[1:])]);q,tris,owners=make_sheet(N,extra);z=q@basis.T
 # Protect every whole triangle intersecting or approaching full hardware hull.
 # Hence new surface never crosses the continuous hardware, including samples gaps.
 clear=np.array([poly_distance(z[t],hull) if own==1 else 0 for t,own in zip(tris,owners)])
 protected=np.unique(tris[(owners!=1)|(clear<margin)]);locked=np.zeros(len(q),bool);locked[protected]=True
 # All original face boundaries fixed: graph conforming, no central/left change.
 dist_edge=-signed_distance(z,sideuv);locked|=dist_edge<1e-8
 if kind=='ball':
  center=feet.mean(0);rad=np.max(np.linalg.norm(feet-center,axis=1))+.03;locked|=np.linalg.norm(q-center,axis=1)<=rad
 d=np.zeros(len(q));nearest=np.full(len(q),np.inf);lineuv=line@basis.T
 for i,(aa,bb) in enumerate(zip(lineuv[:-1],lineuv[1:])):
  ed=bb-aa;t=np.clip(((z-aa)@ed)/(ed@ed),0,1);dd=np.linalg.norm(z-aa-t[:,None]*ed,axis=1);hh=amps[i]*(1-t)+amps[i+1]*t;ix=dd<nearest;nearest[ix]=dd[ix];d[ix]=hh[ix]
 if kind=='single':
  k=lineuv[3];nearest=np.linalg.norm(z-k,axis=1);d[:]=amps[3]
 # Compact tent ridge with C1 zero at its footprint edge; no added armor layer.
 d*=np.maximum(0,1-nearest/width)**2;d[locked]=0
 if kind in ['harmonic','biharmonic']:
  # Constrained numerical sheet fairing; no production geometry API.
  rows=[];cols=[];weights=[]
  edges=np.unique(np.sort(np.concatenate([tris[:,[0,1]],tris[:,[1,2]],tris[:,[2,0]]]),axis=1),axis=0)
  for aa,bb in edges:
   wt=1/max(np.linalg.norm(z[aa]-z[bb]),1e-6)
   rows.extend([aa,bb]);cols.extend([bb,aa]);weights.extend([wt,wt])
  W=csr_matrix((weights,(rows,cols)),shape=(len(q),len(q)));L=diags(np.asarray(W.sum(axis=1)).ravel())-W
  prescribed=locked.copy();d[:]=0
  for i,(aa,bb) in enumerate(zip(lineuv[:-1],lineuv[1:])):
   for tt in np.linspace(0,1,7):
    zz=aa+tt*(bb-aa);ix=int(np.argmin(np.linalg.norm(z-zz,axis=1)))
    assert np.linalg.norm(z[ix]-zz)<1e-8
    if not locked[ix]:prescribed[ix]=True;d[ix]=(1-tt)*amps[i]+tt*amps[i+1]
  A=L if kind=='harmonic' else L.T@L
  free=np.flatnonzero(~prescribed);fix=np.flatnonzero(prescribed)
  if len(free):d[free]=spsolve(A[free][:,free],-A[free][:,fix]@d[fix])
  d[locked]=0
 after=q+d[:,None]*n
 return {'name':name,'panel':panel,'N':N,'margin':margin,'width':width,'kind':kind,'before':q,'after':after,'triangles':tris,'owners':owners,'clear':clear,'locked':locked,'displacement':d,'controls':line,'amplitudes':amps}

def sample_height(points,vertices,tris):
 # Since this is an injective UV graph, interpolate unique support-normal height.
 z=np.asarray(points)@basis.T;vs=vertices@basis.T;result=np.full(len(z),np.nan)
 for t in tris:
  aa,bb,cc=vs[t];mat=np.stack([bb-aa,cc-aa],axis=1)
  if abs(np.linalg.det(mat))<1e-12:continue
  bc=np.linalg.solve(mat,(z-aa).T).T;inside=(bc[:,0]>=-1e-8)&(bc[:,1]>=-1e-8)&(bc.sum(1)<=1+1e-8)
  heights=vertices[t]@n;result[inside]=heights[0]+bc[inside]@(heights[1:]-heights[0])
 return np.asarray(points)@n-result

def envelope(vertices,tris,ys):
 # Rightmost union-of-projected-triangles envelope; no depth or normal assumptions.
 xy=project(vertices);edges=np.unique(np.sort(np.concatenate([tris[:,[0,1]],tris[:,[1,2]],tris[:,[2,0]]]),axis=1),axis=0);aa,bb=xy[edges[:,0]],xy[edges[:,1]];out=[]
 for y in ys:
  dy=bb[:,1]-aa[:,1];good=(abs(dy)>1e-10)&(y>=np.minimum(aa[:,1],bb[:,1])-1e-8)&(y<=np.maximum(aa[:,1],bb[:,1])+1e-8);t=(y-aa[good,1])/dy[good];xs=aa[good,0]+t*(bb[good,0]-aa[good,0]);out.append(float(xs.max()) if len(xs) else None)
 return np.array(out)

def tri_intersection(a,b,tol=1e-9):
 ea=np.roll(a,-1,axis=0)-a;eb=np.roll(b,-1,axis=0)-b;na=np.cross(ea[0],ea[1]);nb=np.cross(eb[0],eb[1]);axes=np.vstack([na,nb,np.cross(ea[:,None,:],eb[None,:,:]).reshape(-1,3),np.cross(na,ea),np.cross(nb,eb)])
 lengths=np.linalg.norm(axes,axis=1);axes=axes[lengths>1e-12]/lengths[lengths>1e-12,None]
 pa=a@axes.T;pb=b@axes.T
 return not ((pa.max(0)<pb.min(0)-tol)|(pb.max(0)<pa.min(0)-tol)).any()
testA=np.array([[0.,0.,0.],[1.,0.,0.],[0.,1.,0.]])
assert tri_intersection(testA,np.array([[.2,.2,-1.],[.2,.2,1.],[.8,.2,0.]]))
assert not tri_intersection(testA,testA+np.array([0.,0.,1.]))
assert tri_intersection(testA,testA*.2+np.array([.1,.1,0.]))
assert abs(poly_distance(np.array([[2.,0.],[3.,0.],[2.,1.]]),np.array([[0.,0.],[1.,0.],[1.,1.],[0.,1.]]))-1.)<1e-10
fixed_armor=[]
for name in ['CentralArmor','LeftWedgeArmor']:
 pp=a['parts'][name];verts=np.array([x['xyz'] for x in pp['vertices']]);fixed_armor.extend(verts[np.array(pp['triangles'])])
fixed_armor=np.array(fixed_armor)

def metrics(c):
 q=c['before'];r=c['after'];tr=c['triangles'];d=c['displacement'];active=(abs(d[tr])>1e-10).any(1);clear=c['clear'][active];h0=sample_height(contacts,q,tr);h1=sample_height(contacts,r,tr);assert np.isfinite(h0).all() and np.isfinite(h1).all();assert np.max(abs(h0-np.array([x['surface_offset_along_support_normal'] for x in e['contacts']])))<1e-5
 line,amp=path_for(c['panel']);target=project(line+amp[:,None]*n);ys=np.linspace(target[0,1]+.001,target[-1,1]-.001,100);wanted=np.interp(ys,target[:,1],target[:,0]);actual=envelope(r,tr,ys);error=actual-wanted
 # Vertex-to-target reading samples: actual OUTER contour, not control-point fit.
 readpts=np.array(obs['native_polylines'][c['panel'].removesuffix('_full')]);env=envelope(r,tr,readpts[:,1]);resid=env-readpts[:,0]
 rawys=np.linspace(readpts[0,1],readpts[-1,1],150);rawtarget=np.interp(rawys,readpts[:,1],readpts[:,0]);rawenv=envelope(r,tr,rawys);rawerr=rawenv-rawtarget
 # Dihedral incl. internal creases, original seams not hidden by a pretty camera.
 normals=np.cross(r[tr[:,1]]-r[tr[:,0]],r[tr[:,2]]-r[tr[:,0]]);areas=np.linalg.norm(normals,axis=1)/2;normals/=np.maximum(2*areas[:,None],1e-20);adj={}
 for i,t in enumerate(tr):
  for x,y in zip(t,np.roll(t,-1)):adj.setdefault(tuple(sorted((int(x),int(y)))),[]).append(i)
 # Validate the sole boundary is the original six-edge outer right perimeter.
 perimeter=uvold[[2,1,0,3,5,4]]
 boundary_edges=[edge for edge,fs in adj.items() if len(fs)==1]
 assert all(abs(signed_distance((q[x]+q[y])@basis.T/2,perimeter)[0])<1e-8 for x,y in boundary_edges), 'Interior T-junction or hole'
 assert len(q)-len(adj)+len(tr)==1, 'Unexpected right-sheet topology'
 angles=[];nonmanifold=0
 for edge,fs in adj.items():
  if len(fs)>2:nonmanifold+=1
  if len(fs)==2 and (active[fs[0]] or active[fs[1]]):angles.append(float(np.degrees(np.arccos(np.clip(normals[fs[0]]@normals[fs[1]],-1,1)))))
 # All unchanged UV triangle domains and positive oriented area -> no right-sheet
 # self intersection; parameter domain is shared conforming triangulation.
 orientation=np.einsum('ij,j->i',np.cross(r[tr[:,1]]-r[tr[:,0]],r[tr[:,2]]-r[tr[:,0]]),n)
 assert (orientation>1e-12).all();assert nonmanifold==0
 pinned_error=0.
 for oldv in old:
  ix=np.argmin(np.linalg.norm(q-oldv,axis=1));assert np.linalg.norm(q[ix]-oldv)<1e-8;pinned_error=max(pinned_error,float(np.linalg.norm(r[ix]-oldv)))
 assert pinned_error==0
 bands={}
 for band in sorted(set(x['band'] for x in e['contacts'])):
  ix=[i for i,x in enumerate(e['contacts']) if x['band']==band];bands[band]={'samples':len(ix),'max_clearance_change':float(np.max(abs(h1[ix]-h0[ix]))),'minimum_signed_clearance':float(h1[ix].min()),'new_or_worsened_penetration_count':int(((h1[ix]<h0[ix]-1e-5)&(h1[ix]<-1e-5)).sum())}
 fixed_pairs_before=set();fixed_pairs_after=set();fixed_hits_before=0;fixed_hits_after=0
 for triangle_id,triangle in enumerate(tr[active]):
  before=q[triangle];after=r[triangle]
  for frozen_id,frozen_triangle in enumerate(fixed_armor):
   if tri_intersection(before,frozen_triangle):fixed_hits_before+=1;fixed_pairs_before.add((triangle_id,frozen_id))
   if tri_intersection(after,frozen_triangle):fixed_hits_after+=1;fixed_pairs_after.add((triangle_id,frozen_id))
 changed_original_faces=sorted(set(int(i) for i in c['owners'][active]));changed_original_area=float(areas[active].sum())
 summary={'panel':c['panel'],'kind':c['kind'],'margin_relative':c['margin'],'transition_width_relative':c['width'],'grid_subdivision_N':c['N'],'auxiliary_numeric_vertices_total':len(q)-len(old),'changed_numeric_vertices':int((abs(d)>1e-10).sum()),'changed_numeric_triangles':int(active.sum()),'original_faces_with_shape_change':[f'R:P{i:02}' for i in changed_original_faces],'maximum_displacement':float(abs(d).max()),'modified_surface_area':changed_original_area,'all_old_vertices_fixed_max_error':pinned_error,'contact_bands':bands,'continuous_hardware_clearance_projection_lower_bound':float(clear.min()) if len(clear) else None,'all_modified_triangle_uv_domains_outside_full_hardware_hull_plus_margin':bool(len(clear)==0 or clear.min()>=c['margin']),'right_graph_no_self_overlap':bool((orientation>0).all()),'boundary_edges_on_original_perimeter':True,'euler_characteristic':len(q)-len(adj)+len(tr),'central_left_triangle_intersections_before':fixed_hits_before,'central_left_triangle_intersections_after':fixed_hits_after,'new_central_left_intersection_pairs':len(fixed_pairs_after-fixed_pairs_before),'edge_nonmanifold_count':nonmanifold,'max_modified_edge_dihedral_deg':max(angles) if angles else 0.,'min_triangle_area':float(areas.min()),'actual_contour_residual_native_px_at_all_six_white_samples':resid.tolist(),'raw_white_polyline_max_abs_error_150_scanlines':float(np.max(abs(rawerr))),'raw_white_polyline_mean_abs_error_150_scanlines':float(np.mean(abs(rawerr))),'actual_contour_max_abs_error_native_px_100_scanlines':float(np.max(abs(error))),'actual_contour_mean_abs_error_native_px_100_scanlines':float(np.mean(abs(error))),'contour_within_7_78px_entire_scanned_span':bool(np.max(abs(error))<=7.78),'status':'NUMERICAL EXPERIMENT ONLY; not an approved mesh or a successful design claim'}
 c['summary']=summary;c['scan_y']=ys;c['target_x']=wanted;c['envelope_x']=actual;c['raw_y']=rawys;c['raw_error']=rawerr
 return summary

# Three distinct local fields, two footprint margins and two independent traces.
configs=[('C0_ball','trial',16,.02,.25,'ball'),('C1_single','trial',16,.02,.22,'single'),('C2_strip','trial',16,.02,.25,'strip'),('C3_wide_margin','trial',16,.05,.32,'strip'),('C2_source','source',16,.02,.25,'strip'),('C4_harmonic','trial',24,.02,.25,'harmonic'),('C5_biharmonic','trial',24,.02,.25,'biharmonic')]
candidates=[]
for cfg in configs:
 print('Generating',cfg[0],flush=True);cc=generate(*cfg);metrics(cc);candidates.append(cc)
# Mesh-refinement check on the most promising strip; no claim from a coarse grid.
for N in [24,32]:
 cfg=(f'C2_refine_{N}','trial',N,.02,.25,'strip');print('Generating',cfg[0],flush=True);cc=generate(*cfg);metrics(cc);candidates.append(cc)
for panel,N in [('trial',32),('source',24)]:
 cfg=(f'C5_{panel}_{N}',panel,N,.02,.25,'biharmonic');print('Generating',cfg[0],flush=True);cc=generate(*cfg);metrics(cc);candidates.append(cc)
cfg=('C6_full_trace','trial_full',32,.02,.25,'biharmonic');print('Generating',cfg[0],flush=True);cc=generate(*cfg);metrics(cc);candidates.append(cc)
# Region geometry export and reproduction parameters, not a .blend/OBJ/STL.
regiondata={'source_baseline':BASE,'support_normal':n.tolist(),'uv_basis':basis.tolist(),'full_hardware_vertex_count':len(frozen),'full_hardware_polygon_count':sum(len(proof[k]['faces']) for k in ['EyeR_OuterRing','EyeR_AnnularSupport']),'full_hardware_convex_hull_uv':hull.tolist(),'regions':regions,'safety_margins_tested':[.02,.05],'safety_note':'Relative modeling distances. Convex UV hull covers all vertices AND full polygons. Continuous projected-domain separation bounds Euclidean distance for changed triangles. Existing intended support embed remains unchanged.'}
(O/'contact-regions.json').write_text(json.dumps(regiondata,indent=2)+'\n')
(O/'candidate-controls.json').write_text(json.dumps({'observations_reused_from':'artifacts/phase5b3a-step1b-analysis/white-line-observation.json','attachment_original_bytes_available':False,'measurement_status':'STEP1B manual measurements reused; original inline image not remeasured or pixel-verified in STEP1C','side_face_seeds':seeds,'control_count':'1 knee control for C1; 4 interior path controls for C2-C5, 6 observed path controls for C6, plus 2 fixed endpoints; tessellation is numerical validation, not a proven minimum production vertex count'},indent=2)+'\n')
result={'baseline':BASE,'candidates':{cc['name']:cc['summary'] for cc in candidates},'method':'Conforming right-sheet UV height graph; change only original side face R:P01, preserve complete hardware convex hull and whole intersecting triangle domains; all other original faces coplanar/fixed. No overlaid armor part.','unverified':'No production topology optimized; face visibility/occlusion and naturalness not proven by point projection. Full central/left-vs-right collision handled separately in report; no physical clearances or manufacturing units.','no_step2':True}
(O/'analysis.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
assert (signed_distance(fuv,hull)<=1e-8).all()
for cc in candidates:
 ss=cc['summary']
 assert ss['original_faces_with_shape_change']==['R:P01']
 assert ss['all_modified_triangle_uv_domains_outside_full_hardware_hull_plus_margin']
 assert ss['new_central_left_intersection_pairs']==0
 assert max(b['max_clearance_change'] for b in ss['contact_bands'].values())<1e-8
# Save array-only numerical experiments to JSON for independent evaluation.
for cc in candidates:
 (O/(cc['name']+'-numeric.json')).write_text(json.dumps({'not_production_mesh':True,'vertices_before':cc['before'].tolist(),'vertices_after':cc['after'].tolist(),'triangles':cc['triangles'].tolist(),'original_face':cc['owners'].tolist()},separators=(',',':'))+'\n')
with (O/'contact-samples.csv').open('w',newline='') as out:
 writer=csv.writer(out,lineterminator="\n");writer.writerow(['index','face','band','band_sample','foot_x','foot_y','foot_z','u','v','signed_offset','distance_to_source_face_edge'])
 for i,con in enumerate(e['contacts']):
  faceuv=uvold[oldtris[con['triangle']]]
  writer.writerow([i,f'R:P{con["triangle"]:02}',con['band'],con['sample'],*feet[i],*footuv[i],con['surface_offset_along_support_normal'],-float(signed_distance(footuv[i],faceuv)[0])])
# Scientific visualization, no generated replacement photographs.
fig,axs=plt.subplots(1,2,figsize=(15,6));colors=['#e5a300','#2878bf','#b846b2']
for (key,reg),col in zip(regions.items(),colors):
 hh=np.array(reg['contact_hull_uv']);ix=np.array([x['triangle']==int(key[-2:]) for x in e['contacts']]);axs[0].scatter(*footuv[ix].T,s=7,color=col,label=f'{key}: {reg["samples"]} samples');axs[0].plot(*np.vstack([hh,hh[0]]).T,color=col)
axs[0].plot(*np.vstack([hull,hull[0]]).T,'k--',label='All hardware polygons: conservative hull')
for t in oldtris:axs[0].plot(*np.vstack([uvold[t],uvold[t[0]]]).T,color='#777777',lw=.8)
axs[0].set(title='Separate footprint hulls and full hardware protection',xlabel='Support-plane u (relative)',ylabel='v (relative)');axs[0].axis('equal');axs[0].legend(fontsize=8)
ax=axs[1];ax.imshow(plt.imread(R/'artifacts/phase5b3-right-eye/red-front-render.png'))
for (key,reg),col in zip(regions.items(),colors):
 ix=np.array([x['triangle']==int(key[-2:]) for x in e['contacts']]);ax.scatter(*project(feet[ix]).T,s=7,color=col,label=key)
ax.set(xlim=(570,990),ylim=(920,470),title='Native red-front camera: actual footprint locations');ax.legend();fig.tight_layout();fig.savefig(O/'contact-regions.png',dpi=150);plt.close(fig)
show=[candidates[i] for i in [0,1,2,3,5,6,11]]
fig,axs=plt.subplots(len(show),3,figsize=(15,4*len(show)))
for row,cc in enumerate(show):
 for col,view in enumerate(['front','right','oblique-right']):
  ax=axs[row,col];xy=project(cc['after'],view);disp=cc['displacement'];tr=cc['triangles'];pc=PolyCollection(xy[tr],array=disp[tr].mean(1),cmap='viridis',edgecolors='#666666',linewidths=.15,clim=(0,.45));ax.add_collection(pc)
  for part in ['CentralArmor','LeftWedgeArmor']:
   pv=np.array([x['xyz'] for x in a['parts'][part]['vertices']]);pp=project(pv,view);ax.add_collection(PolyCollection(pp[np.array(a['parts'][part]['triangles'])],facecolors='none',edgecolors='#999999',linewidths=.5))
  for name in ['EyeR_OuterRing','EyeR_AnnularSupport']:
   fv=np.array(proof[name]['vertices']);pr=project(fv,view);ax.scatter(pr[:,0],pr[:,1],s=.15,color='#00bfcf')
  ax.set(xlim=(0,960),ylim=(960,0),title=f'{cc["name"]} / {view}');ax.set_aspect('equal')
fig.suptitle('X-ray numerical projections ONLY | grey fixed central/left wireframe | cyan frozen hardware | color = displacement',y=.997);fig.tight_layout();fig.savefig(O/'candidate-three-views.png',dpi=130);plt.close(fig)
fig,axs=plt.subplots(1,2,figsize=(15,6))
for cc in candidates:
 axs[0].plot(cc['scan_y'],cc['envelope_x']-cc['target_x'],label=cc['name']);axs[1].plot(cc['scan_y'],cc['envelope_x'],label=cc['name'])
axs[0].axhspan(-7.78,7.78,color='grey',alpha=.2,label='STEP1B reading interval (not tolerance)');axs[0].set(title='ACTUAL outer contour vs target',xlabel='Native pixel y',ylabel='x error (px)');axs[0].legend(fontsize=7)
for panel,col in [('source','black'),('trial','red')]:
 qs=np.array(obs['native_polylines'][panel]);axs[1].plot(qs[:,1],qs[:,0],'o--',color=col,label=panel+' manual white samples')
axs[1].set(title='Independent SOURCE and TRIAL criteria',xlabel='Native pixel y',ylabel='Rightmost projected x');axs[1].legend(fontsize=7);fig.tight_layout();fig.savefig(O/'white-line-fit.png',dpi=150);plt.close(fig)
fig,axs=plt.subplots(1,3,figsize=(16,6))
for ax,cc in zip(axs,[candidates[1],candidates[6],candidates[11]]):
 xy=project(cc['after']);tr=cc['triangles'];pc=PolyCollection(xy[tr],array=cc['displacement'][tr].mean(1),cmap='viridis',edgecolors='#444444',linewidths=.22);ax.add_collection(pc)
 q=np.array(obs['native_polylines'][cc['panel'].removesuffix('_full')]);ax.plot(q[:,0],q[:,1],'o--',color='red',lw=1.4,label='STEP1B manual white samples')
 ax.plot(cc['envelope_x'],cc['scan_y'],color='orange',lw=2,label='Measured actual outer contour')
 for key in ['EyeR_OuterRing','EyeR_AnnularSupport']:
  pr=project(np.array(proof[key]['vertices']));ax.scatter(pr[:,0],pr[:,1],s=.25,color='cyan')
 ax.set(xlim=(650,980),ylim=(920,470),title=cc['name']+' / red-front X-ray');ax.set_aspect('equal');ax.legend(fontsize=7)
fig.suptitle('Numerical right-armor surface and its contour; no edited formal mesh, no replacement photo')
fig.tight_layout();fig.savefig(O/'white-line-surface-comparison.png',dpi=150);plt.close(fig)
fig,ax=plt.subplots(figsize=(12,5))
for cc in candidates:
 ax.plot(cc['raw_y'],cc['raw_error'],label=cc['name'])
ax.axhspan(-7.78,7.78,color='grey',alpha=.2,label='STEP1B reading interval, not acceptance tolerance')
ax.set(title='Actual outer contour vs RAW manual polyline: all 6 samples and intervals',xlabel='Native source y',ylabel='Horizontal error (px)');ax.legend(fontsize=7,ncol=3);fig.tight_layout();fig.savefig(O/'raw-white-line-error.png',dpi=150);plt.close(fig)
# Frozen geometry unchanged and entire baseline preserved, including all STEP1B files.
files=subprocess.check_output(['git','ls-tree','-r','--name-only',BASE],cwd=R,text=True).splitlines();protected={}
for name in files:
 b=subprocess.check_output(['git','show',f'{BASE}:{name}'],cwd=R);h=sha(R/name);assert hashlib.sha256(b).hexdigest()==h,name;protected[name]=h
(O/'protected-baseline.json').write_text(json.dumps(protected,indent=2)+'\n')
validation={'baseline':BASE,'all_baseline_files_unchanged':len(files),'includes_original_451_and_step1b':True,'blender_run':False,'formal_mesh_edit_or_save':False,'numeric_models_only':True,'all_768_contacts_evaluated_per_candidate':True,'whole_hardware_continuous_uv_hull_used':True,'old_anchors_and_right_boundary_fixed':True,'central_and_left_bytes_unchanged':True,'step2_started':False,'attachment_original_remeasured':False,'candidate_count':len(candidates),'new_central_left_intersection_pairs_all_candidates':0,'maximum_contact_clearance_change_all_candidates':max(b['max_clearance_change'] for cc in candidates for b in cc['summary']['contact_bands'].values()),'continuous_hardware_separation_assertions_pass':True,'review_required':True,'files_sha256':{p.name:sha(p) for p in O.iterdir() if p.is_file() and p.name!='validation.json'}}
if (R/'docs/phase5b3a-step1c-review.md').exists():validation['review_sha256']=sha(R/'docs/phase5b3a-step1c-review.md')
(O/'validation.json').write_text(json.dumps(validation,indent=2)+'\n')
for cc in candidates:
 s=cc['summary'];print(cc['name'],json.dumps({k:s[k] for k in ['changed_numeric_vertices','maximum_displacement','max_modified_edge_dihedral_deg','actual_contour_max_abs_error_native_px_100_scanlines','continuous_hardware_clearance_projection_lower_bound']}),flush=True)
print('Protected',len(files),'baseline files; STOP STEP1C')

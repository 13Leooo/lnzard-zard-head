"""Shared saved-mesh contact audit; retains the proven C-fit continuous-area checks."""
import math
import bpy
from mathutils.bvhtree import BVHTree
from right_eye_fit_geometry import area,clip,bbox,overlaps,cross,sub
EPS=3e-6
ARMOR=['CentralArmor','RightWedgeArmor','LeftWedgeArmor']

def audit_side(HW,build,n,u,v):
    """Measure one eye against actual armor; build uses the side's reflected frame."""
    s=bpy.context.scene
    def uv(p):return (float(p.dot(u)),float(p.dot(v)))
    def dot(a,b):return sum(x*y for x,y in zip(a,b))
    def minus(a,b):return [x-y for x,y in zip(a,b)]
    def vcross(a,b):return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
    def plane(points):
     p,a,b=points;nn=vcross(minus(a,p),minus(b,p));den=dot(nn,n)
     assert abs(den)>1e-15
     return (-dot(nn,u)/den,-dot(nn,v)/den,dot(nn,p)/den)
    def h(coeff,p):return coeff[0]*p[0]+coeff[1]*p[1]+coeff[2]
    def mesh_triangles(name,region=None):
     o=bpy.context.scene.objects[name];o.data.calc_loop_triangles();result=[]
     for tri in o.data.loop_triangles:
      reg=build['parts'][name]['regions'][tri.polygon_index] if name in HW else 'armor'
      if region is not None and reg!=region:continue
      pts=[o.matrix_world@o.data.vertices[i].co for i in tri.vertices]
      result.append({'points':pts,'uv':[uv(p) for p in pts],'polygon':tri.polygon_index,'region':reg})
     return result

    def tree(triangles):
     vs=[];fs=[]
     for t in triangles:
      fs.append([len(vs),len(vs)+1,len(vs)+2]);vs+=t['points']
     return BVHTree.FromPolygons(vs,fs,all_triangles=True)
    def samples(triangles):
     for t in triangles:
      a,b,c=t['points']
      yield from [a,b,c,(a+b)/2,(b+c)/2,(c+a)/2,(a+b+c)/3]
    def ray_metrics(points,surface):
     gaps=[];missing=0
     for q in points:
      hit,no,idx,d=surface.ray_cast(q+n*3,-n,6)
      if hit is None:missing+=1
      else:gaps.append(d-3)
     return {'sample_count':len(gaps)+missing,'missing_rays':missing,'min_signed_gap':min(gaps) if gaps else None,'max_signed_gap':max(gaps) if gaps else None,'over_penetration_epsilon':sum(x<-EPS for x in gaps),'over_positive_gap_epsilon':sum(x>EPS for x in gaps)}

    armor_tris=[]
    for name in ARMOR:armor_tris+=mesh_triangles(name)
    armor=tree(armor_tris);alltris={name:mesh_triangles(name) for name in HW};hardware_trees={name:tree(ts) for name,ts in alltris.items()}
    report={'epsilon_relative_units':EPS,'parts':{},'contact':{}}
    patches={p['index']:p for p in build['armor_patches']}
    # Continuous certificate: every non-wall polygon stays in ONE armor triangle
    # in UV; affine height error on a triangle is bounded by its vertex extrema.
    for name in HW:
     o=s.objects[name];o.data.calc_loop_triangles();edges={};minimum_area=float('inf');volume=0;plane_error=0;outside=0
     assert len(o['control_ids'])==len(o.data.vertices) and len(set(o['control_ids']))==len(o.data.vertices)
     half=len(o.data.vertices)//2;thickness=build['parts'][name]['top_offset']-build['parts'][name]['base_offset']
     column_error=max(((o.data.vertices[i].co-o.data.vertices[i+half].co)-n*thickness).length for i in range(half))
     assert column_error<EPS
     for t in o.data.loop_triangles:
      pts=[list(o.matrix_world@o.data.vertices[i].co) for i in t.vertices]
      nn=vcross(minus(pts[1],pts[0]),minus(pts[2],pts[0]));ar=math.sqrt(dot(nn,nn))*.5;minimum_area=min(minimum_area,ar)
      assert ar>1e-14,(name,'degenerate triangle',ar)
      volume+=dot(pts[0],vcross(pts[1],pts[2]))/6
     for poly in o.data.polygons:
      ids=list(poly.vertices)
      for i,j in zip(ids,ids[1:]+ids[:1]):edges.setdefault(tuple(sorted((i,j))),[]).append((i,j))
      region=build['parts'][name]['regions'][poly.index]
      if region=='wall':continue
      owner=build['parts'][name]['owner_armor_triangle'][poly.index];patch=patches[owner];offset=build['parts'][name][region+'_offset']
      polygon=patch['uv'];polygon=polygon if area(polygon)>0 else list(reversed(polygon))
      for i in ids:
       q=o.matrix_world@o.data.vertices[i].co;xy=uv(q);expected=h(patch['height_coeff'],xy)+offset
       plane_error=max(plane_error,abs(q.dot(n)-expected))
       for a,b in zip(polygon,polygon[1:]+polygon[:1]):
        edge=sub(b,a)
        if cross(edge,sub(xy,a)) < -EPS*math.hypot(*edge):outside+=1
     assert all(len(es)==2 and es[0]==tuple(reversed(es[1])) for es in edges.values()),name
     assert len(o.data.vertices)-len(edges)+len(o.data.polygons)==0
     assert volume>0 and plane_error<EPS and outside==0,(name,plane_error,outside)
     measured=ray_metrics(samples(alltris[name]),armor)
     assert measured['missing_rays']==0 and measured['over_penetration_epsilon']==0,(name,measured)
     pairs=armor.overlap(hardware_trees[name]);by_region={}
     for i,j in pairs:
      reg=alltris[name][j]['region'];by_region[reg]=by_region.get(reg,0)+1
     report['parts'][name]={'vertices':len(o.data.vertices),'polygons':len(o.data.polygons),'triangles':len(o.data.loop_triangles),'boundary_or_nonmanifold_edges':0,'Euler':0,'signed_volume':volume,'minimum_triangle_area':minimum_area,'control_ids_unique_and_complete':True,'paired_column_offset_error':column_error,'normal_thickness':thickness,'continuous_affine_height_error_bound':plane_error,'UV_vertices_outside_owner_patch':outside,'armor_ray_metrics':measured,'raw_armor_triangle_contacts_or_intersections':len(pairs),'raw_pairs_by_hardware_region':by_region}
    # Ray samples specifically on the two mating faces.
    ring_base=mesh_triangles(HW[0],'base');support_top=mesh_triangles(HW[1],'top');support_base=mesh_triangles(HW[1],'base')
    seat=ray_metrics(samples(support_base),armor)
    mate=ray_metrics(samples(ring_base),tree(support_top))
    assert seat['missing_rays']==mate['missing_rays']==0
    assert max(abs(seat[k]) for k in ['min_signed_gap','max_signed_gap'])<EPS
    assert max(abs(mate[k]) for k in ['min_signed_gap','max_signed_gap'])<EPS
    report['contact']['support_base_to_armor']=seat;report['contact']['ring_base_to_support_top']=mate
    # Entire mating area, not just contact points: triangle overlap coverage and
    # exact affine gap extrema at each overlap-polygon corner in actual saved mesh.
    prepared=[]
    for t in support_top:
     polygon=t['uv'];polygon=polygon if area(polygon)>0 else list(reversed(polygon))
     prepared.append((polygon,bbox(polygon),plane(t['points'])))
    ring_area=0;covered=0;min_gap=float('inf');max_gap=-float('inf');max_coverage_error=0;overlap_cells=0
    for t in ring_base:
     polygon=t['uv'];polygon=polygon if area(polygon)>0 else list(reversed(polygon));bounds=bbox(polygon);ar=abs(area(polygon));coeff=plane(t['points']);total=0
     for other,bb,c in prepared:
      if not overlaps(bounds,bb):continue
      cut=clip(polygon,other)
      if len(cut)<3 or abs(area(cut))<1e-14:continue
      total+=abs(area(cut));overlap_cells+=1
      for xy in cut:
       gap=h(coeff,xy)-h(c,xy);min_gap=min(min_gap,gap);max_gap=max(max_gap,gap)
     err=abs(total-ar);max_coverage_error=max(max_coverage_error,err)
     assert err<2e-8,(ar,total,'uncovered ring base')
     ring_area+=ar;covered+=total
    assert max(abs(min_gap),abs(max_gap))<EPS,(min_gap,max_gap)
    assert abs(covered-ring_area)<1e-7
    report['contact']['continuous_ring_support']={'projected_ring_base_area':ring_area,'covered_area':covered,'coverage_fraction':covered/ring_area,'overlap_cells':overlap_cells,'max_triangle_area_coverage_error':max_coverage_error,'continuous_signed_gap_min':min_gap,'continuous_signed_gap_max':max_gap,'method':'actual saved loop triangles; convex overlap coverage; affine plane-gap extrema at all intersection vertices'}
    # Raw mating triangle intersections contain intentional co-planar contact.
    pairs=hardware_trees[HW[0]].overlap(hardware_trees[HW[1]]);classes={}
    for i,j in pairs:
     label=alltris[HW[0]][i]['region']+'/'+alltris[HW[1]][j]['region'];classes[label]=classes.get(label,0)+1
    report['contact']['raw_ring_support_surface_contact_pairs']=len(pairs);report['contact']['raw_ring_support_pairs_by_region']=classes

    return report

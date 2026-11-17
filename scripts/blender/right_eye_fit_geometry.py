"""Small convex polygon operations for conforming hardware, in support-normal UV."""
import math

def cross(a,b):return a[0]*b[1]-a[1]*b[0]
def sub(a,b):return (a[0]-b[0],a[1]-b[1])
def area(p):return sum(cross(a,b) for a,b in zip(p,p[1:]+p[:1]))*.5

def clean(poly,eps=1e-10):
 out=[]
 for p in poly:
  p=(float(p[0]),float(p[1]))
  if not out or math.dist(p,out[-1])>eps:out.append(p)
 if len(out)>1 and math.dist(out[0],out[-1])<=eps:out.pop()
 return out

def clip(poly,clipper):
 """Sutherland-Hodgman: both polygons convex; clipper CCW."""
 out=list(poly)
 if area(clipper)<0:clipper=list(reversed(clipper))
 for a,b in zip(clipper,clipper[1:]+clipper[:1]):
  inp=out;out=[]
  if not inp:break
  edge=sub(b,a)
  for p,q in zip(inp,inp[1:]+inp[:1]):
   dp=cross(edge,sub(p,a));dq=cross(edge,sub(q,a))
   pin=dp>=-1e-12;qin=dq>=-1e-12
   if pin:out.append(p)
   if pin != qin:
    t=dp/(dp-dq);out.append((p[0]+t*(q[0]-p[0]),p[1]+t*(q[1]-p[1])))
  out=clean(out)
 return clean(out)

def bbox(p):return (min(x for x,y in p),min(y for x,y in p),max(x for x,y in p),max(y for x,y in p))
def overlaps(a,b):return not(a[2]<b[0]-1e-9 or b[2]<a[0]-1e-9 or a[3]<b[1]-1e-9 or b[3]<a[1]-1e-9)

def conform_cells(cells,patches):
 """Intersect the original annulus cells with the immutable armor tessellation."""
 uv=[];lookup={};faces=[];owners=[];coverage=[]
 def vertex(p):
  key=(round(p[0],7),round(p[1],7))
  if key not in lookup:lookup[key]=len(uv);uv.append(p)
  return lookup[key]
 for cell in cells:
  if area(cell)<0:cell=list(reversed(cell))
  original=abs(area(cell));covered=0
  for patch in patches:
   if not overlaps(bbox(cell),bbox(patch['uv'])):continue
   polygon=clip(cell,patch['uv'])
   if len(polygon)<3 or abs(area(polygon))<1e-13:continue
   if area(polygon)<0:polygon.reverse()
   face=[vertex(v) for v in polygon]
   face=list(dict.fromkeys(face))
   if len(face)<3:continue
   faces.append(face);owners.append(patch['index']);covered+=abs(area(polygon))
  coverage.append(abs(covered-original))
  assert abs(covered-original)<2e-9,(original,covered,'cell not covered exactly once')
 # Insert every shared collinear vertex, eliminating T junctions after clipping.
 fixed=[]
 for f in faces:
  out=[]
  for a,b in zip(f,f[1:]+f[:1]):
   p,q=uv[a],uv[b];dx=q[0]-p[0];dy=q[1]-p[1];l2=dx*dx+dy*dy
   assert l2>1e-16
   cuts=[(0,a)]
   for j,r in enumerate(uv):
    if j in (a,b):continue
    if r[0]<min(p[0],q[0])-2e-7 or r[0]>max(p[0],q[0])+2e-7 or r[1]<min(p[1],q[1])-2e-7 or r[1]>max(p[1],q[1])+2e-7:continue
    t=((r[0]-p[0])*dx+(r[1]-p[1])*dy)/l2
    if 1e-7<t<1-1e-7 and abs(cross((dx,dy),sub(r,p)))/math.sqrt(l2)<2e-7:cuts.append((t,j))
   out.extend(j for t,j in sorted(cuts))
  fixed.append(list(dict.fromkeys(out)))
 edges={}
 for f in fixed:
  for a,b in zip(f,f[1:]+f[:1]):edges.setdefault(tuple(sorted((a,b))),[]).append((a,b))
 assert all(len(es)<=2 for es in edges.values()),'overlapping patches'
 assert all(es[0]==tuple(reversed(es[1])) for es in edges.values() if len(es)==2),'incoherent winding'
 boundary=[es[0] for es in edges.values() if len(es)==1]
 degree={}
 for a,b in boundary:
  degree[a]=degree.get(a,0)+1;degree[b]=degree.get(b,0)+1
 assert all(v==2 for v in degree.values()),'nonconforming boundary'
 assert len(uv)-len(edges)+len(fixed)==0,'expected annular surface'
 return {'uv':uv,'faces':fixed,'owners':owners,'boundary':boundary,'max_cell_area_error':max(coverage)}

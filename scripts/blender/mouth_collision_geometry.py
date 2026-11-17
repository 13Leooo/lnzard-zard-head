"""Pure geometry checks shared by later mouth/chin prototypes; no scene mutations."""
import math
from right_eye_fit_geometry import clip,area
EPS=3e-6

def sub(a,b):return tuple(x-y for x,y in zip(a,b))

def add(a,b):return tuple(x+y for x,y in zip(a,b))

def mul(a,t):return tuple(x*t for x in a)

def dot(a,b):return sum(x*y for x,y in zip(a,b))

def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])

def length(v):return math.sqrt(dot(v,v))

def dist(a,b):return length(sub(a,b))

def tri_normal(t):return cross(sub(t[1],t[0]),sub(t[2],t[0]))

def point_segment(p,a,b):
 d=sub(b,a);t=max(0,min(1,dot(sub(p,a),d)/dot(d,d)));return dist(p,add(a,mul(d,t)))

def bbox(t):return [(min(p[k] for p in t),max(p[k] for p in t)) for k in range(3)]

def can_meet(a,b):return all(x[0]<=y[1]+EPS and y[0]<=x[1]+EPS for x,y in zip(bbox(a),bbox(b)))

def inside_triangle(p,t,n):
 return all(dot(cross(sub(b,a),sub(p,a)),n)>=-EPS*length(sub(b,a))*length(n) for a,b in zip(t,t[1:]+t[:1]))

def intersection(a,b):
 if not can_meet(a,b):return [],0
 na,nb=tri_normal(a),tri_normal(b);la,lb=length(na),length(nb);assert min(la,lb)>1e-12
 da=[dot(sub(p,b[0]),nb)/lb for p in a];db=[dot(sub(p,a[0]),na)/la for p in b]
 if min(da)>EPS or max(da)<-EPS or min(db)>EPS or max(db)<-EPS:return [],0
 if max(abs(x) for x in da+db)<=EPS:
  drop=max(range(3),key=lambda k:abs(na[k]));axes=[k for k in range(3) if k!=drop]
  project=lambda p:(p[axes[0]],p[axes[1]])
  pa=[project(p) for p in a];pb=[project(p) for p in b]
  if area(pa)<0:pa.reverse()
  if area(pb)<0:pb.reverse()
  polygon=clip(pa,pb);pts=[]
  for x,y in polygon:
   p=[0.,0.,0.];p[axes[0]]=x;p[axes[1]]=y;p[drop]=a[0][drop]-(na[axes[0]]*(x-a[0][axes[0]])+na[axes[1]]*(y-a[0][axes[1]]))/na[drop];pts.append(tuple(p))
  return pts,abs(area(polygon))*la/abs(na[drop]) if len(polygon)>=3 else 0
 points=[]
 for source,target,n,ln in [(a,b,nb,lb),(b,a,na,la)]:
  for p,q in zip(source,source[1:]+source[:1]):
   dp=dot(sub(p,target[0]),n)/ln;dq=dot(sub(q,target[0]),n)/ln
   if abs(dp)<=EPS and inside_triangle(p,target,n):points.append(p)
   if dp*dq<0:
    x=add(p,mul(sub(q,p),dp/(dp-dq)))
    if inside_triangle(x,target,n):points.append(x)
 unique=[]
 for p in points:
  if not any(dist(p,q)<1e-7 for q in unique):unique.append(p)
 return unique,0

def inside_volume(p,ts):
 angle=0
 for t in ts:
  a,b,c=[sub(q,p) for q in t];la,lb,lc=length(a),length(b),length(c)
  angle+=2*math.atan2(dot(a,cross(b,c)),la*lb*lc+dot(a,b)*lc+dot(b,c)*la+dot(c,a)*lb)
 return abs(angle)>2*math.pi

def cyclic(f):return min(tuple(f[i:]+f[:i]) for i in range(len(f)))

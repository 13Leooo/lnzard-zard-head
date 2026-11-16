"""Deterministic left-side prototypes; Blender scene construction mirrors the result."""
import json
import math
from pathlib import Path
from front_geometry import ROOT,load,xyz


def config():
    return json.loads((ROOT/'design/face-appearance.json').read_text())


def reflect(vertices,faces):
    return [(-x,y,z) for x,y,z in vertices],[tuple(reversed(f)) for f in faces]


def eye_point(t,ratio,depth):
    eye=load()['eyes'][0]
    a=math.radians(eye['rotation_degrees'])
    x=eye['radii'][0]*ratio*math.cos(t)
    y=eye['radii'][1]*ratio*math.sin(t)
    return xyz((eye['center'][0]+x*math.cos(a)-y*math.sin(a),
                eye['center'][1]+x*math.sin(a)+y*math.cos(a)),depth)


def annulus(outer,inner,front,back,start=0,end=2*math.pi,steps=96,closed=True):
    angles=[start+(end-start)*i/steps for i in range(steps if closed else steps+1)]
    n=len(angles)
    vertices=[eye_point(t,r,d) for r,d in [(outer,front),(inner,front),(outer,back),(inner,back)] for t in angles]
    faces=[]
    for i in range(n if closed else n-1):
        j=(i+1)%n
        faces.extend([(i,j,n+j,n+i),(2*n+i,3*n+i,3*n+j,2*n+j),
                      (i,2*n+i,2*n+j,j),(n+i,n+j,3*n+j,3*n+i)])
    if not closed:
        faces.extend([(0,n,3*n,2*n),(n-1,3*n-1,4*n-1,2*n-1)])
    return vertices,faces


def dish():
    cfg=config()['eye']
    front=[eye_point(2*math.pi*i/96,1,cfg['dish_depth']) for i in range(96)]
    back=[(x,y+.006,z) for x,y,z in front]
    return prism(front,back)


def prism(front,back):
    n=len(front)
    vertices=list(front)+list(back)
    faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
    return vertices,faces


def inset(points,ratio):
    center=[sum(p[i] for p in points)/len(points) for i in range(3)]
    return [tuple(c+(v-c)*ratio for v,c in zip(p,center)) for p in points]


def mouth_triangle():
    d=load()
    return [xyz(d['coordinates'][n],dep) for n,dep in [('jaw_left',.02),('mouth_center',.065),('v_tip',.09)]]


def mouth_inner():
    original=mouth_triangle()
    points=inset(original,config()['mouth']['mesh_inset_ratio'])
    # Keep the fixed central join on X=0; inset only the outer mouth borders.
    return [(0 if source[0]==0 else p[0],p[1],p[2]) for source,p in zip(original,points)]


def mouth_frame():
    data=load();c=config()['mouth']
    points=[xyz(data['coordinates'][n],dep) for n,dep in [('mouth_left',0),('mouth_center',.065),('v_tip',.09),('jaw_left',.02)]]
    inner=inset(points,c['frame_inset_ratio'])
    vertices=[];faces=[]
    # No decorative center seam: only the upper, V and short outer edges.
    for a,b in [(0,1),(2,3),(3,0)]:
        front=[(p[0],p[1]-c['frame_front_offset'],p[2]) for p in (points[a],points[b],inner[b],inner[a])]
        back=[(p[0],p[1]-c['frame_back_offset'],p[2]) for p in (points[a],points[b],inner[b],inner[a])]
        v,f=prism(front,back)
        offset=len(vertices);vertices+=v;faces += [tuple(offset+i for i in face) for face in f]
    return vertices,faces


def rod(a,b,radius):
    # Square rod in the triangular mouth plane, plus thickness along depth.
    dx,dz=b[0]-a[0],b[2]-a[2]
    length=math.hypot(dx,dz)
    normal=(-dz/length*radius,0,dx/length*radius)
    front=[(p[0]+s*normal[0],p[1]-radius,p[2]+s*normal[2]) for p,s in [(a,1),(b,1),(b,-1),(a,-1)]]
    back=[(x,y+2*radius,z) for x,y,z in front]
    return prism(front,back)


def mouth_lattice():
    c=config()['mouth']
    a,b,t=mouth_inner()
    vertices=[];faces=[]
    # Two barycentric families crossing into a diamond-like projected mesh.
    for i in range(1,c['grid_steps']):
        f=i/c['grid_steps']
        for p,q,r in [(a,b,t),(b,a,t)]:
            start=tuple(p[j]*(1-f)+q[j]*f for j in range(3))
            end=tuple(p[j]*(1-f)+r[j]*f for j in range(3))
            start=(start[0],start[1]-c['wire_offset'],start[2])
            end=(end[0],end[1]-c['wire_offset'],end[2])
            v,fs=rod(start,end,c['wire_radius'])
            offset=len(vertices);vertices+=v;faces += [tuple(offset+k for k in face) for face in fs]
    vertices=[(min(x,0),y,z) for x,y,z in vertices]
    return vertices,faces


def spike(index):
    data=load()['spikes'][index]
    c=config()['spikes']
    tip,a,b=data['polygon']
    center=[(a[i]+b[i])/2 for i in (0,1)]
    vertices=[xyz(tip,c['tip_depth']),xyz(a,c['front_base_depth']),xyz(b,c['front_base_depth']),
              xyz(center,c['rear_base_depth'])]
    return vertices,[(0,2,1),(0,1,3),(0,3,2),(1,2,3)]

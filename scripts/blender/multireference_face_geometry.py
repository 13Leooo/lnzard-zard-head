"""Uncalibrated depth hypotheses with fixed red-front X/Z design anchors."""
import json
import math
from front_geometry import ROOT, load, xyz

PANELS={
    'ForeheadUpper':['top_left','top_center','brow_center','brow_left'],
    'ForeheadLower':['brow_left','brow_center','cheek_center','cheek_left'],
    'Nose':['cheek_left','cheek_center','nose'],
    'Cheek':['top_left','brow_left','cheek_left','nose','mouth_center','mouth_left','temple_left'],
    'MouthSeam':['mouth_left','mouth_center','jaw_left'],
    'Jaw':['jaw_left','v_tip','chin_left','lower_left'],
}


def config():return json.loads((ROOT/'design/multireference-face.json').read_text())


def vertex(name):
    c=config();data=load()
    key=name.replace('_right','_left')
    return xyz(data['coordinates'][name],c['depths'][key])


def barycentric(point, triangle):
    (x,z)=point;(ax,az),(bx,bz),(cx,cz)=triangle
    denom=(bz-cz)*(ax-cx)+(cx-bx)*(az-cz)
    a=((bz-cz)*(x-cx)+(cx-bx)*(z-cz))/denom
    b=((cz-az)*(x-cx)+(ax-cx)*(z-cz))/denom
    return a,b,1-a-b


def mouth_delta(x,z):
    # One shared field moves frame, backing and lattice together, retaining their offsets.
    data=load();c=config()
    old={'mouth_left':0,'mouth_center':.065,'jaw_left':.02,'v_tip':.09}
    candidates=[]
    for names in [('mouth_left','mouth_center','jaw_left'),('jaw_left','mouth_center','v_tip')]:
        tri=[(xyz(data['coordinates'][n])[0],xyz(data['coordinates'][n])[2]) for n in names]
        weights=barycentric((-abs(x),z),tri)
        delta=sum(w*(c['depths'][n]-old[n]) for n,w in zip(names,weights))
        candidates.append((min(weights),delta))
    return max(candidates,key=lambda p:p[0])[1]


def inside_polygon(point, polygon):
    x,y=point;inside=False
    for a,b in zip(polygon,polygon[1:]+polygon[:1]):
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:
            inside=not inside
    return inside


def reflect(vertices,faces):
    return [(-x,y,z) for x,y,z in vertices],[tuple(reversed(f)) for f in faces]

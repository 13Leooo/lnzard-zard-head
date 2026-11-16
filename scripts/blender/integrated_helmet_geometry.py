"""Face-anchored rounded helmet trial; no new facial design or manufacturing joints."""
import json
import math
from front_geometry import ROOT,load,xyz


def config():
    return json.loads((ROOT/'design/integrated-helmet.json').read_text())


def anchors():
    c=config();data=load()
    result=[]
    for name in c['front_arch']:
        depth=.065 if name=='top_center' else (.02 if name.startswith('jaw_') else 0)
        if name!='top_center':depth+=c['face_skin_offset']
        result.append(xyz(data['coordinates'][name],depth))
    return result


def helmet():
    c=config()
    source=anchors()
    left=c['left_arch_angles_radians']
    angles=left+[math.pi-a for a in reversed(left[:-1])]
    steps=c['edge_subdivisions']
    front=[];theta=[]
    for i in range(len(source)-1):
        for j in range(steps):
            t=j/steps
            front.append(tuple(a*(1-t)+b*t for a,b in zip(source[i],source[i+1])))
            theta.append(angles[i]*(1-t)+angles[i+1]*t)
    front.append(source[-1]);theta.append(angles[-1])
    vertices=[]
    for y in c['section_y']:
        t=min(y/c['blend_end_y'],1)
        blend=t*t*(3-2*t)
        radius=math.sqrt(max(0,1-((y-c['dome_center_y'])/c['dome_radius_y'])**2))
        for p,angle in zip(front,theta):
            sin=math.sin(angle)
            target=(-c['dome_radius_x']*radius*math.cos(angle),
                    c['dome_center_z']+radius*(c['dome_top_radius_z'] if sin>=0 else c['dome_bottom_radius_z'])*sin)
            if y==0:
                vertices.append(p)
            else:
                vertices.append(((1-blend)*p[0]+blend*target[0],
                                 y+(1-blend)*p[1],
                                 (1-blend)*p[2]+blend*target[1]))
    # Explicit reflected coordinates remove trig-roundoff and guarantee exact X=0 symmetry.
    n=len(front)
    for row in range(len(c['section_y'])):
        offset=row*n
        vertices[offset+n//2]=(0,vertices[offset+n//2][1],vertices[offset+n//2][2])
        for j in range(n//2):
            x,y,z=vertices[offset+j]
            vertices[offset+n-1-j]=(-x,y,z)
    faces=[]
    for row in range(len(c['section_y'])-1):
        for j in range(n-1):
            a=row*n+j
            faces.append((a,a+1,a+1+n,a+n))
    pole=len(vertices)
    vertices.append((0,c['dome_center_y']+c['dome_radius_y'],c['dome_center_z']))
    for j in range(n-1):
        a=(len(c['section_y'])-1)*n+j
        faces.append((a,a+1,pole))
    # A narrow return joins the existing 0.004-unit cheek skin offset to the
    # original forehead edge, without moving either source facial panel.
    for start,end in [(5*steps,6*steps),(6*steps,7*steps)]:
        a,b=front[start],front[end]
        old_a=(a[0],0 if start!=6*steps else a[1],a[2])
        old_b=(b[0],0 if end!=6*steps else b[1],b[2])
        old=[]
        for j in range(steps+1):
            t=j/steps
            point=tuple(v*(1-t)+w*t for v,w in zip(old_a,old_b))
            index=start+j
            if math.dist(point,vertices[index])<1e-10:old.append(index)
            else:
                old.append(len(vertices));vertices.append(point)
        for j in range(steps):
            ids=[start+j,start+j+1,old[j+1],old[j]]
            unique=list(dict.fromkeys(ids))
            if len(unique)>=3:faces.append(tuple(unique))
    # Close the rear lower gap behind the provisional neck-opening lip.
    # The front underside remains open; the rear silhouette is a complete dome.
    gaps=[]
    gap_steps=c['rear_underside_arc_steps']
    for row,y in enumerate(c['section_y']):
        if y<c['rear_underside_start_y']:continue
        radius=math.sqrt(max(0,1-((y-c['dome_center_y'])/c['dome_radius_y'])**2))
        ids=[row*n+n-1]
        for j in range(1,gap_steps):
            angle=angles[-1]+(angles[0]+2*math.pi-angles[-1])*j/gap_steps
            ids.append(len(vertices))
            vertices.append((-c['dome_radius_x']*radius*math.cos(angle),y,
                             c['dome_center_z']+radius*c['dome_bottom_radius_z']*math.sin(angle)))
        ids.append(row*n)
        for j in range(gap_steps//2):
            x,py,z=vertices[ids[j]]
            vertices[ids[-1-j]]=(-x,py,z)
        i=ids[gap_steps//2]
        vertices[i]=(0,vertices[i][1],vertices[i][2])
        gaps.append(ids)
    for a,b in zip(gaps,gaps[1:]):
        for j in range(gap_steps):faces.append((a[j],a[j+1],b[j+1],b[j]))
    for a,b in zip(gaps[-1],gaps[-1][1:]):faces.append((a,b,pole))
    return vertices,faces,n

"""Swept front shell with region-specific sections and an exact existing rear mesh join."""
import json
from front_geometry import ROOT


def config():return json.loads((ROOT/'design/side-oblique-geometry.json').read_text())


def mirror_row(left):return list(left)+[(-x,y,z) for x,y,z in reversed(left[:-1])]


def subdivide(points,steps=4):
    return [tuple(a*(1-j/steps)+b*(j/steps) for a,b in zip(p,q)) for p,q in zip(points,points[1:]) for j in range(steps)]+[tuple(points[-1])]


def pchip(values,span,t,end_tangent=None):
    slopes=[b-a for a,b in zip(values,values[1:])]
    tangent=[slopes[0]]+[0 if a*b<=0 else 2*a*b/(a+b) for a,b in zip(slopes,slopes[1:])]+[slopes[-1]]
    if end_tangent is not None:tangent[-1]=end_tangent
    a,b=values[span:span+2]
    return (2*t**3-3*t*t+1)*a+(t**3-2*t*t+t)*tangent[span]+(-2*t**3+3*t*t)*b+(t**3-t*t)*tangent[span+1]


def swept_shell(old_vertices,old_faces,front):
    c=config();n=len(front);threshold=c['rear_join_y']
    rear_ids=[i for i,p in enumerate(old_vertices) if p[1]>=threshold-1e-7]
    assert rear_ids[:n]==list(range(6*n,7*n)), 'Unexpected baseline join ring'
    join=[old_vertices[i] for i in rear_ids[:n]]
    stations=[list(front)]
    for left in c['left_control_stations']:
        stations.append(subdivide(mirror_row(left),c['arch_subdivisions']))
    stations.append(join)
    next_ring=[old_vertices[i+n] for i in rear_ids[:n]]
    end_tangents=[tuple((b[k]-a[k])/(b[1]-a[1])*(a[1]-stations[-2][j][1]) for k in range(3)) for j,(a,b) in enumerate(zip(join,next_ring))]
    steps=c['samples_per_span'];vertices=[]
    for span in range(len(stations)-1):
        for sample in range(steps):
            t=sample/steps
            row=[tuple(pchip([s[j][k] for s in stations],span,t,end_tangents[j][k]) for k in range(3)) for j in range(n)]
            for j in range(n//2):row[-1-j]=(-row[j][0],row[j][1],row[j][2])
            row[n//2]=(0,row[n//2][1],row[n//2][2])
            vertices.extend(row)
    rear_map={old:len(vertices)+j for j,old in enumerate(rear_ids)}
    vertices.extend(old_vertices[i] for i in rear_ids)
    faces=[];groups=[];front_rows=(len(stations)-1)*steps
    for row in range(front_rows):
        for j in range(n-1):
            a=row*n+j;b=a+n
            # Mirrored diagonals on nonplanar quadrilaterals.
            if j<n//2:tris=[(a,a+1,b+1),(a,b+1,b)]
            else:tris=[(a,a+1,b),(a+1,b+1,b)]
            faces.extend(tris);groups.extend([min(j,n-2-j)//c['arch_subdivisions']]*2)
    retained=[]
    for f in old_faces:
        if all(i in rear_map for i in f):
            faces.append(tuple(rear_map[i] for i in f));groups.append(-1);retained.append(tuple(f))
    return vertices,faces,{'rear_vertex_map':rear_map,'preserved_rear_faces':retained,'front_rows':front_rows,'ring_points':n,'face_groups':groups}

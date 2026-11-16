"""Bounded front-band fairing; protected rim and rear vertices are fixed."""
import math


def fair_front_band(vertices, ring_points, rows=(1, 2, 3), weight=.25, limit=.001):
    result = list(map(tuple, vertices))
    n = ring_points
    for row in rows:
        # Work on one half, then reflect explicitly. Keep lower opening edges fixed.
        for j in range(1, n // 2 + 1):
            i = row * n + j
            p = vertices[i]
            neighbors = [vertices[i-1], vertices[i+1], vertices[i-n], vertices[i+n]]
            delta = [weight * (sum(q[k] for q in neighbors)/4-p[k]) for k in range(3)]
            length = math.sqrt(sum(d*d for d in delta))
            factor = min(1, limit/length) if length else 1
            q = tuple(p[k]+delta[k]*factor for k in range(3))
            if j == n//2:
                q = (0., q[1], q[2])
            result[i] = q
            result[row*n+n-1-j] = (-q[0], q[1], q[2])
    return result


def mirrored_triangles(vertices, faces):
    """Use reflected diagonals on opposite halves of nonplanar shell quads."""
    key=lambda p:tuple(round(v,7) for v in p)
    lookup={key(p):i for i,p in enumerate(vertices)}
    reflect=[lookup[key((-p[0],p[1],p[2]))] for p in vertices]
    result=[]
    for face in faces:
        center=sum(vertices[i][0] for i in face)/len(face)
        if center>1e-10:
            continue
        if abs(center)<=1e-10:
            raise ValueError('A face spans the symmetry plane; split explicitly first')
        for j in range(1,len(face)-1):
            tri=(face[0],face[j],face[j+1])
            result.append(tri)
            result.append(tuple(reflect[i] for i in reversed(tri)))
    return result

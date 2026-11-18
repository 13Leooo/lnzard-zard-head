"""Fit the 02 dome to the rear-view redline while preserving its interior."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_inner_helmet_shell_01 import RADII, RINGS, SIDES, tree
from build_mouth_jaw_04 import points, triangles
from build_rear_shell_study_01 import material_state
from build_three_layer_helmet_02 import C, DOME, NORMALIZE, RING, nominal_tree, topology
from verify_approved_mouth_jaw import ROOT, sha, verify

OUT = ROOT/'artifacts/three-layer-helmet-03'
PREV = ROOT/'artifacts/three-layer-helmet-02'
SOURCE = PREV/'zard-three-layer-helmet-02.blend'
TARGET = OUT/'zard-three-layer-helmet-03.blend'
GEOMETRY = ROOT/'outputs/three-layer-helmet-03-geometry.json'
OUTER_COUNT = RINGS*SIDES+1


def smooth(low, high, x):
    t = min(1., max(0., (x-low)/(high-low)))
    return t*t*(3-2*t)


def deform(dome):
    for vertex in dome.data.vertices[SIDES:OUTER_COUNT]:
        x,y,z = vertex.co
        # Expand the upper/side shoulder across XZ, fading to the untouched
        # mouth-side lip and rear. No Y movement extends behind the 02 dome.
        support = smooth(-.42,.16,z) * smooth(-.27,.45,y) * (1-smooth(1.32,2.05,y))
        x += x * .23 * support * (1-smooth(.84,1.14,z))
        z += .115 * support * smooth(.04,.69,z) * (1-smooth(.94,1.17,z))
        vertex.co = (x,y,z)
    dome.data.update()


def state(obj):
    return (points(obj), [list(p.vertices) for p in obj.data.polygons],
            [list(row) for row in obj.matrix_world], [m.name for m in obj.data.materials])


def normalized_entry(meshes):
    inner = {n:nominal_tree(meshes[n]) for n in (DOME,RING)}
    steps = 245
    span = 3.42/RADII[2]
    seated = {n:t.find_nearest(Vector((0,0,0)))[3] for n,t in inner.items()}
    bound = {n:min(t.find_nearest(Vector((0,0,-span*(1-i/steps))))[3]
                    for i in range(steps+1))-span/(2*steps) for n,t in inner.items()}
    assert min(bound.values())>1
    return {'seated_radius':seated,'continuous_entry_lower_bound':bound,
            'poses':[list(C+Vector((0,0,-3.42))),list(C)]}


def y_bounds(tri):
    return min(v[1] for v in tri),max(v[1] for v in tri)


def det(u, v):
    return u[0]*v[1]-u[1]*v[0]


def minus(u,v):
    return u[0]-v[0],u[1]-v[1]


def crosses(a,b,c,d):
    u,v = minus(b,a),minus(d,c)
    div = det(u,v)
    if abs(div)<1e-12:
        return None
    q=minus(c,a)
    t,s=det(q,v)/div,det(q,u)/div
    if -1e-8<=t<=1+1e-8 and -1e-8<=s<=1+1e-8:
        return t,s
    return None


def projected(tri):
    return [(p[0],p[2]) for p in tri]


def interpolate_y(tri, flat, point):
    u,v=minus(flat[1],flat[0]),minus(flat[2],flat[0])
    div=det(u,v)
    if abs(div)<1e-12:
        return None
    q=minus(point,flat[0])
    t,s=det(q,v)/div,det(u,q)/div
    if min(t,s)>=-1e-8 and t+s<=1+1e-8:
        return tri[0][1]+t*(tri[1][1]-tri[0][1])+s*(tri[2][1]-tri[0][1])
    return None


def projected_gap(a,b,af,bf):
    # On the intersection polygon the Y difference is affine. Its minimum
    # is attained at a contained vertex or crossing of projected edges.
    gaps=[]
    for p,q in zip(a,af):
        hit=interpolate_y(b,bf,q)
        if hit is not None:
            gaps.append(p[1]-hit)
    for p,q in zip(b,bf):
        hit=interpolate_y(a,af,q)
        if hit is not None:
            gaps.append(hit-p[1])
    for i in range(3):
        for j in range(3):
            x,y=(i+1)%3,(j+1)%3
            crossing=crosses(af[i],af[x],bf[j],bf[y])
            if crossing is not None:
                u,v=crossing
                pa=a[i][1]+u*(a[x][1]-a[i][1])
                pb=b[j][1]+v*(b[y][1]-b[j][1])
                gaps.append(pa-pb)
    def edge_heights(tri, flat, point):
        for i in range(3):
            j=(i+1)%3
            d=minus(flat[j],flat[i])
            offset=minus(point,flat[i])
            axis=0 if abs(d[0])>=abs(d[1]) else 1
            if abs(d[axis])<1e-12:
                if max(map(abs,offset))<1e-9:
                    yield tri[i][1]
                    yield tri[j][1]
            elif abs(det(d,offset))<1e-10:
                t=offset[axis]/d[axis]
                if -1e-8<=t<=1+1e-8:
                    yield tri[i][1]+t*(tri[j][1]-tri[i][1])

    # Include vertex-on-edge events even for collinear projected triangles.
    for p,q in zip(a,af):
        gaps.extend(p[1]-y for y in edge_heights(b,bf,q))
    for p,q in zip(b,bf):
        gaps.extend(y-p[1] for y in edge_heights(a,af,q))
    return min(gaps) if gaps else None


def axial_clearance(inner, armor):
    # Bin triangles by X/Z to bound all potential encounters along the Y sweep.
    size=.16
    def cells(flat):
        xs,zs=zip(*flat)
        x0,x1=[math.floor(v/size) for v in (min(xs),max(xs))]
        z0,z1=[math.floor(v/size) for v in (min(zs),max(zs))]
        return [(x,z) for x in range(x0,x1+1) for z in range(z0,z1+1)]
    bins={}
    for i,t in enumerate(inner):
        flat=projected(t)
        for cell in cells(flat):
            bins.setdefault(cell,{})[i]=(t,flat)
    results={}
    for name,ts in armor.items():
        best=math.inf
        for t in ts:
            flat=projected(t)
            candidates={}
            for cell in cells(flat):
                candidates.update(bins.get(cell,{}))
            for shell,sflat in candidates.values():
                # Y slab separation already proves this pair clears B.
                lower=y_bounds(shell)[0]-y_bounds(t)[1]
                if lower>min(best,.10):
                    continue
                gap=projected_gap(shell,t,sflat,flat)
                if gap is not None:
                    best=min(best,gap)
        results[name]=min(best,.10)
    return results


def docking(armor, inner):
    mins=axial_clearance(inner,armor)
    # All armor points at a shared XZ must remain in front of the two inner
    # layers at final placement. Every intermediate Y offset is more forward.
    assert min(mins.values())>.012, mins
    bvh=tree(inner)
    assert not any(bvh.overlap(tree(ts)) for ts in armor.values())
    guide_trees={n:nominal_tree(ts) for n,ts in armor.items()}
    samples=401
    span=4/RADII[1]
    guide=min(min(t.find_nearest(Vector((0,span*(1-i/(samples-1)),0)))[3]
                  for i in range(samples)) for t in guide_trees.values())-span/(2*(samples-1))
    assert guide>1
    return {'armor_y_offsets':[-4,0],'reverse_removal_y_offsets':[0,-4],
            'minimum_axial_clearance_by_part_capped_at_point10':mins,
            'continuous_seated_guide_lower_bound':guide,
            'nominal_mesh_intersections':0}


def landmarks(scene, old, new):
    old_tree,new_tree=tree(old),tree(new)
    out=[]
    for name, keys in [('CentralArmor',('F01','F02R','F02L','BandC')),
                       ('RightWedgeArmor',('TempleJ_R','F03R','BandR')),
                       ('LeftWedgeArmor',('TempleJ_L','F03L','BandL')),
                       ('ChinArmor04',('RR','RL'))]:
        obj=scene.objects[name]
        controls=dict(zip(obj['control_ids'],points(obj)))
        for key in keys:
            if key not in controls:
                continue
            p=Vector(controls[key])
            q,_,_,d=new_tree.find_nearest(p)
            out.append({'part':name,'control':key,'armor_xyz':list(p),'nearest_dome_xyz':list(q),
                        '02':old_tree.find_nearest(p)[3],'03':d})
    return out


def main():
    assert not OUT.exists()
    manifest=json.loads((PREV/'artifact-hashes.json').read_text())['sha256']
    assert sha(SOURCE)==manifest[SOURCE.name]
    before=verify(SOURCE)
    scene=bpy.context.scene
    dome,ring=scene.objects[DOME],scene.objects[RING]
    fixed=[o for o in scene.objects if o.type=='MESH' and
           o.name not in (DOME,RING,'HeadEnvelope_Provisional')]
    assert len(fixed)==10
    locked=material_state(fixed+[ring])
    ring_state=state(ring)
    guide_state=state(scene.objects['HeadEnvelope_Provisional'])
    original=points(dome)
    old=triangles(dome)
    deform(dome)
    new=points(dome)
    assert new[OUTER_COUNT:]==original[OUTER_COUNT:] and new[:SIDES]==original[:SIDES]
    assert max(v[1] for v in new)==max(v[1] for v in original)
    armor={o.name:triangles(o) for o in fixed}
    inner={o.name:triangles(o) for o in (dome,ring)}
    assert not tree(inner[DOME]).overlap(tree(inner[RING]))
    # Detect intersections between the unchanged inner wall and displaced outer
    # wall, excluding the separate neck rim that connects them.
    wall_tri_count=(RINGS-1)*SIDES*2+SIDES
    outer_wall=inner[DOME][:wall_tri_count]
    inner_wall=inner[DOME][wall_tri_count:2*wall_tri_count]
    assert not tree(outer_wall).overlap(tree(inner_wall))
    wall_tree=tree(inner[DOME])
    assert not any(i != j and not set(inner[DOME][i]) & set(inner[DOME][j])
                   for i,j in wall_tree.overlap(wall_tree))
    report={'dome_topology':topology(dome),'ring_topology':topology(ring),
            'inner_dome_vertices_and_neck_rim_identical':True,'ring_identical':True,
            'rear_y_max_unchanged':max(v[1] for v in new),
            'rear_view_dome_bounds':{label:{'width':2*max(v[0] for v in vs),
                                          'z_max':max(v[2] for v in vs)}
                                      for label,vs in [('02',original),('03',new)]},
            'nonadjacent_self_intersections':0,'dome_ring_surface_intersections':0,
            'armor_gap_landmarks':landmarks(scene,old,inner[DOME]),
            'head_entry':normalized_entry(inner),
            'B_docking':docking(armor,inner[DOME]+inner[RING]),
            'approved_materials_unchanged':True}
    scene.name='ThreeLayerHelmet03_REVIEW'
    OUT.mkdir()
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
    report['protection']=verify(TARGET)
    scene=bpy.context.scene
    assert before['approved_face_and_eye_parts']==report['protection']['approved_face_and_eye_parts']
    assert state(scene.objects[RING])==ring_state
    assert state(scene.objects['HeadEnvelope_Provisional'])==guide_state
    assert material_state([scene.objects[n] for n in locked])==locked
    assert points(scene.objects[DOME])==new
    assert sha(SOURCE)==manifest[SOURCE.name]
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    GEOMETRY.parent.mkdir(exist_ok=True)
    GEOMETRY.write_text(json.dumps({**armor,**inner,'Dome02_original':old})+'\n')


if __name__=='__main__':
    main()

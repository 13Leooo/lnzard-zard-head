"""Read-only fit comparison. Run with Blender 4.3.2 from the repository root."""
import importlib.util
import itertools
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
STEP1_PATH = HERE.parent/'zard-head-phase2-step1-fit'/'measure.py'
spec = importlib.util.spec_from_file_location('step1_measure', STEP1_PATH)
step1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step1)

SIZES = (560, 580, 590, 600)
IEM_RADII_MM = (10, 9, 11)
PATH_STYLES = ('vertical', 'rearward_pitch')
SOLID_EPS = 1e-5


def anatomy(scale, size):
    _, specs = step1.anatomy(scale, 170)
    _, (a,b, height) = specs['cranium']
    factor = size/600
    specs['cranium'] = ((0,0,5),(a*factor,b*factor,height))
    for name in ('nose','mouth','ear_R','ear_L'):
        (x,y,z),rad = specs[name]
        if name.startswith('ear'):
            x = math.copysign(a*factor+2,x)
        else:
            y += b*(1-factor)
        specs[name] = ((x,y,z),rad)
    return {n:(step1.CENTER+Vector(c)/scale,Vector(r)/scale) for n,(c,r) in specs.items()}, specs


def assign_bounds(meshes):
    return {n:step1.bounds(m['v']) for n,m in meshes.items()}


def ellipsoid_extent(radii, rotation):
    return [math.sqrt(sum((row[i]*radii[i])**2 for i in range(3))) for row in rotation]


def broadphase(box, center, extent):
    return all(a <= c+r+SOLID_EPS and b >= c-r-SOLID_EPS
               for a,b,c,r in zip(box['min'],box['max'],center,extent))


def solid_readings(meshes, center, radii, rotation):
    return {n:step1.solid_test(m,center,radii,rotation) for n,m in meshes.items()}


def collisions(meshes, bounds, center, radii, rotation):
    extent = ellipsoid_extent(radii,rotation)
    hits = {}
    for n,m in meshes.items():
        if broadphase(bounds[n],center,extent):
            result = step1.solid_test(m,center,radii,rotation)
            if result['rho'] < 1-SOLID_EPS:
                hits[n] = result
    return hits


def closest(rows):
    overlaps = [(n,r) for n,r in rows.items() if r['rho'] < 1-SOLID_EPS]
    if overlaps:
        return {'hits':sorted(overlaps,key=lambda v:v[1]['rho'])}
    lower = min(rows.items(),key=lambda v:v[1]['lower_BU'])
    upper = min(rows.items(),key=lambda v:v[1]['upper_BU'])
    return {'clearance_BU': [lower[1]['lower_BU'],upper[1]['upper_BU']],
            'bound_parts': [lower[0],upper[0]]}


def solid_ray(part, origin, direction):
    c,r=part
    local = Vector(tuple((a-b)/s for a,b,s in zip(origin,c,r)))
    d = Vector(tuple(v/s for v,s in zip(direction,r)))
    v = local.dot(d)
    disc = v*v-d.length_squared*(local.length_squared-1)
    if disc >= 0:
        t = [(-v+sign*math.sqrt(disc))/d.length_squared for sign in (-1,1)]
        positive = [x for x in t if x >= 0]
        return min(positive) if positive else None


def samples(points, step):
    result = [points[0]]
    for a,b in zip(points,points[1:]):
        count = max(1, math.ceil((b-a).length/step))
        result.extend(a.lerp(b,i/count) for i in range(1,count+1))
    return result


def ball_helmet(trees, point, radius):
    near = []
    for name,tree in trees.items():
        vertex,_,_,distance=tree.find_nearest(point)
        near.append((distance-radius,name,tuple(vertex)))
    return min(near)


def person_ball(parts, center, radius):
    # Evaluate a ball with sampled boundary points plus center, after bounding
    # by the smallest and largest ellipsoid radii in normalized coordinates.
    contacts = {}
    offsets = (Vector((0,0,0)),) + tuple(
        Vector(d).normalized()*radius for d in itertools.product((-1,0,1),repeat=3) if any(d))
    for name,(c,r) in parts.items():
        rho = lambda p: math.sqrt(sum(((a-b)/s)**2 for a,b,s in zip(p,c,r)))
        value = rho(center)
        if value > 1+radius/min(r):
            continue
        best = min(rho(center+offset) for offset in offsets)
        if best < 1-SOLID_EPS:
            contacts[name] = 'overlap'
        else:
            contacts[name] = 'uncertain'
    return contacts


def ball_route(points, radius_mm, scale, trees, anatomy=None):
    rows = []
    for point in samples(points,2/scale):
        gap,name,witness = ball_helmet(trees,point,radius_mm/scale)
        rows.append({'point_BU':tuple(point),'shell_margin_BU':gap,'part':name,'shell_point_BU':witness,
                     'anatomy':person_ball(anatomy,point,radius_mm/scale) if anatomy else {}})
    return {'radius_mm': radius_mm,'waypoints_BU': [tuple(p) for p in points],'samples':rows}


def paths(meshes, boxes, parts, buds):
    results = {}
    for style in PATH_STYLES:
        rows = []
        for i in range(121):
            t=i/120
            pose = step1.path_pose(t,style)
            hits = {h:found for h,part in parts.items()
                    if (found:=collisions(meshes,boxes,*step1.positioned(part,*pose)))}
            ear = {h:found for h,part in buds.items()
                   if (found:=collisions(meshes,boxes,*step1.positioned(part,*pose)))}
            rows.append({'t':t,'pose':pose,'body':hits,'with_IEM':ear})
        results[style] = rows
    return results


def ears(meshes, trees, parts, scale, identity):
    results, buds = {}, {}
    for side, sign in (('R',1),('L',-1)):
        name=f'ear_{side}'
        center, r=parts[name]
        outer=center.x+sign*r.x
        # IEM overlaps the external ear proxy at its seat by design.
        bud=Vector((outer-sign*4/scale,center.y-5/scale,center.z-3/scale))
        buds[side] = (bud,Vector(IEM_RADII_MM)/scale)
        a = lambda xyz: bud+Vector((sign*xyz[0],xyz[1],xyz[2]))/scale
        # Approach from below with two digits either side of the pinch point.
        finger_specs = {
            'straight': ((13,0,-170),(13,0,-82),(13,0,-30),(13,0,0)),
            'forward': ((18,-63,-170),(18,-52,-95),(20,-31,-48),(13,0,0)),
            'rearward': ((18,63,-170),(18,52,-95),(20,31,-48),(13,0,0)),
        }
        fingers = {}
        for route,points in finger_specs.items():
            fingers[route] = {label:ball_route([a((x,y+d,z)) for x,y,z in points],8,scale,trees,parts)
                              for label,d in (('finger_front',-9),('finger_rear',9))}
            # Reduced palm envelope stays 43 mm below the pinch point.
            fingers[route]['palm'] = ball_route([a((x+10,y,z-43)) for x,y,z in points],23,scale,trees,parts)
        cables = {}
        for label,offset in (('down',0),('forward',-52),('rearward',52)):
            cable_points = [a((7,-3,-9)),a((10,offset/2,-40)),a((15,offset,-94)),
                            a((18,offset,-160)),a((22,offset,-215))]
            cables[label] = ball_route(cable_points,3,scale,trees,{n:p for n,p in parts.items() if n!=name})
        extraction = []
        for mm in range(0,19,2):
            extraction.append({'outward_mm':mm,'helmet':closest(
                solid_readings(meshes,a((mm,0,0)),buds[side][1],identity))})
        cup = (Vector((outer+sign*16/scale,center.y,center.z)),Vector((16,44,49))/scale)
        lateral_start = Vector((sign*3,center.y,center.z))
        port = step1.measure_surface(trees,lateral_start,Vector((-sign,0,0)),abs(lateral_start.x-outer))
        results[side] = {
            'bud_center_BU':tuple(bud),'ear_center_BU':tuple(center),'ear_outer_x_BU':outer,
            'ear_outward_ray':step1.measure_surface(trees,Vector((outer,center.y,center.z)),Vector((sign,0,0))),
            'ear_fit':closest(solid_readings(meshes,center,r,identity)),
            'IEM_fit':closest(solid_readings(meshes,*buds[side],identity)),
            'IEM_extraction':extraction,'finger_paths':fingers,'cable_paths':cables,
            'DJ_cup_fit':closest(solid_readings(meshes,*cup,identity)),
            'DJ_from_outside_to_ear':port,
        }
    # Circular-segment approximation in the coronal plane, endpoints at ear height.
    c,r=parts['ear_R']
    crown=parts['cranium'][0].z+parts['cranium'][1].z
    rx=c.x+r.x+24/scale
    rz=crown-c.z+14/scale
    band=[Vector((rx*math.cos(a),c.y,c.z+rz*math.sin(a)))
          for i in range(65) for a in [math.pi*i/64]]
    return results, buds, ball_route(band,5,scale,trees)


def visibility(trees, scale, specs):
    # As for Step 1, eyes are assumed 19.4 mm behind the anterior cranium
    # at the widest plane. The mixer target stays in the same stage position.
    b=specs['cranium'][1][1]
    eyes={n:step1.CENTER+Vector((sign*32,-b+19.4372188105,-15))/scale
          for n,sign in (('L',-1),('R',1))}
    results={}
    step1_eye_mid=step1.CENTER+Vector((0,-86,-15))/scale
    mixer=step1_eye_mid+Vector((0,-450,-450))/scale
    for name,eye in eyes.items():
        rays=[]
        for pitch in range(-60,31,5):
            for yaw in range(-90,91,5):
                az,el=map(math.radians,(yaw,pitch))
                q=Vector((math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el)))
                hit=step1.measure_surface(trees,eye,q,5)
                rays.append({'yaw':yaw,'pitch':pitch,'hit':hit['part'] if hit else None})
        mixer_rows={}
        for pose,angle in (('neutral',0),('down_20',20)):
            target=step1.PIVOT+step1.rotate((angle,0,0)).transposed()@(mixer-step1.PIVOT)
            v=target-eye
            mixer_rows[pose]={'elevation_deg':math.degrees(math.atan2(v.z,math.hypot(v.x,v.y))),
                'hit':step1.measure_surface(trees,eye,v.normalized(),v.length)}
        results[name]={'eye_BU':tuple(eye),'rays':rays,'mixer':mixer_rows}
    return results


def dj_pose(parts, meshes):
    groups = {'tail':{n:m for n,m in meshes.items() if n.startswith('Tail02_')},
              'chin':{'ChinArmor04':meshes['ChinArmor04']}}
    output={}
    for name,angles in step1.ANGLES.items():
        inverse=step1.rotate(angles).transposed()
        output[name]={}
        for g, group in groups.items():
            for h in ('neck','shoulders','upper_back'):
                c,r=parts[h]
                local=step1.PIVOT+inverse@(c-step1.PIVOT)
                output[name][f'{g}/{h}']=closest(solid_readings(group,local,r,inverse))
    return output


def axis_gaps(parts, trees):
    checks=(('top',(0,.96,-.18),(0,0,1)),('front',(0,.96,.34),(0,-1,0)),
            ('rear',(0,.96,.34),(0,1,0)),('right',(0,.96,.34),(1,0,0)),
            ('left',(0,.96,.34),(-1,0,0)))
    results={}
    for label,start,direction in checks:
        v,d=Vector(start),Vector(direction)
        hit=step1.measure_surface({step1.DOME:trees[step1.DOME]},v,d)
        assert hit
        results[label]=hit['distance_BU']-solid_ray(parts['cranium'],v,d)
    return results


def main():
    assert Path(bpy.data.filepath).resolve() == step1.BASE.resolve()
    assert step1.sha(step1.BASE) == step1.BASE_SHA
    scene=bpy.context.scene
    scene.frame_set(1)
    dg=bpy.context.evaluated_depsgraph_get()
    meshes={o.name:step1.mesh_data(o,dg) for o in scene.objects if o.type=='MESH' and o.name not in step1.GUIDES}
    boxes=assign_bounds(meshes)
    trees={n:step1.mesh_tree(m) for n,m in meshes.items()}
    head_trees={n:t for n,t in trees.items() if not n.startswith('Tail02_')}
    scale=json.loads((STEP1_PATH.parent/'measurements.json').read_text())['reference_mm_per_BU']
    report={'baseline_sha256':step1.BASE_SHA,'hypothesis_mm_per_BU':scale,'IEM_dimensions_mm':[2*r for r in IEM_RADII_MM],
            'DJ_cup_dimensions_mm':[32,88,98],'sizes':{}}
    identity=step1.rotate((0,0,0))
    drawing={'mesh':meshes,'parts':{}}
    for size in SIZES:
        parts,specs=anatomy(scale,size)
        ear,buds,band=ears(meshes,trees,parts,scale,identity)
        result={'anatomy_mm':specs,
                'crown_forehead_back_temple_gap_BU':axis_gaps(parts,trees),
                'static':{n:closest(solid_readings(meshes,*p,identity)) for n,p in parts.items()},
                'ring_cranium':closest(solid_readings({step1.RING:meshes[step1.RING]},*parts['cranium'],identity)),
                'ear':ear,'band':band,'paths':paths(meshes,boxes,parts,buds),
                'vision':visibility(head_trees,scale,specs),
                'dj_poses':dj_pose(parts,meshes)}
        for side,record in ear.items():
            z=record['bud_center_BU'][2]
            record['axial_section_BU']={n:s for n,m in meshes.items()
                 if not n.startswith('Tail02_') and (s:=step1.section_segments(m,2,z))}
        report['sizes'][str(size)]=result
        drawing['parts'][str(size)]={n:step1.vector_list(p) for n,p in (parts|{f'IEM_{n}':p for n,p in buds.items()}).items()}
        print(f'Finished {size} mm scenario',flush=True)
    assert step1.sha(step1.BASE) == step1.BASE_SHA
    target=Path(sys.argv[sys.argv.index('--')+1])
    target.mkdir(parents=True,exist_ok=True)
    (target/'drawing.json').write_text(json.dumps(drawing))
    (HERE/'measurements.json').write_text(json.dumps(report,separators=(',',':'))+'\n')


if __name__=='__main__':
    main()

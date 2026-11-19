"""Run from the repository root using Blender 4.3.2, with --disable-autoexec."""
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree

OUT = Path(__file__).resolve().parent
BASE = Path('artifacts/zard-head-tail-approved-v1/zard-head-tail-approved-v1.blend')
BASE_SHA = '94206354065c8623ea962cf5ec7c157f8beb2b5c8eca76ffe74af6ac72a83569'
sys.path.insert(0, str(Path('scripts/blender').resolve()))
from build_inner_helmet_shell_01 import RINGS, SIDES
from build_three_layer_helmet_02 import ring_point

DOME = 'FittedDome02'
RING = 'HeadRetentionRing02'
GUIDES = {'HeadEnvelope_Provisional', 'TailReview_Shoulders and torso', 'TailReview_Neck'}
CENTER = Vector((0, .96, -.18))
PIVOT = Vector((0, .98, -1.20))
ARMOR = ('CentralArmor', 'RightWedgeArmor', 'LeftWedgeArmor', 'ChinArmor04')
ANGLES = {'neutral': (0, 0, 0), 'yaw_left': (0, 0, -30), 'yaw_right': (0, 0, 30),
          'look_down': (20, 0, 0), 'look_up': (-15, 0, 0),
          'tilt_left': (0, -12, 0), 'tilt_right': (0, 12, 0)}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def vector_list(points):
    return [tuple(p) for p in points]


def bounds(points):
    lo = [min(p[i] for p in points) for i in range(3)]
    hi = [max(p[i] for p in points) for i in range(3)]
    return {'min': lo, 'max': hi, 'size': [b-a for a, b in zip(lo, hi)]}


def mesh_data(obj, dg):
    ev = obj.evaluated_get(dg)
    mesh = ev.to_mesh()
    try:
        mesh.calc_loop_triangles()
        return {'v': vector_list(ev.matrix_world @ v.co for v in mesh.vertices),
                't': [tuple(t.vertices) for t in mesh.loop_triangles]}
    finally:
        ev.to_mesh_clear()


def mesh_tree(mesh):
    return BVHTree.FromPolygons(mesh['v'], mesh['t'], all_triangles=True)


def ellipse_perimeter(a, b):
    # Numerical integration of the ellipse arc, in mm.
    steps = 4096
    return math.tau / steps * sum(math.hypot(a*math.sin(i*math.tau/steps),
                                             b*math.cos(i*math.tau/steps)) for i in range(steps))


def anatomy(scale, width):
    # Solve one declared ellipse under an independently chosen width assumption.
    a = width / 2
    lo, hi = a, 160
    for _ in range(32):
        mid = (lo+hi)/2
        if ellipse_perimeter(a, mid) < 600:
            lo = mid
        else:
            hi = mid
    b = (lo+hi)/2
    # Offsets are millimetres, measured from CENTER, with Y positive rearward.
    specs = {'cranium': ((0, 0, 5), (a, b, 114)),
             'jaw': ((0, -23, -72), (63, 71, 53)),
             'nose': ((0, -b+3, -26), (18, 29, 25)),
             'mouth': ((0, -b+17, -63), (36, 21, 18)),
             'ear_R': ((a+2, 6, -27), (14, 21, 34)),
             'ear_L': ((-a-2, 6, -27), (14, 21, 34)),
             'neck': ((0, 5, -143), (51, 54, 83)),
             'shoulders': ((0, 17, -255), (229, 102, 68)),
             'upper_back': ((0, 43, -315), (178, 105, 116))}
    return {n: (CENTER+Vector(c)/scale, Vector(r)/scale) for n,(c,r) in specs.items()}, specs


def rotate(degrees):
    return Euler(tuple(map(math.radians, degrees)), 'XYZ').to_matrix()


def positioned(part, dy, dz, pitch):
    center, radii = part
    matrix = rotate((pitch, 0, 0))
    return PIVOT + matrix @ (center-PIVOT) + Vector((0, dy, dz)), radii, matrix


def solid_test(mesh, center, radii, rotation):
    """Nearest point on helmet triangles in unit-sphere coordinates."""
    inverse = rotation.transposed()
    transformed = [tuple(a/b for a,b in zip(inverse @ (Vector(p)-center), radii)) for p in mesh['v']]
    tree = BVHTree.FromPolygons(transformed, mesh['t'], all_triangles=True)
    point, _, _, rho = tree.find_nearest(Vector((0, 0, 0)))
    witness = center + rotation @ Vector(tuple(a*b for a,b in zip(point,radii)))
    # For rho >= 1, sigma_min(J)*(rho-1) bounds Euclidean clearance from below.
    lower = max(0, rho-1)*min(radii)
    upper = (rotation @ Vector(tuple(a*b for a,b in zip(point-point.normalized(),radii)))).length if rho >= 1 else 0
    return {'rho': rho, 'lower_BU': lower, 'upper_BU': upper, 'helmet_point': tuple(witness)}


def section_segments(mesh, axis, level):
    segments = []
    for tri in mesh['t']:
        points = [mesh['v'][i] for i in tri]
        hits = []
        for a,b in zip(points, points[1:]+points[:1]):
            if (a[axis] < level) == (b[axis] < level):
                continue
            t = (level-a[axis])/(b[axis]-a[axis])
            hits.append(tuple(x+t*(y-x) for x,y in zip(a,b)))
        if len(hits) == 2:
            segments.append(hits)
    return segments


def measure_surface(meshes, origin, direction, limit=20):
    hits = [(distance,n,tuple(point)) for n,tree in meshes.items()
            for point,_,_,distance in [tree.ray_cast(origin,direction,limit)] if point is not None]
    if hits:
        distance,name,point = min(hits)
        return {'distance_BU': distance, 'part': name, 'point': point}
    return None


def path_pose(t, style):
    if style == 'vertical':
        return 0, -4.8*(1-t), 0
    return .60*math.sin(math.pi*t), -4.8*(1-t), 22*math.sin(math.pi*t)


def add_person(parts):
    scene = bpy.context.scene
    collection = bpy.data.collections.new('STEP1 | Hypothetical anatomy (600 mm)')
    scene.collection.children.link(collection)
    mat = bpy.data.materials.new('STEP1 | Cyan anatomy')
    mat.diffuse_color = (.06, .52, .65, 1)
    for name,(center,radii) in parts.items():
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, location=center)
        obj = bpy.context.object
        obj.name = f'STEP1 | {name}'
        obj.scale = radii
        for current in list(obj.users_collection):
            current.objects.unlink(obj)
        collection.objects.link(obj)
        obj.data.materials.append(mat)
        for poly in obj.data.polygons:
            poly.use_smooth = True
    for name in GUIDES:
        scene.objects[name].hide_set(True)
    scene['step1_scope'] = 'Read-only approved geometry + hypothesis collection. Frame 1 is the fit datum.'
    scene['step1_scale'] = 'Reference mm/BU from a nominal 600 mm retention-ring perimeter, uncalibrated.'


def main():
    assert sha(BASE) == BASE_SHA
    scene = bpy.context.scene
    scene.frame_set(1)
    dg = bpy.context.evaluated_depsgraph_get()
    original = {o.name: mesh_data(o,dg) for o in scene.objects if o.type == 'MESH'}
    fixed = {n:m for n,m in original.items() if n not in GUIDES}
    shell = {n:m for n,m in fixed.items() if not n.startswith('Tail02_')}
    tails = {n:m for n,m in fixed.items() if n.startswith('Tail02_')}
    trees = {n:mesh_tree(m) for n,m in shell.items()}
    ring_mid = [ring_point(math.tau*i/SIDES,.27,1.022) for i in range(SIDES)]
    ring = fixed[RING]['v']
    ring_top, ring_bottom = ring[2*SIDES:3*SIDES], ring[3*SIDES:4*SIDES]
    assert all(math.dist(mid, [(a+b)/2 for a,b in zip(top,bottom)]) < .005
               for mid,top,bottom in zip(ring_mid,ring_top,ring_bottom))
    perimeter = sum(math.dist(a,b) for a,b in zip(ring_mid,ring_mid[1:]+ring_mid[:1]))
    scale = 600 / perimeter
    parts, specs = anatomy(scale,170)
    dome = fixed[DOME]['v']
    layer = RINGS*SIDES+1
    inner, lip = dome[layer:], dome[layer:layer+SIDES]
    assert len(inner) == layer
    dome_tree = trees[DOME]
    axis_rays = {}
    for name,origin,direction in (
        ('crown', (0,.96,-.18),(0,0,1)), ('forehead',(0,.96,.34),(0,-1,0)),
        ('occiput',(0,.96,.34),(0,1,0)), ('temple_R',(0,.96,.34),(1,0,0)),
        ('temple_L',(0,.96,.34),(-1,0,0))):
        origin,direction=Vector(origin),Vector(direction)
        a = measure_surface({DOME:dome_tree},origin,direction)
        c,r = parts['cranium']
        q = Vector(tuple((x-y)/z for x,y,z in zip(origin,c,r)))
        v = Vector(tuple(x/y for x,y in zip(direction,r)))
        head = (-q.dot(v)+math.sqrt(q.dot(v)**2-v.length_squared*(q.length_squared-1)))/v.length_squared
        axis_rays[name] = {'from':tuple(origin), 'direction':tuple(direction), 'head_surface_BU':head,
                           'dome':a, 'gap_BU':a['distance_BU']-head if a else None}
    opening_z = -.50
    opening_center = Vector((0,.96,opening_z))
    opening_rays = {str(i):[measure_surface(trees,opening_center,Vector(tuple(sign*(j==i) for j in range(3)))) for sign in (-1,1)]
                    for i in (0,1)}
    measurements = {'blender':bpy.app.version_string, 'unit_settings':{k:getattr(scene.unit_settings,k) for k in
                    ('system','scale_length','length_unit')}, 'reference_mm_per_BU':scale,
                    'ring_reference_perimeter_BU':perimeter, 'ring_reference_mid': ring_mid,
                    'ring_top':ring_top, 'ring_bottom':ring_bottom, 'dome_lip':lip, 'dome_inner':bounds(inner),
                    'opening_z':opening_z, 'opening_rays':opening_rays, 'dome_axis_rays':axis_rays,
                    'dome_lip_bounds':bounds(lip), 'ring_top_bounds':bounds(ring_top),
                    'ring_mid_bounds':bounds(ring_mid), 'ring_bottom_bounds':bounds(ring_bottom),
                    'head_exterior_bounds':bounds([p for n,m in shell.items() if n != RING for p in m['v']]),
                    'full_exterior_bounds':bounds([p for n,m in fixed.items() if n != RING for p in m['v']]),
                    'face_chin_bounds':{n:bounds(shell[n]['v']) for n in (*ARMOR,'MouthMesh02','MouthFrame02')},
                    'tail_baseline':{'rest_centerline_BU':5.013333657578038,'root_xyz_BU':(0,1.7954241037368774,.64)},
                    'anatomy_mm_offsets_and_radii':specs, 'head_datum_BU':tuple(CENTER), 'neck_pivot_BU':tuple(PIVOT)}
    identity = rotate((0,0,0))
    measurements['static'] = {h:{n:solid_test(m,c,r,identity) for n,m in fixed.items()}
                              for h,(c,r) in parts.items()}
    head = [h for h in parts if h not in ('shoulders','upper_back')]
    for style in ('vertical','rearward_pitch'):
        samples = []
        for i in range(121):
            t = i/120
            dy,dz,pitch = path_pose(t,style)
            tests = {f'{h}/{n}':solid_test(m,*positioned(parts[h],dy,dz,pitch))
                     for h in head for n,m in fixed.items()}
            collisions = {k:v for k,v in tests.items() if v['rho'] < 1-1e-5}
            # The body stays fixed in world space as the helmet is moved.
            # Express the torso in the same helmet frame as the head.
            torso = {}
            for h in ('shoulders','upper_back'):
                pose = positioned(parts[h],dy,dz,pitch)
                for n,m in fixed.items():
                    v = solid_test(m,*pose)
                    if v['rho'] < 1-1e-5:
                        torso[f'{h}/{n}'] = v
            k,v = min(tests.items(),key=lambda kv:kv[1]['rho'])
            samples.append({'t':t,'dy_BU':dy,'dz_BU':dz,'pitch_deg':pitch,
                            'closest':k,'rho_min':v['rho'],'collisions':collisions,'torso_collisions':torso})
        measurements.setdefault('paths',{})[style] = samples
    # Helmet and head move together. Test stationary neck/shoulders/back in the inverse helmet pose.
    spikes = {n:m for n,m in shell.items() if n.startswith('Panel')}
    for label,angles in ANGLES.items():
        matrix = rotate(angles)
        readings = {}
        for group,meshes in (('tail',tails),('spikes',spikes),('head_shell',shell)):
            for h in ('neck','shoulders','upper_back'):
                c,r=parts[h]
                readings[f'{group}/{h}'] = min(
                    ((n,solid_test(m,PIVOT+matrix.transposed()@(c-PIVOT),r,matrix.transposed())) for n,m in meshes.items()),
                    key=lambda row:(row[1]['rho'] >= 1, row[1]['rho'] if row[1]['rho'] < 1 else row[1]['lower_BU']))
        measurements.setdefault('dj_poses',{})[label] = {'angles_deg':angles,'reading':readings,
            'spike_sweep_AABB_BU':bounds([PIVOT+matrix@(Vector(p)-PIVOT) for m in spikes.values() for p in m['v']])}
    # Eye points are hypotheses and all helmet triangles are treated as opaque.
    eyes = {side:CENTER+Vector((sign*32,-86,-15))/scale for side,sign in (('L',-1),('R',1))}
    for name,eye in eyes.items():
        rays = []
        for pitch in range(-60,31,5):
            for yaw in range(-90,91,5):
                az, el = map(math.radians,(yaw,pitch))
                direction = Vector((math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el)))
                rays.append({'yaw':yaw,'pitch':pitch,'hit':measure_surface(trees,eye,direction,5)})
        measurements.setdefault('vision',{})[name] = {'eye_BU':tuple(eye),'rays':rays}
    # A point 450 mm in front and 450 mm below the midpoint of assumed eyes.
    eye_mid=(eyes['L']+eyes['R'])/2
    mixer=eye_mid+Vector((0,-450,-450))/scale
    measurements['mixer']={'target_BU':tuple(mixer),'hits':{}}
    for label in ('neutral','look_down'):
        target = PIVOT+rotate(ANGLES[label]).transposed()@(mixer-PIVOT)
        measurements['mixer']['hits'][label] = {
            n:measure_surface(trees,eye,(target-eye).normalized(),(target-eye).length)
            for n,eye in eyes.items()}
    # Direct geometric gaps around the mouth and nose only, with all shell surfaces opaque.
    measurements['vent_probes'] = {}
    for h in ('nose','mouth'):
        center,radii = parts[h]
        start = center + Vector((0,-radii.y-.001,0))
        measurements['vent_probes'][h] = [
            {'yaw':yaw,'pitch':pitch,'hit':measure_surface(trees,start,
                Vector((math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),math.sin(el))),5)}
            for yaw in range(-60,61,10) for pitch in range(-80,21,10)
            for az,el in [(math.radians(yaw),math.radians(pitch))]]
    measurements['scale_sensitivity_static'] = {}
    for alternative in (.95,1.05):
        model,_ = anatomy(scale*alternative,170)
        measurements['scale_sensitivity_static'][str(alternative)] = {
            h:[n for n,m in fixed.items() if solid_test(m,c,r,identity)['rho'] < 1-1e-5]
            for h,(c,r) in model.items()}

    measurements['other_rays'] = {f'{h}/{label}':measure_surface(trees,parts[h][0]+Vector((0,-parts[h][1].y,0)),Vector(axis),3)
        for h in ('nose','mouth') for label,axis in (('forward',(0,-1,0)),('down',(0,0,-1)))}
    measurements['slices'] = {label:{n:section_segments(m,axis,value) for n,m in shell.items()}
                             for label,axis,value in (('center',0,0),('opening',2,opening_z),('ring',2,.27))}
    data_dir = Path(sys.argv[sys.argv.index('--')+1])
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir/'drawing.json').write_text(json.dumps({'mesh':fixed,'human':{n:vector_list((c,r)) for n,(c,r) in parts.items()}}))
    (OUT/'measurements.json').write_text(json.dumps(measurements,indent=2)+'\n')
    add_person(parts)
    dg = bpy.context.evaluated_depsgraph_get()
    assert all(mesh_data(scene.objects[n],dg) == m for n,m in original.items())
    target = OUT/'zard-head-phase2-step1-fit.blend'
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(target),load_ui=False)
    dg = bpy.context.evaluated_depsgraph_get()
    assert all(mesh_data(bpy.context.scene.objects[n],dg) == m for n,m in original.items())
    assert sha(BASE) == BASE_SHA
    print(f'PASS: reloaded {len(original)} original evaluated meshes match, verified original SHA-256')


if __name__ == '__main__':
    main()

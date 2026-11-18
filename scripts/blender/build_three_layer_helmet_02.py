"""Build the fitted dome and independent head ring and audit both donning sequences."""
import json
import math
import subprocess
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_inner_helmet_shell_01 import CENTER, RADII, RIM_LAT, RINGS, SIDES, tree
from build_mouth_jaw_04 import mirror, points, triangles
from build_rear_shell_study_01 import material_state
from mouth_collision_geometry import cyclic
from verify_approved_mouth_jaw import ROOT, sha, verify

OUT = ROOT / 'artifacts/three-layer-helmet-02'
TARGET = OUT / 'zard-three-layer-helmet-02.blend'
GEOMETRY = ROOT / 'outputs/three-layer-helmet-02-geometry.json'
DOME, RING = 'FittedDome02', 'HeadRetentionRing02'
BAND_BOTTOM, BAND_TOP = .18, .36
NORMALIZE = Matrix.Diagonal(Vector(tuple(1/r for r in RADII)))
C = Vector(CENTER)


def loop(make_point):
    vertices = [make_point(math.tau * i / SIDES) for i in range(SIDES // 2 + 1)]
    vertices[0] = (0, *vertices[0][1:])
    vertices[-1] = (0, *vertices[-1][1:])
    return vertices + [mirror(p) for p in vertices[-2:0:-1]]


def strips(a, b):
    return [(a+i, b+i, b+(i+1)%SIDES, a+(i+1)%SIDES) for i in range(SIDES)]


def mesh_object(name, vertices, faces, color, scene):
    mesh = bpy.data.meshes.new(name + '_Mesh')
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    material = bpy.data.materials.new(name + '_Material')
    material.diffuse_color = (*color, 1)
    material.use_nodes = True
    shader = material.node_tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value = material.diffuse_color
    shader.inputs['Roughness'].default_value = .81
    mesh.materials.append(material)
    return obj


def make_dome(scene, armor):
    ray_tree = tree([t for ts in armor.values() for t in ts], lambda p: NORMALIZE @ (Vector(p)-C))

    def vertex(theta, phi, inside):
        k = math.cos(theta)
        h = math.cos(phi)
        front = max(0., -k)
        rear = max(0., k)
        above_rim = min(1., max(0., (phi - math.radians(RIM_LAT)) / math.radians(17)))
        # Preserve the entry aperture near the lip. Pull in the rear above it
        # and bias the front and temple quadrants toward the existing armor.
        cap = 1.119 + h*h*(.047*front + .018*abs(math.sin(theta)) - .047*rear*above_rim)
        ray = Vector((math.sin(theta)*h, k*h, math.sin(phi)))
        hit = ray_tree.ray_cast(Vector((0,0,0)), ray)[3]
        if hit is not None:
            cap = min(cap, hit - .055)
        factor = cap - (.027 if inside else 0)
        return tuple(c + r*factor*q for c,r,q in zip(CENTER,RADII,ray))

    vertices, outer = [], []
    for inside in (False, True):
        base = len(vertices)
        for j in range(RINGS):
            phi = math.radians(RIM_LAT + (90-RIM_LAT)*j/RINGS)
            vertices += loop(lambda theta: vertex(theta, phi, inside))
        vertices.append((0, CENTER[1], CENTER[2] + RADII[2]*(1.119-(.027 if inside else 0))))
        if not inside:
            for j in range(RINGS-1):
                outer += strips(j*SIDES, (j+1)*SIDES)
            last = (RINGS-1)*SIDES
            outer += [(last+i, base+RINGS*SIDES, last+(i+1)%SIDES) for i in range(SIDES)]
    offset = RINGS*SIDES+1
    faces = outer + [tuple(i+offset for i in reversed(f)) for f in outer]
    faces += [tuple(reversed(f)) for f in strips(0, offset)]
    obj = mesh_object(DOME, vertices, faces, (.017,.019,.022), scene)
    for face in list(obj.data.polygons)[:-SIDES]:
        face.use_smooth = True
    return obj


def ring_point(theta, z, factor):
    x, y, _ = RADII
    h = math.sqrt(1-((z-CENTER[2])/RADII[2])**2)
    return (factor*x*h*math.sin(theta), CENTER[1]+factor*y*h*math.cos(theta), z)


def make_ring(scene):
    vertices, faces = [], []
    for z, factor in [(BAND_BOTTOM,1.045), (BAND_TOP,1.045),
                      (BAND_TOP,1.022), (BAND_BOTTOM,1.022)]:
        vertices += loop(lambda theta: ring_point(theta,z,factor))
    for i in range(4):
        faces += strips(i*SIDES, ((i+1)%4)*SIDES)
    return mesh_object(RING,vertices,faces,(.10,.12,.14),scene)


def topology(obj):
    vs = points(obj)
    faces = [list(f.vertices) for f in obj.data.polygons]
    cycles = {cyclic([vs[i] for i in f]) for f in faces}
    assert set(vs) == {mirror(p) for p in vs}
    assert all(cyclic([mirror(vs[i]) for i in reversed(f)]) in cycles for f in faces)
    edges = {}
    for f in faces:
        for a,b in zip(f, f[1:]+f[:1]):
            edges.setdefault(tuple(sorted((a,b))),[]).append((a,b))
    assert all(len(pair)==2 and pair[0]==pair[1][::-1] for pair in edges.values())
    volume = sum(Vector(a).dot(Vector(b).cross(Vector(c))) for a,b,c in triangles(obj))/6
    assert volume>0
    return {'vertices':len(vs),'faces':len(faces),'mirror_error':0,'volume_scene_units_cubed':volume}


def nominal_tree(ts):
    return tree(ts, lambda p: NORMALIZE @ (Vector(p)-C))


def clearance(meshes):
    trees = {n:nominal_tree(ts) for n,ts in meshes.items()}
    seated = {n:t.find_nearest(Vector((0,0,0)))[3] for n,t in trees.items()}
    # All triangles in the dome are bounded by the largest scaled vertex norm.
    outer = max((NORMALIZE @ (Vector(p)-C)).length for t in meshes[DOME] for p in t)
    assert min(v for n,v in seated.items() if n not in (DOME,RING)) > outer + 1e-5
    assert min(seated.values())>1
    assert not tree(meshes[DOME]).overlap(tree(meshes[RING]))

    # Same straight head translation for A and B. Distance to a triangle is
    # 1-Lipschitz in these coordinates, bounding the gaps between samples.
    steps = 245
    distance = 3.42/RADII[2]
    minima = {n:math.inf for n in trees}
    for i in range(steps+1):
        q=Vector((0,0,-distance*(1-i/steps)))
        for n,t in trees.items():
            minima[n]=min(minima[n],t.find_nearest(q)[3])
    lower = {n:x-distance/(2*steps) for n,x in minima.items()}
    assert min(lower[DOME],lower[RING])>1 and minima['ChinArmor04']<1

    return {'seated_min_radius_by_part':seated,'dome_max_radius':outer,
            'dome_armor_intersections':0,'dome_ring_surface_overlaps':0,
            'direct_head_entry':{'center_start':[0,.96,-3.60],'center_end':CENTER,
                                 'sample_min_radius':minima,'continuous_lower_bound':lower,
                                 'A_assembled_clear':min(lower.values())>1,
                                 'B_dome_ring_only_clear':min(lower[DOME],lower[RING])>1},
            'B_front_armor_attachment': docking(meshes, trees)}


def docking(meshes, trees=None):
    # Independently check mesh samples and bound continuous separation by
    # a normalized sphere enclosing both inner layers.
    fixed_tree = tree(meshes[DOME]+meshes[RING])
    armor = {n:ts for n,ts in meshes.items() if n not in (DOME,RING)}
    trees = trees or {n:nominal_tree(ts) for n,ts in armor.items()}
    blocked = []
    guide_min = {n:math.inf for n in armor}
    steps = 80
    for i in range(steps+1):
        shift = -4*(1-i/steps)
        parts = [n for n,ts in armor.items() if fixed_tree.overlap(
            tree(ts,lambda p:Vector((p[0],p[1]+shift,p[2]))))]
        if parts:
            blocked.append({'armor_y_offset':shift, 'parts':parts})
    radius_steps = 400
    for i in range(radius_steps + 1):
        center = Vector((0,4*(1-i/radius_steps)/RADII[1],0))
        for n in armor:
            guide_min[n] = min(guide_min[n], trees[n].find_nearest(center)[3])
    lower = {n:v - 4/(radius_steps*2*RADII[1]) for n,v in guide_min.items()}
    envelope = max((NORMALIZE @ (Vector(p)-C)).length
                   for n in (DOME,RING) for t in meshes[n] for p in t)
    return {'sample_count':steps+1,'blocked_samples':blocked,
            'continuous_test_sample_count':radius_steps+1,
            'inner_layers_max_radius':envelope,
            'continuous_radius_lower_bound_by_part':lower,
            'continuous_guide_clear':min(lower.values())>1,
            'continuous_dome_ring_clear':not blocked and min(lower.values())>envelope}


def landmarks(scene, dome, ring, old_tris):
    dt, ot = tree(triangles(dome)), tree(old_tris)
    contacts = []
    for name,key in [('CentralArmor','BandC'),('RightWedgeArmor','F03R'),
                     ('LeftWedgeArmor','F03L'),('ChinArmor04','RR'),('ChinArmor04','RL')]:
        obj = scene.objects[name]
        p = Vector(points(obj)[list(obj['control_ids']).index(key)])
        q,_,_,gap = dt.find_nearest(p)
        contacts.append({'armor':name,'control':key,'armor_xyz':list(p),'dome_xyz':list(q),
                         'gap_02':gap,'gap_01':ot.find_nearest(p)[3]})
    supports = []
    for name,theta in [('forehead',math.pi),('right_temple',math.pi/2),
                       ('left_temple',3*math.pi/2),('occiput',0)]:
        p = Vector(ring_point(theta,(BAND_BOTTOM+BAND_TOP)/2,1.045))
        q,_,_,gap = dt.find_nearest(p)
        supports.append({'position':name,'ring_nominal_xyz':list(p),'dome_xyz':list(q),'gap':gap})
    return contacts,supports


def main():
    assert not OUT.exists()
    expected = verify()
    # Verify every prior Blender file against its immutable Git blob.
    files = subprocess.check_output(['git','ls-tree','-r','--name-only','acc1f3c'],cwd=ROOT,text=True)
    originals = {}
    for rel in files.splitlines():
        if not rel.endswith('.blend'):
            continue
        old = subprocess.check_output(['git','show',f'acc1f3c:{rel}'],cwd=ROOT)
        assert (ROOT/rel).read_bytes()==old, rel
        originals[rel]=sha(ROOT/rel)
    previous = ROOT/'artifacts/inner-helmet-shell-01/zard-inner-helmet-shell-01.blend'
    bpy.ops.wm.open_mainfile(filepath=str(previous))
    old_tris=triangles(bpy.context.scene.objects['InnerHelmetShell01'])
    verify()
    scene=bpy.context.scene
    fixed=[o for o in scene.objects if o.type=='MESH']
    assert len(fixed)==10
    materials=material_state(fixed)
    meshes={o.name:triangles(o) for o in fixed}
    dome,ring=make_dome(scene,meshes),make_ring(scene)
    bpy.context.view_layer.update()
    meshes.update({o.name:triangles(o) for o in (dome,ring)})
    contacts,supports=landmarks(scene,dome,ring,old_tris)
    z=(BAND_BOTTOM+BAND_TOP)/2
    inner=loop(lambda angle:ring_point(angle,z,1.022))
    perimeter=sum(math.dist(a,b) for a,b in zip(inner,inner[1:]+inner[:1]))
    report={'topology':{o.name:topology(o) for o in (dome,ring)},'clearance':clearance(meshes),
            'rear_extent_y':{'01':max(v[1] for t in old_tris for v in t),'02':max(v[1] for v in points(dome))},
            'armor_gap_landmarks':contacts,'ring_support_candidates':supports,
            'nominal_scale':{'ring_inner_z':z,'ring_inner_perimeter_units':perimeter,
                             'cm_per_scene_unit_by_60cm_assumption':60/perimeter},
            'original_blend_sha256':originals}
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,location=CENTER)
    guide=bpy.context.object
    guide.name='HeadEnvelope_Provisional'
    guide.scale=RADII
    guide.display_type='WIRE'
    guide.hide_render=True
    scene.name='ThreeLayerHelmet02_REVIEW'
    scene.camera=scene.objects['MouthJaw02_front']
    OUT.mkdir()
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
    report['protection']=verify(TARGET)
    assert report['protection']['approved_face_and_eye_parts']==expected['approved_face_and_eye_parts']
    assert material_state([bpy.context.scene.objects[n] for n in materials])==materials
    assert len([o for o in bpy.context.scene.objects if o.type=='MESH'])==13
    assert all(sha(ROOT/p)==h for p,h in originals.items())
    report['approved_materials_unchanged']=True
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    GEOMETRY.parent.mkdir(exist_ok=True)
    GEOMETRY.write_text(json.dumps(meshes)+'\n')


if __name__=='__main__':
    main()

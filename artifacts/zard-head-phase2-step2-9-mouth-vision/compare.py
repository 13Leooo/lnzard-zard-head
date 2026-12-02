"""Build and measure STEP 2.9 from the immutable STEP 2.8 comparison."""
from collections import Counter
import itertools
import json
import math
from pathlib import Path
import runpy

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

OUT = Path(__file__).resolve().parent
STEP28 = OUT.parent / 'zard-head-phase2-step2-8-occlusion'
SOURCE = STEP28 / 'zard-head-step2-8-occlusion-comparison.blend'
RESULT = OUT / 'zard-head-step2-9-mouth-vision-comparison.blend'
old = runpy.run_path(str(STEP28 / 'analyze.py'))
app, base, fit, prior, previous = (old[k] for k in ('app', 'base', 'fit', 'prior', 'previous'))
REFERENCE = old['b'].stage.LABELS['B']
MOUTH = 'MouthMesh02'
DESIGNS = {
    'A': {'name': 'Circular punching', 'pitch': .043, 'opening': .030, 'thickness': .007},
    'B': {'name': 'Hexagonal honeycomb', 'pitch': .046, 'opening': .034, 'thickness': .010},
    'C': {'name': 'Woven black mesh', 'pitch': .031, 'wire': .009, 'opening': .022, 'thickness': .018},
}
POSES = dict(old['POSES'], head_down=(0, 0, 0, 20, 0))
EPS = 1e-5


def polygon_area(points):
    return abs(sum(a.cross(b) for a, b in zip(points, points[1:] + points[:1]))) / 2


class Facet:
    def __init__(self, corners):
        self.origin = Vector(corners[0])
        self.u = (Vector(corners[1]) - self.origin).normalized()
        self.n = self.u.cross(Vector(corners[2]) - self.origin).normalized()
        self.v = self.n.cross(self.u)
        self.boundary = [Vector(((Vector(p)-self.origin).dot(self.u),
                                 (Vector(p)-self.origin).dot(self.v))) for p in corners]
        # Extrude along the existing frame's Y axis to keep the outer edge seated.
        self.depth = Vector((0, 1, 0)) / abs(self.n.y)

    def point(self, p, depth):
        return self.origin + self.u*p.x + self.v*p.y + self.depth*depth

    def contains(self, p, margin):
        for a, b in zip(self.boundary, self.boundary[1:] + self.boundary[:1]):
            if (b-a).cross(p-a) < margin*(b-a).length:
                return False
        return True

    def inset(self, margin):
        lines = []
        for a, b in zip(self.boundary, self.boundary[1:] + self.boundary[:1]):
            d = (b-a).normalized()
            lines.append((a + margin*Vector((-d.y, d.x)), d))
        return [a+d*((b-a).cross(e)/d.cross(e))
                for (a,d),(b,e) in zip(lines[-1:]+lines[:-1], lines)]


def solid_plate(facet, holes, front, back, vertices, faces):
    points = []
    loops = []
    for polygon in [facet.boundary, *holes]:
        loops.append(list(range(len(points), len(points)+len(polygon))))
        points.extend(polygon)
    coords, _, triangles, _, _, provenance = delaunay_2d_cdt(points, [], loops, 1, 1e-7)
    offset = len(vertices)
    size = len(coords)
    vertices.extend(facet.point(p, d) for d in (front, back) for p in coords)
    used_edges = Counter()
    for tri, source in zip(triangles, provenance):
        if source != [0]:
            continue
        assert len(tri) == 3
        faces.append(tuple(offset+i for i in tri))
        faces.append(tuple(offset+size+i for i in reversed(tri)))
        used_edges.update(tuple(sorted((i,j))) for i,j in zip(tri, tri[1:]+tri[:1]))
    assert used_edges and max(used_edges.values()) == 2
    for (i,j), count in used_edges.items():
        if count == 1:
            faces.append((offset+i, offset+j, offset+size+j, offset+size+i))


def perforations(facet, key, spec):
    pitch = spec['pitch']
    rows = pitch if key == 'A' else pitch*math.sqrt(3)/2
    sides = 20 if key == 'A' else 6
    radius = spec['opening']/2 if key == 'A' else spec['opening']/math.sqrt(3)
    outline = [radius*Vector((math.cos(a),math.sin(a)))
               for a in (2*math.pi*i/sides + (math.pi/6 if key == 'B' else 0) for i in range(sides))]
    lo, hi = (min(p.x for p in facet.boundary), max(p.x for p in facet.boundary))
    for j in range(math.floor(min(p.y for p in facet.boundary)/rows),
                   math.ceil(max(p.y for p in facet.boundary)/rows)+1):
        for i in range(math.floor(lo/pitch)-1, math.ceil(hi/pitch)+1):
            c = Vector(((i + (.5*(j % 2) if key == 'B' else 0))*pitch,j*rows))
            hole = [c+p for p in outline]
            if all(facet.contains(p, .012) for p in hole):
                yield hole


def wire_routes(inset, pitch, axis, phase):
    other = 1-axis
    for j in range(math.ceil(min(p[other] for p in inset)/pitch-phase),
                   math.floor(max(p[other] for p in inset)/pitch-phase)+1):
        fixed = (j+phase)*pitch
        hits = []
        for a,b in zip(inset,inset[1:]+inset[:1]):
            if min(a[other],b[other]) <= fixed < max(a[other],b[other]):
                hits.append(a[axis]+(b[axis]-a[axis])*(fixed-a[other])/(b[other]-a[other]))
        if len(hits) == 2:
            begin,end = sorted(hits)
            yield fixed,j,begin,end


def weave(facet, spec, vertices, faces):
    pitch, radius = spec['pitch'], spec['wire']/2
    rim = facet.inset(.014)
    solid_plate(facet, [rim], .002, .017, vertices, faces)
    routes = facet.inset(.011)
    for axis in (0,1):
        tangent = facet.u if axis == 0 else facet.v
        cross = facet.v if axis == 0 else facet.u
        for fixed,j,start,end in wire_routes(routes,pitch,axis,.25):
            samples = sorted(set([start,end] + [(k/8+.25)*pitch
                             for k in range(math.ceil((start/pitch-.25)*8),
                                            math.floor((end/pitch-.25)*8)+1)
                             if start < (k/8+.25)*pitch < end]))
            rings = []
            for x in samples:
                p = Vector((x,fixed) if axis == 0 else (fixed,x))
                amplitude = (-1)**(j+axis)*radius
                angle = math.pi*(x/pitch-.25)
                # Use true panel-normal displacement for the over/under centerline.
                normal = facet.n if facet.n.y > 0 else -facet.n
                center = facet.point(p, .009) + normal*(amplitude*math.cos(angle))
                slope = -amplitude*math.pi/pitch*math.sin(angle)
                section = (normal-tangent*slope).normalized()
                first = len(vertices)
                rings.append(tuple(range(first,first+8)))
                vertices.extend(center+radius*(cross*math.cos(theta)+section*math.sin(theta))
                                for theta in (math.tau*k/8 for k in range(8)))
            faces.extend([rings[0][::-1], rings[-1]])
            for a,b in zip(rings,rings[1:]):
                faces.extend((a[i],b[i],b[(i+1)%8],a[(i+1)%8]) for i in range(8))
    return rim


def design_mesh(facets, key):
    spec = DESIGNS[key]
    vertices, faces, patterns = [], [], []
    for facet in facets:
        if key == 'C':
            holes = [weave(facet,spec,vertices,faces)]
        else:
            holes = list(perforations(facet,key,spec))
            solid_plate(facet,holes,.002,.002+spec['thickness'],vertices,faces)
        patterns.append(holes)
    mesh = bpy.data.meshes.new('STEP 2.9 | '+spec['name'])
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    assert all(e.is_manifold for e in bm.edges), key
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    vertices = [v.co.copy() for v in mesh.vertices]
    mesh.calc_loop_triangles()
    tree = BVHTree.FromPolygons(vertices, [tuple(t.vertices) for t in mesh.loop_triangles], all_triangles=True)
    stats = {'facet_area_BU2':sum(polygon_area(f.boundary) for f in facets),
             'hole_count':sum(map(len,patterns)) if key != 'C' else None}
    if key == 'C':
        stats['periodic_open_fraction'] = (spec['opening']/spec['pitch'])**2
        # Across the finite panel, sample actual geometry along the local normal.
        opened = total = 0
        step = spec['pitch']/math.sqrt(73)
        for facet in facets:
            for i in range(math.floor(min(p.x for p in facet.boundary)/step),
                           math.ceil(max(p.x for p in facet.boundary)/step)):
                for j in range(math.floor(min(p.y for p in facet.boundary)/step),
                               math.ceil(max(p.y for p in facet.boundary)/step)):
                    p = Vector(((i+.37)*step,(j+.61)*step))
                    if facet.contains(p,0):
                        n = facet.n if facet.n.y > 0 else -facet.n
                        total += 1
                        opened += tree.ray_cast(facet.point(p,0)-n*.025,n,.050)[0] is None
        stats.update(open_fraction=opened/total, area_samples=total)
    else:
        cell_area = spec['pitch']**2*(math.sqrt(3)/2 if key=='B' else 1)
        area = sum(polygon_area(h) for holes in patterns for h in holes)
        stats.update(open_fraction=area/stats['facet_area_BU2'],
                     periodic_open_fraction=polygon_area(patterns[0][0])/cell_area)
    return mesh,tree,stats


def gates(mouth):
    vertices = mouth['v']
    return [BVHTree.FromPolygons(vertices, mouth['t'][i:i+2], all_triangles=True)
            for i in (0,2)]


def cast(tree, eye, direction, distance):
    point, _, _, distance = tree.ray_cast(eye,direction,distance)
    return (distance,tuple(point)) if point is not None else None


def trace(eye, target, blockers, gate_trees, inserts):
    delta = target-eye
    distance = delta.length
    direction = delta.normalized()
    crosses = [cast(t,eye,direction,distance) for t in gate_trees]
    # The original rear surface is interior. Require both crossings in order.
    via_mouth = all(crosses) and crosses[1][0] < crosses[0][0]-EPS
    fixed = old['ray'](blockers,eye,target)
    entry = {'target':tuple(target),'mouth_gates':crosses,'open_insert_control':bool(via_mouth and not fixed),'fixed_hits':fixed,'variants':{}}
    for key,tree in inserts.items():
        hit = cast(tree,eye,direction,distance)
        first = fixed[0] if fixed else None
        if hit and (first is None or hit[0] < first['distance']):
            first = {'part':'Mouth mesh '+key,'point':hit[1],'distance':hit[0]}
        entry['variants'][key] = {'first':first,
            'status':'blocked' if first else ('mouth' if via_mouth else 'clear_elsewhere')}
    return entry


def task_targets(paths, scale):
    result = {key: paths[key] for key in ('front','left45','right45','left90','right90')}
    mixer = base.CENTER+Vector((0,-536,-465))/scale
    # Fixed mock control locations on the same horizontal work surface. Coordinates
    # are offsets in nominal mm from STEP 2.8's mixer center, X across / Y depth.
    for name,x,y in (('faders',0,68),('knobs',0,-5),('display',0,-88)):
        result[name] = [mixer+Vector((x+dx,y+dy,0))/scale
                        for dx,dy in itertools.product(range(-136,137,17),range(-19,20,3))]
    return result


def measure(geo, blockers, gate_trees, inserts, scale):
    outputs = {}
    for size in previous.SIZES:
        body,spec = fit.anatomy(scale,size)
        outputs[str(size)] = {}
        for label,pose in POSES.items():
            eyes = previous.points(body,spec,scale,pose,geo)
            outputs[str(size)][label] = {}
            for side,data in eyes.items():
                e = data['eye']
                outputs[str(size)][label][side] = {
                    'pupil':tuple(e), 'fields':{name:[trace(e,q,blockers,gate_trees,inserts) for q in points]
                                 for name,points in task_targets(data['paths'],scale).items()}}
    return outputs


def angle_grid(geo, blockers, gate_trees, inserts, scale):
    body,spec = fit.anatomy(scale,590)
    grid = {}
    for label in ('neutral','lowered','head_down'):
        grid[label] = {}
        for side,data in previous.points(body,spec,scale,POSES[label],geo).items():
            eye = data['eye']
            rows = []
            for pitch in range(-80,21):
                row = []
                p = math.radians(pitch)
                for yaw in range(-100,101):
                    a = math.radians(yaw)
                    target = eye+5*Vector((math.sin(a)*math.cos(p),-math.cos(a)*math.cos(p),math.sin(p)))
                    row.append(trace(eye,target,blockers,gate_trees,inserts))
                rows.append(row)
            grid[label][side] = {key:[''.join({'mouth':'M','clear_elsewhere':'.','blocked':'#'}
                         [r['variants'][key]['status']] for r in row) for row in rows] for key in inserts}
            grid[label][side]['open_insert'] = [
                ''.join('M' if r['open_insert_control'] else '#' if r['fixed_hits'] else '.' for r in row)
                for row in rows]
    return {'yaw_deg':[-100,100],'elevation_deg':[-80,20],'step_deg':1,'maps':grid}


def line(collection, label, points, color, thickness):
    curve = bpy.data.curves.new(label,'CURVE')
    curve.dimensions = '3D'
    curve.bevel_depth = thickness
    spline = curve.splines.new('POLY')
    spline.points.add(len(points)-1)
    for p,v in zip(spline.points,points):
        p.co = (*v,1)
    obj = bpy.data.objects.new(label,curve)
    collection.objects.link(obj)
    obj.color = color


def guides(scene, key, measurements, support_positions):
    colors = {'mouth':(.10,.9,.36,1),'clear_elsewhere':(.90,.68,.12,1),'blocked':(.9,.10,.17,1)}
    for label,eyes in measurements.items():
        col = bpy.data.collections.new('Rays / pupils | '+label+' | 590 mm')
        scene.collection.children.link(col)
        col.hide_render = True
        col.hide_viewport = label != 'neutral'
        for side,info in eyes.items():
            eye = Vector(info['pupil'])
            for axis in range(3):
                arm = Vector(tuple(.033 if axis==i else 0 for i in range(3)))
                line(col,side+' pupil',(eye-arm,eye+arm),(.04,.85,.95,1),.006)
            for name,records in info['fields'].items():
                ids = {len(records)//2}
                for status in ('mouth','clear_elsewhere'):
                    candidates = [i for i,r in enumerate(records) if r['variants'][key]['status']==status]
                    if candidates:
                        ids.add(candidates[len(candidates)//2])
                for i in sorted(ids):
                    r = records[i]
                    state = r['variants'][key]
                    hit = state['first']
                    p = Vector(hit['point'] if hit else r['target'])
                    info_label = f"{side} {name} {i}: "+(hit['part'] if hit else state['status'])
                    line(col,info_label,(eye,p),colors[state['status']],.003)
                    if hit:
                        for axis in (0,2):
                            arm = Vector(tuple(.022 if axis==i else 0 for i in range(3)))
                            line(col,info_label+' hit',(p-arm,p+arm),colors['blocked'],.007)
    for option,pads in support_positions.items():
        col = bpy.data.collections.new('Support proxy | '+option)
        scene.collection.children.link(col)
        col.hide_viewport = col.hide_render = True
        for label,record in pads.items():
            c = Vector(record['center'])
            radius = record['radius_BU']
            for i,j in ((0,1),(0,2),(1,2)):
                poly = []
                for k in range(33):
                    a = math.tau*k/32
                    p = c.copy()
                    p[i] += radius*math.cos(a)
                    p[j] += radius*math.sin(a)
                    poly.append(p)
                line(col,label,poly,(.37,.77,1,1),.003)


def comparison_scenes(ref, meshes, results, supports):
    labels = {}
    material = bpy.data.materials.new('STEP 2.9 | opaque matte black')
    material.diffuse_color = (.012,.015,.018,1)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = material.diffuse_color
    bsdf.inputs['Roughness'].default_value = .76
    for key,mesh in meshes.items():
        scene = prior.clone(ref,'STEP 2.9 | '+key+' '+DESIGNS[key]['name'])
        labels[key] = scene.name
        obj = app.physical_objects(scene)[MOUTH]
        # The authored object and its transform stay available for mapping. Only
        # the data of this full-copy insert is replaced, in its own local space.
        local = mesh.copy()
        local.transform(obj.matrix_world.inverted())
        local.materials.append(material)
        obj.data = local
        obj['STEP 2.9'] = 'Comparison only. Physical opaque mesh and geometric holes.'
        for col in scene.collection.children:
            if 'fit guides' in col.name or 'candidate pose' in col.name:
                col.hide_viewport = col.hide_render = True
        guides(scene,key,results['590'],supports)
        scene['STEP 2.9 legend'] = 'Cyan pupils / green mouth / amber elsewhere / red first hit. Pose and support collections may be toggled.'
    return labels


def material_assignments(scene):
    return {name:(tuple(
        ((m.material.name,tuple(m.material.diffuse_color),m.material.use_nodes) if m.material else None)
        for m in obj.material_slots),tuple((p.material_index,p.use_smooth) for p in obj.data.polygons))
        for name,obj in app.physical_objects(scene).items() if name!=MOUTH}


def check_saved(labels, source_hash):
    bpy.ops.wm.open_mainfile(filepath=str(RESULT),load_ui=False)
    ref = bpy.data.scenes[REFERENCE]
    others = [bpy.data.scenes[name] for name in labels.values()]
    expected_materials = material_assignments(ref)
    for scene in others:
        assert material_assignments(scene)==expected_materials, scene.name
    for f in range(1,110):
        states = []
        for scene in [ref,*others]:
            bpy.context.window.scene = scene
            scene.frame_set(f)
            objects = app.physical_objects(scene)
            states.append(app.prev.step2.mesh_map({n:o for n,o in objects.items() if n!=MOUTH}))
        assert len(states[0])==32 and all(s==states[0] for s in states[1:]),f
    assert base.sha(SOURCE)==source_hash
    return {'unchanged_meshes':32,'frames':[1,109],'material_assignments_match':True,
            'source_sha256':source_hash}


def main():
    assert Path(bpy.data.filepath).resolve() == SOURCE
    source_hash = base.sha(SOURCE)
    ref = bpy.data.scenes[REFERENCE]
    geo = app.meshes(ref)
    mouth = geo[MOUTH]
    facets = [Facet([mouth['v'][i] for i in tri]) for tri in mouth['t'][:2]]
    mesh_data = {k:design_mesh(facets,k) for k in DESIGNS}
    for key,(_,_,stats) in mesh_data.items():
        print(key,stats,flush=True)
    gate_trees = gates(mouth)
    blockers = old['traces_index'](geo)
    blockers.pop(MOUTH)
    blockers.update({n:base.mesh_tree(m) for n,m in geo.items() if n.startswith('Tail02_')})
    trees = {key:v[1] for key,v in mesh_data.items()}
    # A positive control aimed down the physical bore of one interior hole.
    for key in ('A','B'):
        facet = facets[0]
        hole = list(perforations(facet,key,DESIGNS[key]))[100]
        center = sum(hole,Vector((0,0)))/len(hole)
        direction = facet.depth.normalized()
        assert cast(trees[key],facet.point(center,0)-direction*.03,direction,.06) is None
        land = facet.inset(.004)[0]
        assert cast(trees[key],facet.point(land,0)-direction*.03,direction,.06) is not None
    previous_data = json.loads((old['PREV']/'comparison.json').read_text())
    scale = previous_data['reference_mm_per_BU']
    results = measure(geo,blockers,gate_trees,trees,scale)
    grid = angle_grid(geo,blockers,gate_trees,trees,scale)
    old_internal = json.loads((STEP28/'analysis.json').read_text())['internal']
    boxes = fit.assign_bounds(geo)
    proxy_fit = {}
    for size in previous.SIZES:
        body,_ = fit.anatomy(scale,size)
        matrix = previous.pose_matrix(POSES['head_down'])
        proxy_fit[str(size)] = {p:old_internal[str(size)][p]['body_fixed'] for p in POSES if p!='head_down'}
        proxy_fit[str(size)]['head_down'] = app.contact(geo,boxes,body,matrix)
    labels = comparison_scenes(ref,{k:v[0] for k,v in mesh_data.items()},results,previous_data['supports'])
    bpy.context.window.scene = bpy.data.scenes[app.CURRENT]
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(RESULT),compress=True)
    protection = check_saved(labels,source_hash)
    data = {'designs':{k:DESIGNS[k]|v[2] for k,v in mesh_data.items()},'scale_reference_mm_per_BU':scale,
            'poses':POSES,'scenes':labels,'reference_pose_contacts':proxy_fit,'grid':grid,
            'task_rays':results,'support_proxies':previous_data['supports'],'protection':protection}
    # Compact text is reproducible; gzip mtime zero keeps it deterministic.
    import gzip
    (OUT/'analysis.json.gz').write_bytes(gzip.compress(json.dumps(data,separators=(',',':')).encode(),mtime=0))
    print('PASS: saved scenes, 32 fixed meshes x 109 frames and source hash',flush=True)


if __name__ == '__main__':
    main()

"""Cut only paired dome faces in the mask shadow, and test the installed weave."""
from collections import Counter, defaultdict, deque
import gzip
import itertools
import json
import math
from pathlib import Path
import runpy

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT = Path(__file__).resolve().parent
PREV = OUT.parent/'zard-head-phase2-step2-10-internal-vision'
s = runpy.run_path(str(PREV/'compare.py'))
old = s['s']
app, base, fit, prior, previous = (s[k] for k in ('app','base','fit','prior','previous'))
MOUTH, DOME, LAYER = s['MOUTH'],s['DOME'],s['LAYER']
SOURCE = s['RESULT']
RESULT = OUT/'zard-head-step2-11-dome-cutout-comparison.blend'
REF = s['C_SOURCE']
LABELS = {'A':'STEP 2.11 | A mouth shadow only',
          'B':'STEP 2.11 | B targeted mask shadow',
          'C':'STEP 2.11 | C segmented with ligaments'}
ARMOR = ('CentralArmor','RightWedgeArmor','LeftWedgeArmor')
MASK = (*ARMOR,'MouthFrame02','ChinArmor04','EyeL_OuterRing','EyeR_OuterRing',
        'EyeL_AnnularSupport','EyeR_AnnularSupport')
FACES = ('front','level_left45','level_right45','level_left90','level_right90',
         'faders','knobs','display')
POSES = {'neutral':s['ZERO'],'step210_A_590':(0,0,-.10,6,0),
         'lowered':old['POSES']['lowered'],'down20':s['DOWN'],
         'forward':old['POSES']['forward'],'raised':old['POSES']['raised']}


def boundary(face):
    return list(zip(face,face[1:]+face[:1]))


def poly_samples(vertices, ids, steps=5):
    a,*corners = (Vector(vertices[i]) for i in ids)
    for b,c in zip(corners,corners[1:]):
        for i in range(steps+1):
            for j in range(steps+1-i):
                yield a+(b-a)*(i/steps)+(c-a)*(j/steps)


def direction(yaw, elevation=0):
    a,e = map(math.radians,(yaw,elevation))
    return Vector((math.sin(a)*math.cos(e),math.cos(a)*math.cos(e),-math.sin(e)))


def combined(geo, names):
    vs,ts = [],[]
    for name in names:
        raw = geo[name]
        ts.extend(tuple(len(vs)+i for i in tri) for tri in raw['t'])
        vs.extend(raw['v'])
    return {'v':vs,'t':ts}


def covered(tree, point, inward, margin=.006):
    return tree.ray_cast(point-inward*5,inward,5-margin)[0] is not None


def face_indices():
    return {(row,col):row*base.SIDES+col for row in range(base.RINGS-1)
            for col in range(base.SIDES)}


def neighbors(cell):
    j,i = cell
    return ((j-1,i),(j+1,i),(j,(i-1)%base.SIDES),(j,(i+1)%base.SIDES))


def survey(geo, original, outer_faces, inner_faces):
    # Mouth footprint uses the two authored front triangles as a measurement
    # surface. Sight testing later uses the actual opaque strands, not this gate.
    mouth = original[MOUTH]
    mouth_tree = BVHTree.FromPolygons(mouth['v'],mouth['t'][:2],all_triangles=True)
    armor_tree = base.mesh_tree(combined(geo,MASK))
    total = base.mesh_tree(combined(geo|{'mouth_outline':{'v':mouth['v'],'t':mouth['t'][:2]}},
                                   (*MASK,'mouth_outline')))
    d = geo[DOME]['v']
    masks = {'mouth':set(),'armor':set(),'union':set()}
    for cell,i in face_indices().items():
        j,c = cell
        # Preserve the entire authored bottom rim strip and reject rear panels.
        if j==0 or max(d[k][1] for k in outer_faces[i]) > .55:
            continue
        points = [*poly_samples(d,outer_faces[i]),*poly_samples(d,inner_faces[i])]
        if any(all(covered(mouth_tree,p,direction(a,b)) for p in points)
               for a in (-25,0,25) for b in (-35,-45,-55)):
            masks['mouth'].add(cell)
        if all(covered(armor_tree,p,direction(0)) for p in points):
            masks['armor'].add(cell)
        # Also require the shadow from moderate front obliques and elevations.
        if all(covered(total,p,direction(a,b)) for a,b in ((0,0),(-20,0),(20,0),(0,-10),(0,10))
               for p in points):
            masks['union'].add(cell)
    masks['mouth'] &= masks['union']
    masks['armor'] &= masks['union']
    return masks


def structure_keep(geo, faces, eligible, plans):
    # These are geometric keepouts, since this model has no fastener design.
    parts = {n:base.mesh_tree(geo[n]) for n in (*MASK,base.RING)}
    vertices = geo[DOME]['v']
    centers = [Vector(p['center']) for p in plans.values()]
    keep = {}
    for cell in eligible:
        face = faces[face_indices()[cell]]
        points = list(poly_samples(vertices,face,steps=3))
        why = {n for n,tree in parts.items()
               if any(tree.find_nearest(p)[3] <= .040 for p in points)}
        if any((p-q).length <= .18 for q in centers for p in points):
            why.add('high_support_proxy_neighborhood')
        if why:
            keep[cell] = sorted(why)
    return keep


def under_rays(geo, source_owners, original, scale):
    fixed = s['trees'](geo)
    gate = old['gates'](original[MOUTH])
    weave = base.mesh_tree(geo[MOUTH])
    outer = s['dome_patches'](geo)['dome_outer']
    owners_by_tri = {tuple(t):i for t,i in zip(*source_owners)}
    cell_by_face = {i:c for c,i in face_indices().items()}
    usage = Counter()
    improvement = Counter()
    for size in previous.SIZES:
        for pose in POSES.values():
            for _,eye,fields in s['targets'](geo,size,scale,pose):
                for key in FACES:
                    for target in fields[key]:
                        r = s['ray'](eye,target,fixed,gate,weave)
                        dome = next((v for v in r['hits'] if v['part']=='dome_outer'),None)
                        if dome is None:
                            continue
                        face = owners_by_tri[tuple(outer['t'][dome['tri']])]
                        cell = cell_by_face.get(face)
                        if cell is None:
                            continue
                        usage[cell] += 1
                        fixed_hits = [h for h in r['hits'] if not h['part'].startswith('dome_')]
                        if not fixed_hits:
                            improvement[cell] += 1
    return usage,improvement


def connected(cells):
    left = set(cells)
    groups = []
    while left:
        component, pending = set(), [min(left)]
        while pending:
            p = pending.pop()
            if p in left:
                left.remove(p)
                component.add(p)
                pending.extend(neighbors(p))
        groups.append(component)
    return groups


def repair_corners(cells, wanted):
    cells = set(cells)
    # Opposite cuts meeting only at a vertex would leave a pinched shell.
    while True:
        drop = set()
        for j,i in tuple(cells):
            east = (i+1)%base.SIDES
            for dj in (-1,1):
                diagonal = (j+dj,east)
                if diagonal in cells and (j,east) not in cells and (j+dj,i) not in cells:
                    drop.add(min(((j,i),diagonal),key=lambda p:(wanted[p],p)))
        if not drop:
            return cells
        cells.difference_update(drop)


def retain_connections(cut, ranking):
    all_cells = set(face_indices())
    while True:
        attached = connected(all_cells-cut)
        main = max(attached,key=len)
        if len(attached)==1:
            return repair_corners(cut,ranking)
        detached = min((g for g in attached if g is not main),key=min)
        previous_cell = dict.fromkeys(detached)
        pending = deque(sorted(detached))
        while pending:
            cell = pending.popleft()
            if cell in main:
                break
            for neighbor in sorted(neighbors(cell),key=lambda p:(ranking[p],p)):
                if neighbor in all_cells and neighbor not in previous_cell:
                    previous_cell[neighbor] = cell
                    pending.append(neighbor)
        while cell is not None:
            cut.discard(cell)
            cell = previous_cell[cell]


def select(masks, usage, improved, keep):
    # Study only struck panels and an adjoining full-cell allowance. In A each
    # cell must also be behind the mouth in at least one surveyed down-angle.
    seen = {p for p in masks['union'] if usage[p]}
    want = seen | {q for p in seen for q in neighbors(p) if q in masks['union']}
    rating = Counter({p:10000*improved[p]+usage[p] for p in masks['union']})
    a = retain_connections(repair_corners(want & masks['mouth'],rating),rating)
    b = retain_connections(repair_corners(want,rating),rating)
    # Retain the whole two-row lower ligament, a two-cell center rib and
    # two-cell lateral ligaments. Preserve qualifying interface and pad zones.
    c = retain_connections(repair_corners({(j,i) for j,i in b if j>=2 and i not in (23,24,31,32,39,40)
                        and (j,i) not in keep},rating),rating)
    assert a and b-a and c and len(c)<len(b), (len(a),len(b),len(c))
    return {'A':a,'B':b,'C':c}


def build_cut(geo, faces, owners, cells, half):
    raw = geo[DOME]
    selected = {face_indices()[p] for p in cells}
    removed = selected | {p+half for p in selected}
    tags, triangles, original = [], [], []
    for t,i in zip(raw['t'],owners):
        if i in removed:
            continue
        triangles.append(t)
        original.append(i)
        tags.append('dome_outer' if i<half else 'dome_inner' if i<half*2 else 'dome_rim')
    perimeter = {}
    for i in sorted(selected):
        for a,b in boundary(faces[i]):
            edge = tuple(sorted((a,b)))
            if edge in perimeter:
                perimeter.pop(edge)
            else:
                perimeter[edge]=(a,b)
    for a,b in perimeter.values():
        triangles.extend(((a,b,b+LAYER),(a,b+LAYER,a+LAYER)))
        tags.extend(('dome_cut_edge',)*2)
        original.extend((None,None))
    ordered = sorted({i for t in triangles for i in t})
    new = {i:k for k,i in enumerate(ordered)}
    model = {'v':[raw['v'][i] for i in ordered],'t':[tuple(new[i] for i in t) for t in triangles]}
    audit = app.prev.step2.shell_metrics(model)
    assert not any(audit.values()),(audit,len(cells))
    components = vertex_components(model)
    assert components==1
    area = lambda tri:(Vector(raw['v'][tri[1]])-Vector(raw['v'][tri[0]])).cross(
                        Vector(raw['v'][tri[2]])-Vector(raw['v'][tri[0]])).length/2
    outer_area = sum(area(t) for t,i in zip(raw['t'],owners) if i in selected)
    total_area = sum(area(t) for t,i in zip(raw['t'],owners) if i<half)
    extent = list(zip(*(raw['v'][i] for p in selected for i in faces[p])))
    edge_length = sum((Vector(raw['v'][a])-Vector(raw['v'][b])).length for a,b in perimeter.values())
    reveal_gap = min((Vector(raw['v'][a])-Vector(raw['v'][a+LAYER])).length
                     for edge in perimeter.values() for a in edge)
    metrics = {'paired_cells':len(cells),'connected_openings':len(connected(cells)),
               'shell_components':components,'outer_area_removed_BU2':outer_area,
               'fraction_of_outer_area':outer_area/total_area,
               'outer_patch_bounds_BU':[[min(a),max(a)] for a in extent],
               'raw_edge_length_BU':edge_length,'minimum_paired_depth_at_edge_BU':reveal_gap,
               'topology':audit}
    return model,tags,original,list(perimeter.values()),metrics


def vertex_components(model):
    graph = defaultdict(set)
    for tri in model['t']:
        for a,b in boundary(tri):
            graph[a].add(b)
            graph[b].add(a)
    count = 0
    while graph:
        todo = [next(iter(graph))]
        count += 1
        while todo:
            todo.extend(graph.pop(todo.pop(),()))
    return count


def parts(geo, cut=None):
    result = {k:v for k,v in geo.items() if k not in (DOME,MOUTH)}
    if cut is None:
        return result | s['dome_patches'](geo)
    model,tags,*_ = cut
    for tag in dict.fromkeys(tags):
        result[tag] = {'v':model['v'],'t':[t for t,name in zip(model['t'],tags) if name==tag]}
    return result


def references(scene):
    raw = app.meshes(scene)
    current = bpy.data.scenes[old['REFERENCE']]
    authored = app.meshes(current)
    bpy.context.window.scene = scene
    scene.frame_set(1)
    obj = app.physical_objects(scene)[DOME]
    obj.data.calc_loop_triangles()
    faces = [tuple(p.vertices) for p in obj.data.polygons]
    half = (len(faces)-base.SIDES)//2
    assert all(set(i+LAYER for i in a)==set(b) for a,b in zip(faces[:half],faces[half:half*2]))
    owners = [t.polygon_index for t in obj.data.loop_triangles]
    assert raw[DOME]['t']==[tuple(t.vertices) for t in obj.data.loop_triangles]
    scale = json.loads((PREV/'summary.json').read_text())['scale_reference_mm_per_BU']
    return raw,authored,scale,faces,half,owners


def measure_all(base_geo, authored, scale, parts_map):
    gate = old['gates'](authored[MOUTH])
    weave = base.mesh_tree(base_geo[MOUTH])
    data, counts = {},{}
    for key,p in parts_map.items():
        fixed = {n:base.mesh_tree(g) for n,g in p.items()}
        data[key],counts[key] = {},{}
        for size in previous.SIZES:
            data[key][str(size)], counts[key][str(size)] = {},{}
            for label,pose in POSES.items():
                d = s['measure'](base_geo,size,scale,pose,fixed,gate,weave)
                data[key][str(size)][label] = d
                counts[key][str(size)][label] = {'woven':s['counts'](d,'status'),'open_insert':s['counts'](d,'ideal')}
    return data,counts


def outside(mask, width):
    queue = deque([0])
    seen = {0}
    while queue:
        p = queue.popleft()
        i,j = p%width,p//width
        for u,v in ((i-1,j),(i+1,j),(i,j-1),(i,j+1)):
            if 0<=u<width and 0<=v<width:
                k = v*width+u
                if not mask[k] and k not in seen:
                    seen.add(k)
                    queue.append(k)
    return seen


def silhouettes(geo, cuts):
    fixed = base.mesh_tree(combined(geo,[k for k in geo if k!=DOME]))
    shells = {'baseline':base.mesh_tree(geo[DOME])}|{k:base.mesh_tree(m[0]) for k,m in cuts.items()}
    center = Vector((0,1.2,-1.3))
    size = 161
    spans = 8
    result = {}
    views = [(a,0) for a in (0,20,-20,45,-45,90,-90,135,-135,180)]
    views += [(a,b) for a,b in ((0,35),(0,-35),(0,-55),(-25,-45),(25,-45))]
    for a,b in views:
        vec = direction(a,b)
        u = vec.cross(Vector((0,0,1))).normalized()
        v = u.cross(vec)
        masks = {k:[] for k in shells}
        for j,i in itertools.product(range(size),repeat=2):
            p = center+u*(spans*(i/(size-1)-.5))+v*(spans*(j/(size-1)-.5))-vec*10
            hit = fixed.ray_cast(p,vec,20)[0] is not None
            for key,tree in shells.items():
                masks[key].append(hit or tree.ray_cast(p,vec,20)[0] is not None)
        anchor = outside(masks['baseline'],size)
        result[f'{a}/{b}'] = {k:{'outer_outline_pixels_changed':len(outside(mask,size)^anchor),
                                 'interior_occupied_pixels_lost':sum(x and not y for x,y in zip(masks['baseline'],mask))}
                              for k,mask in masks.items() if k!='baseline'}
    return {'grid_side':size,'span_BU':spans,'frame':1,'yaw_elevation_deg':result}


def section_data(geo, parts_map):
    # The selected X planes cross the mask, dome, mouth and lower frame.
    names = (*ARMOR,'MouthFrame02','ChinArmor04',MOUTH,base.RING)
    output = {}
    for level in (0.0,.48,-.66):
        output[str(level)] = {}
        for key,ps in parts_map.items():
            sections = {n:base.section_segments(raw,0,level)
                        for n,raw in ({n:geo[n] for n in names} |
                                      {n:g for n,g in ps.items() if n.startswith('dome_')}).items()}
            output[str(level)][key] = sections
    return output


def make_scene(reference,key,geo,cut,scene_rays,part_map):
    scene = prior.clone(reference,LABELS[key])
    scene.frame_set(1)
    scene['review'] = 'STEP 2.11 dome machining study, comparison only; no strength or physical fit validation.'
    for col in list(scene.collection.children):
        if col.name.startswith(('Rays / pupils','Support proxy')):
            scene.collection.children.unlink(col)
    objects = app.physical_objects(scene)
    # Keep the static weave data linked. Only the candidate domes are authored.
    objects[MOUTH].data = app.physical_objects(reference)[MOUTH].data
    obj = objects[DOME]
    source = obj.data
    model,tags,owners,perimeter,metrics = cut
    inv = obj.matrix_world.inverted()
    mesh = bpy.data.meshes.new('STEP 2.11 | '+key+' dome with paired openings')
    mesh.from_pydata([inv@Vector(v) for v in model['v']],[],model['t'])
    for material in source.materials:
        mesh.materials.append(material)
    for polygon,i in zip(mesh.polygons,owners):
        if i is not None:
            polygon.material_index = source.polygons[i].material_index
            polygon.use_smooth = source.polygons[i].use_smooth
    mesh.update()
    obj.data = mesh
    scene['paired_grid_cells_removed'] = metrics['paired_cells']
    col = bpy.data.collections.new('STEP 2.11 | dome opening outline')
    scene.collection.children.link(col)
    col.hide_render = True
    for a,b in perimeter:
        for offset,color in ((0,(.99,.28,.12,1)),(LAYER,(.83,.52,.11,1))):
            p,q = (geo[DOME]['v'][v+offset] for v in (a,b))
            old['line'](col,f'Cut boundary {a}-{b} / {offset}',(p,q),color,.005)
    # Use STEP 2.10 collision markers against the actual remaining parts.
    overlay_parts = part_map|{'woven_insert':geo[MOUTH]}
    s['add_pose_and_hits'](scene,scene_rays,overlay_parts)
    for collection in scene.collection.children:
        if collection.name.startswith('STEP 2.10 | pupils'):
            collection.hide_viewport = True
    scene['legend'] = 'Object colors: orange opened perimeter; optional prior-style cyan pupils, red/green rays, purple later surfaces.'
    return scene


def verify(cuts, initial_hash):
    bpy.ops.wm.open_mainfile(filepath=str(RESULT),load_ui=False)
    ref = bpy.data.scenes[REF]
    scenes = [ref]+[bpy.data.scenes[n] for n in LABELS.values()]
    targets = [app.physical_objects(scene) for scene in scenes]
    comparison_mats = old['material_assignments'](ref)
    for scene,objs,key in zip(scenes[1:],targets[1:],LABELS):
        assert {n:x for n,x in old['material_assignments'](scene).items() if n!=DOME} == {
            n:x for n,x in comparison_mats.items() if n!=DOME}
        assert objs[MOUTH].data.materials[0]==targets[0][MOUTH].data.materials[0]
        bpy.context.window.scene = scene
        scene.frame_set(1)
        mesh = base.mesh_data(objs[DOME],bpy.context.evaluated_depsgraph_get())
        expected = cuts[key][0]
        assert mesh['t']==expected['t']
        assert max(math.dist(a,b) for a,b in zip(mesh['v'],expected['v']))<1e-5
        assert objs[DOME].data.materials[0]==targets[0][DOME].data.materials[0]
    for i in range(1,110):
        states = []
        transforms = []
        for scene,objs in zip(scenes,targets):
            bpy.context.window.scene = scene
            scene.frame_set(i)
            dg = bpy.context.evaluated_depsgraph_get()
            assert not objs[MOUTH].modifiers and not objs[MOUTH].data.shape_keys
            states.append(app.prev.step2.mesh_map({n:o for n,o in objs.items()
                          if n!=DOME and (n!=MOUTH or i in (1,109))}))
            transforms.append([objs[n].evaluated_get(dg).matrix_world.copy() for n in (MOUTH,DOME)])
        assert states.count(states[0])==len(states),i
        assert transforms.count(transforms[0])==len(transforms),i
    assert base.sha(SOURCE)==initial_hash
    return {'source_sha256':initial_hash,'frames':[1,109],'non_dome_meshes':32,
            'cut_meshes_match':True,'weave_endpoint_mesh_and_all_transforms_match':True}


def main():
    assert Path(bpy.data.filepath).resolve()==SOURCE
    sha = base.sha(SOURCE)
    ref = bpy.data.scenes[REF]
    geo,authored,scale,faces,half,owners = references(ref)
    patches = survey(geo,authored,faces[:half],faces[half:half*2])
    usage,improvement = under_rays(geo,(geo[DOME]['t'],owners),authored,scale)
    pre = json.loads((PREV/'summary.json').read_text())
    pads = pre['support_layouts_590'][pre['selected_support_layout']]
    keep = structure_keep(geo,faces,patches['union'],pads)
    cells = select(patches,usage,improvement,keep)
    cut = {key:build_cut(geo,faces,owners,cells[key],half) for key in LABELS}
    for key,c in cut.items():
        print(key,c[-1],flush=True)
    masks = silhouettes(geo,cut)
    print('Silhouette changes',[(view,{k:z['outer_outline_pixels_changed'] for k,z in r.items()})
                               for view,r in masks['yaw_elevation_deg'].items()],flush=True)
    assert not any(z['outer_outline_pixels_changed'] for r in masks['yaw_elevation_deg'].values() for z in r.values())
    pmap = {'baseline':parts(geo)}|{k:parts(geo,v) for k,v in cut.items()}
    raw,counts = measure_all(geo,authored,scale,pmap)
    # Earlier review scenes are available in their own immutable files.
    # Keep this deliverable focused and small enough for direct Git storage.
    for scene in list(bpy.data.scenes):
        if scene.name not in (REF,app.CURRENT):
            bpy.data.scenes.remove(scene)
    for k in LABELS:
        make_scene(ref,k,geo,cut[k],raw[k]['590']['neutral'],pmap[k])
    bpy.context.window.scene = bpy.data.scenes[app.CURRENT]
    bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(RESULT),compress=True)
    protection = verify(cut,sha)
    summary = {'scale_reference_mm_per_BU':scale,'poses':POSES,'counts':counts,'scenes':LABELS,
               'cuts':{k:c[-1]|{'cells':sorted(cells[k]),'keepout_cells_cut':sorted(cells[k]&keep.keys())}
                       for k,c in cut.items()},'coverage':{k:sorted(v) for k,v in patches.items()},
               'keepouts':[{'cell':k,'parts':v} for k,v in sorted(keep.items())],
               'ray_demand':[{'cell':k,'outer_strikes':n,'otherwise_clear':improvement[k]} for k,n in sorted(usage.items())],
               'silhouette':masks,'protection':protection,
               'hit_ranges':{k:s['hit_ranges'](raw[k]['590']['neutral']) for k in raw}}
    for name,data in (('rays',raw),('sections',section_data(geo,pmap))):
        (OUT/(name+'.json.gz')).write_bytes(gzip.compress(json.dumps(data,separators=(',',':')).encode(),mtime=0))
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print('PASS: verified source, candidate mesh installations, materials, silhouette samples and 109 protected frames',flush=True)


if __name__=='__main__':
    main()

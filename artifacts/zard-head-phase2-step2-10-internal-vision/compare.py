"""Measure independent STEP 2.10 variants on the installed STEP 2.9 woven insert."""
from collections import Counter, defaultdict
import gzip
import itertools
import json
import math
from pathlib import Path
import runpy

import bmesh
import bpy
from mathutils import Vector

OUT = Path(__file__).resolve().parent
PREV = OUT.parent/'zard-head-phase2-step2-9-mouth-vision'
SOURCE = PREV/'zard-head-step2-9-mouth-vision-comparison.blend'
RESULT = OUT/'zard-head-step2-10-internal-vision-comparison.blend'
s = runpy.run_path(str(PREV/'compare.py'))
app, base, fit, previous, prior = (s[k] for k in ('app','base','fit','previous','prior'))
MOUTH, DOME = s['MOUTH'], base.DOME
LAYER = base.RINGS*base.SIDES+1
C_SOURCE = 'STEP 2.9 | C Woven black mesh'
LABELS = {
    'A':'STEP 2.10 | A pupil placement',
    'B':'STEP 2.10 | B inner dome relief',
    'C':'STEP 2.10 | C high support relocation',
    'ideal':'STEP 2.10 | ideal open mouth control',
}
ZERO = previous.ZERO
DOWN = s['POSES']['head_down']
SIDES = ('left45','right45','left90','right90')


def dome_patches(geo):
    raw = geo[DOME]
    parts = {name:[] for name in ('dome_outer','dome_inner','dome_rim')}
    for tri in raw['t']:
        name = 'dome_outer' if max(tri)<LAYER else 'dome_inner' if min(tri)>=LAYER else 'dome_rim'
        parts[name].append(tri)
    return {key:{'v':raw['v'],'t':tris} for key,tris in parts.items()}


def trees(geo):
    return {key:base.mesh_tree(raw) for key,raw in (
        {k:v for k,v in geo.items() if k not in (DOME,MOUTH)} | dome_patches(geo)).items()}


def ray(eye, target, fixed, gate, weave):
    delta = target-eye
    direction = delta.normalized()
    limit = delta.length
    hits = []
    for part,index in fixed.items():
        p,normal,tri,distance = index.ray_cast(eye,direction,limit)
        if p is not None:
            hits.append({'part':part,'p':tuple(p),'normal':tuple(normal),'tri':tri,'d':distance})
    hits.sort(key=lambda hit:(round(hit['d'],8),hit['part']))
    p,normal,tri,distance = weave.ray_cast(eye,direction,limit)
    woven = {'part':'woven_insert','p':tuple(p),'normal':tuple(normal),'tri':tri,'d':distance} if p is not None else None
    stack = sorted([*hits,*([woven] if woven else [])], key=lambda h:(round(h['d'],8),h['part']))
    crossings = [s['cast'](index,eye,direction,limit) for index in gate]
    via = bool(all(crossings) and crossings[1][0] < crossings[0][0]-1e-5)
    def status(blocked):
        return 'blocked' if blocked else 'mouth' if via else 'elsewhere'
    return {'target':tuple(target),'hits':stack,'mouth_gates':crossings,
            'status':status(stack),'ideal':status(hits)}


def targets(geo, size, scale, pose, compact=False):
    body,spec = fit.anatomy(scale,size)
    for side,record in previous.points(body,spec,scale,pose,geo).items():
        eye = record['eye']
        fields = s['task_targets'](record['paths'],scale)
        for name,angle in zip(SIDES,(-45,45,-90,90)):
            a = math.radians(angle+pose[4])
            fields['level_'+name] = [eye+5*Vector((math.sin(a),-math.cos(a),0))]
        if compact:
            fields = {k:[v[i] for i in (36,110,184)] if len(v)==221 else [v[len(v)//2]]
                      for k,v in fields.items()}
        yield side,eye,fields


def measure(geo, size, scale, pose, fixed, gate, weave, compact=False):
    return {side:{'pupil':tuple(eye),'fields':{
        field:[ray(eye,v,fixed,gate,weave) for v in points] for field,points in fields.items()}}
        for side,eye,fields in targets(geo,size,scale,pose,compact)}


def counts(data, mode):
    return {field:dict(Counter(r[mode] for d in data.values() for r in d['fields'][field]))
            for field in data['R']['fields']}


def score(data):
    c = counts(data,'status')
    stage = c['front'].get('mouth',0)+c['front'].get('elsewhere',0)
    level = sum(sum(c['level_'+n].get(k,0) for k in ('mouth','elsewhere')) for n in SIDES)
    work = [c[n].get('mouth',0) for n in ('faders','knobs','display')]
    return stage,level,min(work),sum(work)


def normalized_pose(pose):
    return sum((v/d)**2 for v,d in zip(pose,(.1,.15,.15,12,12)))


def envelope(geo, original):
    # Compact conservative insert for fit sweeps. Apertures remain in ray BVH.
    vertices, triangles = [],[]
    source = original[MOUTH]
    for t in source['t'][:2]:
        f = s['Facet']([source['v'][i] for i in t])
        offset = len(vertices)
        vertices.extend(tuple(f.point(v,d)) for d in (-.002,.020) for v in f.boundary)
        triangles.extend(tuple(offset+i for i in tri) for tri in (
            (0,1,2),(5,4,3),(0,3,4),(0,4,1),(1,4,5),(1,5,2),(2,5,3),(2,3,0)))
    return geo | {MOUTH:{'v':vertices,'t':triangles}}


def contacts(geo, size, scale, pose, boxes=None):
    body,_ = fit.anatomy(scale,size)
    return {name:sorted(parts) for name,parts in app.contact(
        geo,boxes or fit.assign_bounds(geo),body,previous.pose_matrix(pose)).items()}


def placement(geo, fit_geo, size, scale, fixed, gate, weave):
    poses = set(s['POSES'].values()) | set(itertools.product(
        (0,),(-.15,0,.11),(-.20,-.10,0,.15),(-6,0,6,12),(0,)))
    boxes = fit.assign_bounds(fit_geo)
    shortlist, records = [],[]
    for pose in sorted(poses):
        collisions = contacts(fit_geo,size,scale,pose,boxes)
        coarse = score(measure(geo,size,scale,pose,fixed,gate,weave,True))
        records.append({'pose':pose,'contacts':collisions,'coarse_score':coarse})
        if not collisions:
            shortlist.append((pose,coarse))
    shortlist.sort(key=lambda r:(tuple(-v for v in r[1]),normalized_pose(r[0]),r[0]))
    chosen_poses = list(dict.fromkeys([ZERO,*[p for p,_ in shortlist[:14]]]))
    full = [{'pose':p,'score':score(measure(geo,size,scale,p,fixed,gate,weave)),
             'contacts':contacts(fit_geo,size,scale,p,boxes)} for p in chosen_poses]
    selected = min((r for r in full if not r['contacts']),
                   key=lambda r:(tuple(-v for v in r['score']),normalized_pose(r['pose']),r['pose']))
    return {'grid':records,'full_shortlist':full,'selected':selected}


def relief(geo, baseline):
    samples = [Vector(h['p']) for eye in baseline.values() for rays in eye['fields'].values()
               for r in rays for h in r['hits'] if h['part']=='dome_inner']
    raw = geo[DOME]
    assert len(raw['v']) == 2*LAYER and samples
    vertices = list(raw['v'])
    displacements = []
    for i in range(base.SIDES,LAYER):
        inner,outer = Vector(raw['v'][i+LAYER]),Vector(raw['v'][i])
        distance = min((inner-q).length for q in samples)
        t = max(0,1-distance/.24)
        if t == 0:
            continue
        weight = .20*t*t*(3-2*t)
        v = inner.lerp(outer,weight)
        vertices[i+LAYER] = tuple(v)
        displacements.append(((v-inner).length,(v-outer).length,(inner-outer).length))
    changed = {'v':vertices,'t':raw['t']}
    audit = app.prev.step2.shell_metrics(changed)
    assert audit['boundary_edges']==0 and audit['invalid_edges']==0
    assert audit['nonadjacent_triangle_intersections']==0
    assert displacements
    return changed, {'moved':len(displacements),'max_shift_BU':max(x[0] for x in displacements),
                      'min_paired_gap_BU':min(x[1] for x in displacements),
                      'min_retained_ratio':min(x[1]/x[2] for x in displacements),
                      'max_removed_fraction':max(1-x[1]/x[2] for x in displacements),
                      'topology':audit}


def pad_mesh(p, radius):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm,subdivisions=3,radius=radius)
    bm.verts.index_update()
    vs = [tuple(v.co+Vector(p)) for v in bm.verts]
    ts = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    assert all(len(t)==3 for t in ts)
    return {'v':vs,'t':ts}


def pad_layouts(geo, size, scale, plans):
    body,_ = fit.anatomy(scale,size)
    trees_fixed = app.MeshTrees(geo)
    result = {}
    for name,group in plans.items():
        result[name] = {}
        for label,p in group.items():
            tree = base.mesh_tree(pad_mesh(p['center'],p['radius_BU']))
            margin,part,_ = fit.ball_helmet(trees_fixed,Vector(p['center']),p['radius_BU'])
            result[name][label] = {'center':p['center'],'radius_BU':p['radius_BU'],
                'surface_margin_BU':margin,'nearest_part':part,
                'intersections':{n:len(overlap) for n,v in trees_fixed.items()
                                 if (overlap:=tree.overlap(v))},
                'neutral_anatomy':fit.person_ball(body,Vector(p['center']),p['radius_BU'])}
    return result


def hit_ranges(data):
    grouped = defaultdict(list)
    for eye in data.values():
        for field,records in eye['fields'].items():
            for r in records:
                for i,h in enumerate(r['hits']):
                    grouped[field,h['part']].append((i,h))
    output = {}
    for (field,part),rows in grouped.items():
        points = [h['p'] for _,h in rows]
        output.setdefault(field,{})[part] = {
            'hits':len(rows),'first':sum(i==0 for i,_ in rows),
            'triangles':sorted({h['tri'] for _,h in rows}),
            'bounds_BU':[[min(v),max(v)] for v in zip(*points)]}
    return output


def add_mesh(collection, name, geo, color):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(geo['v'],[],geo['t'])
    mesh.update()
    obj = bpy.data.objects.new(name,mesh)
    collection.objects.link(obj)
    obj.color = color
    return obj


def add_pose_and_hits(scene, data, show, ideal=False):
    markers = bpy.data.collections.new('STEP 2.10 | pupils and first hits')
    scene.collection.children.link(markers)
    markers.hide_render = True
    later = bpy.data.collections.new('STEP 2.10 | subsequent hits and affected faces')
    scene.collection.children.link(later)
    later.hide_render = True
    later.hide_viewport = True
    colors = {'blocked':(.90,.12,.23,1),'mouth':(.15,.90,.50,1),'elsewhere':(.97,.70,.10,1)}
    cyan, purple = (.05,.78,.93,1),(.78,.45,.95,1)
    sizes = {'front':(0,4,8),'faders':(36,110,184),'knobs':(36,110,184),'display':(36,110,184)}
    for side,info in data.items():
        eye = Vector(info['pupil'])
        add_mesh(markers,side+' pupil',pad_mesh(eye,.025),cyan)
        for field,rows in info['fields'].items():
            if field in SIDES:
                continue
            for index in sizes.get(field,(0,)):
                r = rows[index]
                stack = [v for v in r['hits'] if not ideal or v['part']!='woven_insert']
                first = stack[0] if stack else None
                color = colors[r['ideal' if ideal else 'status']]
                name = f'{side} {field} [{index}]'
                stop = Vector(first['p'] if first else r['target'])
                s['line'](markers,name+(' | '+first['part'] if first else ''),(eye,stop),color,.004)
                if first:
                    add_mesh(markers,name+' | first '+first['part'],pad_mesh(stop,.014),color)
                for rank,h in enumerate(stack[1:],2):
                    p = Vector(h['p'])
                    add_mesh(later,f'{name} | {rank} {h["part"]}',pad_mesh(p,.011),purple)
                for h in stack:
                    triangles = show.get(h['part'])
                    if triangles is None:
                        continue
                    ids = triangles['t'][h['tri']]
                    shift = Vector(h['normal'])*.0015
                    poly = [Vector(triangles['v'][i])+shift for i in (*ids,ids[0])]
                    s['line'](later,name+' | face '+h['part'],poly,purple,.003)


def build_scene(reference, key, data, geo, pose, scale, pads):
    scene = prior.clone(reference,LABELS[key])
    scene.frame_set(1)
    scene['review'] = 'STEP 2.10 independent study; uncalibrated virtual anatomy, comparison only.'
    scene['pose_BU_deg'] = list(pose)
    for col in list(scene.collection.children):
        if col.name.startswith(('Rays / pupils','Support proxy')):
            scene.collection.children.unlink(col)
    objects = app.physical_objects(scene)
    if key=='B':
        obj = objects[DOME]
        inv = obj.matrix_world.inverted()
        for i in range(LAYER+base.SIDES,len(geo[DOME]['v'])):
            obj.data.vertices[i].co = inv@Vector(geo[DOME]['v'][i])
        obj.data.update()
    if key=='C':
        col = bpy.data.collections.new('STEP 2.10 | relocated pad proxies')
        scene.collection.children.link(col)
        for n,raw in pads.items():
            add_mesh(col,n,raw,(.08,.58,.8,1))
    if key=='ideal':
        objects[MOUTH].hide_render = objects[MOUTH].hide_viewport = True
    parent_collections = {col.name for col in scene.collection.children}
    anatomy,_ = fit.anatomy(scale,590)
    app.add_guides(scene,590,anatomy,app.prev.headset(anatomy,scale),previous.pose_matrix(pose))
    proxy = next(col for col in scene.collection.children if col.name not in parent_collections)
    proxy.name = 'STEP 2.10 | 590 mm anatomy and IEM proxies'
    proxy.hide_viewport = proxy.hide_render = True
    parts = {n:m for n,m in geo.items() if n!=DOME} | dome_patches(geo)
    parts['woven_insert'] = parts[MOUTH]
    # Face witness overlay is sparse; JSON covers all triangles and bounds.
    add_pose_and_hits(scene,data,parts,key=='ideal')
    scene['legend'] = 'Object colors: cyan pupils; red first collision; purple later hits and faces; green mouth; amber elsewhere.'
    return scene


def pad_name(obj):
    # Blender can suffix an object name with a numeric duplicate index.
    head,_,suffix = obj.name.rpartition('.')
    return head if suffix.isdecimal() else obj.name


def check_saved(expected, sha):
    bpy.ops.wm.open_mainfile(filepath=str(RESULT),load_ui=False)
    source = bpy.data.scenes[C_SOURCE]
    scenes = {k:bpy.data.scenes[n] for k,n in LABELS.items()}
    options = [source,*scenes.values()]
    objects = {scene.name:app.physical_objects(scene) for scene in options}
    assert len(objects[source.name]) == 33
    ref_mats = s['material_assignments'](source)
    insert_mat = objects[source.name][MOUTH].data.materials[0]
    for scene in scenes.values():
        assert s['material_assignments'](scene)==ref_mats
        assert objects[scene.name][MOUTH].data.materials[0] == insert_mat
    ideal_insert = objects[scenes['ideal'].name][MOUTH]
    assert ideal_insert.hide_viewport and ideal_insert.hide_render
    # Evaluate the stored geometry of the saved hidden insert in memory.
    ideal_insert.hide_viewport = False
    inserts = [objects[scene.name][MOUTH] for scene in options]
    assert all(not o.modifiers and not o.data.shape_keys and not o.data.animation_data for o in inserts)
    # The weave is a large static mesh. Compare evaluated geometry at both end
    # frames, and compare evaluated transforms at every frame in between.
    dome_inverse_at_rest = None
    for frame in range(1,110):
        snapshots = []
        transforms = []
        reference_dome = None
        for scene,insert in zip(options,inserts):
            bpy.context.window.scene = scene
            scene.frame_set(frame)
            active = objects[scene.name]
            selected = active if frame in (1,109) else {n:o for n,o in active.items() if n!=MOUTH}
            snapshots.append(app.prev.step2.mesh_map(selected))
            dg = bpy.context.evaluated_depsgraph_get()
            transforms.append(insert.evaluated_get(dg).matrix_world.copy())
            if scene == source:
                reference_dome = active[DOME].evaluated_get(dg).matrix_world.copy()
        if frame == 1:
            dome_inverse_at_rest = reference_dome.inverted()
        dome_motion = reference_dome @ dome_inverse_at_rest
        assert transforms.count(transforms[0])==len(transforms)
        original = snapshots[0]
        for key,actual in zip(LABELS,snapshots[1:]):
            assert actual.keys()==original.keys()
            for name,model in actual.items():
                if name==DOME and key=='B':
                    assert model['v'][:LAYER+base.SIDES]==original[name]['v'][:LAYER+base.SIDES]
                    assert model['t']==original[name]['t']
                    assert max(math.dist(a,dome_motion@Vector(b))
                               for a,b in zip(model['v'],expected['B'][DOME]['v'])) < 1e-5, frame
                else:
                    assert model==original[name],(key,name,frame)
    ideal_insert.hide_viewport = True
    bpy.context.window.scene = scenes['C']
    scenes['C'].frame_set(1)
    installed = {pad_name(o):base.mesh_data(o,bpy.context.evaluated_depsgraph_get())
                 for o in scenes['C'].objects if o.name.startswith('STEP 2.10 pad ')}
    assert installed.keys()==expected['pads'].keys()
    for name,raw in installed.items():
        assert raw['t']==expected['pads'][name]['t']
        assert max(math.dist(a,b) for a,b in zip(raw['v'],expected['pads'][name]['v'])) < 1e-6
    assert base.sha(SOURCE)==sha
    return {'source_sha256':sha,'frames':[1,109],'fixed_meshes':33,'B_inner_dome_only':True,
            'C_pad_geometry_matches':True,'material_assignments_match':True}


def main():
    assert Path(bpy.data.filepath).resolve()==SOURCE
    source_sha = base.sha(SOURCE)
    source = bpy.data.scenes[C_SOURCE]
    geo = app.meshes(source)
    original = app.meshes(bpy.data.scenes[s['REFERENCE']])
    fit_geo = envelope(geo,original)
    scale = json.loads((s['old']['PREV']/'comparison.json').read_text())['reference_mm_per_BU']
    weave = base.mesh_tree(geo[MOUTH])
    gate = s['gates'](original[MOUTH])
    fixed = trees(geo)
    neutral = measure(geo,590,scale,ZERO,fixed,gate,weave)
    changed_dome, relief_stats = relief(geo,neutral)
    B = geo | {DOME:changed_dome}
    plans = json.loads((s['old']['PREV']/'comparison.json').read_text())['supports']
    layout_trials = pad_layouts(fit_geo,590,scale,plans)
    chosen = min(layout_trials,key=lambda key:sum(len(p['neutral_anatomy'])+len(p['intersections'])
                                                  for p in layout_trials[key].values()))
    pads = {'STEP 2.10 pad '+n:pad_mesh(p['center'],p['radius_BU']) for n,p in plans[chosen].items()}
    C = geo | pads
    variants = {'baseline':geo,'A':geo,'B':B,'C':C}
    indices = {'baseline':fixed,'A':fixed,'B':trees(B),'C':trees(C)}
    outcomes, ranges, search, motions, all_rays, fits = {},{},{},{},{},{}
    for size in previous.SIZES:
        key = str(size)
        search[key] = placement(geo,fit_geo,size,scale,fixed,gate,weave)
        A = tuple(search[key]['selected']['pose'])
        print(size, A, search[key]['selected']['score'],flush=True)
        fits[key],outcomes[key],ranges[key],all_rays[key],motions[key]={},{},{},{},{}
        for k,g in variants.items():
            pose = A if k=='A' else ZERO
            assembly = envelope(g,original)
            boxes = fit.assign_bounds(assembly)
            d = measure(g,size,scale,pose,indices[k],gate,weave)
            all_rays[key][k] = d
            outcomes[key][k] = {'pose':pose,'woven':counts(d,'status'),'ideal':counts(d,'ideal')}
            ranges[key][k] = hit_ranges(d)
            fits[key][k] = contacts(assembly,size,scale,pose,boxes)
            motion_stop = A if k=='A' else DOWN
            rows = []
            for i in range(13):
                q = tuple(i*x/12 for x in motion_stop)
                sampled = measure(g,size,scale,q,indices[k],gate,weave)
                rows.append({'t':i/12,'pose':q,'contacts':contacts(assembly,size,scale,q,boxes),
                             'woven':counts(sampled,'status'),'ideal':counts(sampled,'ideal')})
            motions[key][k] = rows
        common = measure(geo,size,scale,DOWN,fixed,gate,weave)
        outcomes[key]['baseline_down20']={'pose':DOWN,'woven':counts(common,'status'),'ideal':counts(common,'ideal')}
    for k in LABELS:
        key = 'baseline' if k=='ideal' else k
        build_scene(source,k,all_rays['590'][key],variants[key],outcomes['590'][key]['pose'],scale,pads)
    bpy.context.window.scene = bpy.data.scenes[app.CURRENT]
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(RESULT),compress=True)
    protection = check_saved({'B':B,'pads':pads},source_sha)
    data = {'scale_reference_mm_per_BU':scale,'counts':outcomes,'static_fit':fits,'motions':motions,
            'selected_support_layout':chosen,'support_layouts_590':layout_trials,'relief':relief_stats,
            'placement_search':search,'hit_ranges':ranges,'protection':protection,'scenes':LABELS}
    (OUT/'summary.json').write_text(json.dumps(data,indent=2)+'\n')
    (OUT/'rays.json.gz').write_bytes(gzip.compress(json.dumps(all_rays,separators=(',',':')).encode(),mtime=0))
    print('PASS: authorized comparison changes, 109-frame exterior verification',flush=True)


if __name__=='__main__':
    main()

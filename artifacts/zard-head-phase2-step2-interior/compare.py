"""Create a two-scene Blender review and rerun the Step 1.5 proxy checks."""
from collections import Counter
import importlib.util
import json
from pathlib import Path

import bpy
from mathutils import Vector

OUT = Path(__file__).resolve().parent
PREVIOUS = OUT.parent/'zard-head-phase2-step1-5-earphone-fit'
spec = importlib.util.spec_from_file_location('step15', PREVIOUS/'measure.py')
step15 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step15)
step1 = step15.step1
CHIN, DOME = 'ChinArmor04', step1.DOME


def mesh_map(objects):
    dg = bpy.context.evaluated_depsgraph_get()
    return {name:step1.mesh_data(o,dg) for name,o in objects.items()}


def smooth_edge(value):
    t = min(1,max(0,value))
    return t*t*(3-2*t)


def interior_chin(obj):
    # Faces 0–7 are the authored exterior. The remaining triangles form the
    # internal closure fan that ends at control 10 (Closure).
    base = obj.data
    assert list(obj['control_ids'])[-1] == 'Closure'
    exterior = [list(p.vertices) for p in list(base.polygons)[:8]]
    assert all(10 not in f for f in exterior)
    assert all(10 in p.vertices for p in list(base.polygons)[8:])
    mesh = bpy.data.meshes.new('STEP2 - exterior facets / open interior study')
    mesh.from_pydata([tuple(v.co) for v in list(base.vertices)[:10]],[],exterior)
    for mat in base.materials:
        mesh.materials.append(mat)
    for src,dst in zip(base.polygons,mesh.polygons):
        dst.material_index=src.material_index
        dst.use_smooth=src.use_smooth
    mesh.update()
    obj.data=mesh
    obj['STEP2'] = 'Eight exterior facets preserved. Closure fan omitted for clearance study; open surface.'


def interior_dome(obj):
    # The approved dome has matching outer/inner grids and a bottom rim.
    # Only ear-side inner vertices move. Retain 35% or more of each original
    # paired-vector separation; this is not a minimum normal thickness.
    obj.data = obj.data.copy()
    vertices = obj.data.vertices
    layer = step1.RINGS*step1.SIDES+1
    assert len(vertices) == 2*layer
    changes=[]
    for i in range(layer):
        inner=vertices[i+layer]
        x,y,z=inner.co
        side=smooth_edge((abs(x)-.63)/.22)
        front_back=smooth_edge((.45-abs(y-1.02))/.24)
        vertical=smooth_edge((.40-abs(z+.44))/.22)
        delta=(vertices[i].co-inner.co)*(.65*side*front_back*vertical)
        if delta.length>1e-8:
            inner.co+=delta
            changes.append((i,delta.length,(vertices[i].co-inner.co).length))
    assert changes
    obj.data.update()
    obj['STEP2'] = 'Side-only inner ear relief. Exterior grid fixed. Wall margins are uncalibrated.'
    return {'moved_inner_vertices':len(changes),'maximum_shift_BU':max(x[1] for x in changes),
            'minimum_paired_separation_of_moved_vertices_BU':min(x[2] for x in changes)}


def active_objects(scene,names=None):
    candidates={o.name:o for o in scene.objects if o.type=='MESH'}
    if names is None:
        return candidates
    result={}
    for name in names:
        matches=[o for n,o in candidates.items() if n==name or n.startswith(name+'.')]
        assert len(matches)==1,(name,[o.name for o in matches])
        result[name]=matches[0]
    return result


def shell_metrics(mesh):
    edge_uses={}
    for tri in mesh['t']:
        for a,b in zip(tri,tri[1:]+tri[:1]):
            edge_uses.setdefault(tuple(sorted((a,b))),[]).append((a,b))
    boundary=sum(len(e)==1 for e in edge_uses.values())
    invalid=sum(len(e)>2 or (len(e)==2 and e[0]!=e[1][::-1]) for e in edge_uses.values())
    tree=step1.mesh_tree(mesh)
    self_hits=sum(i<j and not set(mesh['t'][i]).intersection(mesh['t'][j]) for i,j in tree.overlap(tree))
    return {'boundary_edges':boundary,'invalid_edges':invalid,'nonadjacent_triangle_intersections':self_hits}


def counts(paths, part=None):
    out={}
    for n,rows in paths.items():
        out[n]={'poses':len(rows)}
        for group in ('body','with_IEM'):
            out[n][group]=sum(any((part is None or part in targets) for targets in e[group].values()) for e in rows)
    return out


def hits_count(route):
    return sum(r['shell_margin_BU']<0 for r in route['samples'])


def study(meshes, scale):
    trees={n:step1.mesh_tree(m) for n,m in meshes.items()}
    boxes=step15.assign_bounds(meshes)
    identity=step1.rotate((0,0,0))
    out={}
    for size in step15.SIZES:
        parts,_=step15.anatomy(scale,size)
        ears,buds,_=step15.ears(meshes,trees,parts,scale,identity)
        paths=step15.paths(meshes,boxes,parts,buds)
        out[str(size)]={
            'entry':counts(paths),'chin_only_entry':counts(paths,CHIN),
            'body_obstructions_by_part':{style:dict(Counter(part for row in rows
                for part in sorted({p for targets in row['body'].values() for p in targets})))
                for style,rows in paths.items()},
            'static_chin':{n:step1.solid_test(meshes[CHIN],*parts[n],identity) for n in ('neck','jaw')},
            'static_dome':{n:step1.solid_test(meshes[DOME],*p,identity)
                for n,p in (parts|{f'IEM_{n}':p for n,p in buds.items()}).items()
                if n in ('nose','ear_L','ear_R','IEM_L','IEM_R')},
            'finger_obstructions':{side:{n:{p:hits_count(r) for p,r in digits.items()}
                    for n,digits in data['finger_paths'].items()} for side,data in ears.items()},
            'from_below':{label:[{'t':r['t'],'body':bool(r['body']),'IEM':bool(r['with_IEM']),
                         'chin':any(CHIN in v for v in r['body'].values())} for r in records]
                         for label,records in paths.items()}}
    return out


def main():
    assert Path(bpy.data.filepath).resolve() == step1.BASE.resolve()
    assert step1.sha(step1.BASE)==step1.BASE_SHA
    base=bpy.context.scene
    base.name='01 Current approved exterior'
    base.frame_set(1)
    base_objects=active_objects(base)
    original=mesh_map(base_objects)
    scale=json.loads((PREVIOUS/'measurements.json').read_text())['hypothesis_mm_per_BU']
    bpy.ops.scene.new(type='FULL_COPY')
    candidate=bpy.context.scene
    candidate.name='02 Interior candidate - review only'
    candidate.frame_set(1)
    objects=active_objects(candidate,original)
    assert all(objects[n]!=o for n,o in base_objects.items())
    assert mesh_map(objects)==original
    interior_chin(objects[CHIN])
    reduction=interior_dome(objects[DOME])
    bpy.context.view_layer.update()
    edited=mesh_map(objects)
    assert all(edited[n]==m for n,m in original.items() if n not in (CHIN,DOME))
    layer=step1.RINGS*step1.SIDES+1
    assert edited[CHIN]['v']==original[CHIN]['v'][:10]
    assert edited[CHIN]['t']==original[CHIN]['t'][:8]
    assert edited[DOME]['v'][:layer]==original[DOME]['v'][:layer]
    assert edited[DOME]['t']==original[DOME]['t']
    topology={n:shell_metrics(edited[n]) for n in (CHIN,DOME)}
    assert not any(t['invalid_edges'] or t['nonadjacent_triangle_intersections'] for t in topology.values())
    assert topology[DOME]['boundary_edges']==0
    visibility_mode=base_objects[CHIN].hide_get()
    assert not visibility_mode
    for scene,obj_map in ((base,base_objects),(candidate,objects)):
        bpy.context.window.scene=scene
        for name in step1.GUIDES:
            obj_map[name].hide_set(True)
        scene['review_scope']='STEP 2 / frame 1 / uncalibrated clearance comparison'
        scene['reference_sha256']=step1.BASE_SHA
    guide_parts,_=step15.anatomy(scale,590)
    for scene in (base,candidate):
        bpy.context.window.scene=scene
        guide_collection=bpy.data.collections.new(f'{scene.name[:2]} | 590 mm fit guides')
        scene.collection.children.link(guide_collection)
        for name,(center,radii) in guide_parts.items():
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=24,location=center)
            marker=bpy.context.object
            marker.name=f'STEP2 | {name}'
            marker.scale=radii
            for collection in list(marker.users_collection):
                collection.objects.unlink(marker)
            guide_collection.objects.link(marker)
            marker.display_type='WIRE'
            marker.hide_render=True
        guide_collection.hide_viewport=True
        for o in scene.objects:
            if any(o.name==name or o.name.startswith(name+'.') for name in step1.GUIDES):
                o.hide_render=True
    filtered=lambda data:{n:m for n,m in data.items() if n not in step1.GUIDES}
    report={'baseline_sha256':step1.BASE_SHA,'hypothesis_mm_per_BU':scale,'dome':reduction,
            'candidate_topology':topology,'unchanged_frame1_meshes':len(original)-2,
            'current':study(filtered(original),scale),'candidate':study(filtered(edited),scale)}
    # Diagrams use the same sections and original position in both panels.
    guide,_=step15.anatomy(scale,590)
    results={}
    for label,meshes in (('current',original),('candidate',edited)):
        results[label]={n:{'median':step1.section_segments(meshes[n],0,.001),
                           'ear':step1.section_segments(meshes[n],2,guide['ear_R'][0].z-3/scale),
                           'underside':step1.section_segments(meshes[n],2,-1.60)}
                         for n in (CHIN,DOME,step1.RING,'RightWedgeArmor','LeftWedgeArmor','CentralArmor')}
    report['sections']=results
    report['guides_590_BU']={n:step1.vector_list(p) for n,p in guide.items()}
    bpy.context.window.scene=base
    assert mesh_map(base_objects)==original
    bpy.context.preferences.filepaths.save_version=0
    blend=OUT/'zard-head-step2-interior-comparison.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(blend),load_ui=False)
    for scene,expect in ((bpy.data.scenes[base_name],data) for base_name,data in
            (('01 Current approved exterior',original),('02 Interior candidate - review only',edited))):
        bpy.context.window.scene=scene
        assert mesh_map(active_objects(scene,original))==expect
    assert step1.sha(step1.BASE)==step1.BASE_SHA
    (OUT/'comparison.json').write_text(json.dumps(report,separators=(',',':'))+'\n')
    print('PASS: both saved scenes reloaded; original and fixed exterior geometry verified')


if __name__=='__main__':
    main()

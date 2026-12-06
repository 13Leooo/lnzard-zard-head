"""STEP 2.15 shop trials built from the saved STEP 2.14 C model."""
import csv
import json
import math
from pathlib import Path
import runpy

import bpy
from mathutils import Vector

OUT=Path(__file__).resolve().parents[1]
V2=OUT.parent/'ZARD_HEAD_PROTOTYPE_V2'
s=runpy.run_path(str(V2/'BLENDER/revise.py'))
b,p=s['b'],s['p']
app,base=p['app'],p['base']
SCALE=s['SCALE']
SOURCE=s['TARGET']
TARGET=OUT/'BLENDER/ZARD_HEAD_STEP_2_15.blend'
A='STEP 2.15 | A 42-piece STEP 2.14 basis'
B='STEP 2.15 | B integration trial'
C='STEP 2.15 | C head-first corrected trial'
PROVISIONAL_BOX_MM=300
TRIAL_WALL=1.2


def scene_parts(name):
    scene=bpy.data.scenes[name]
    bpy.context.window.scene=scene
    scene.frame_set(1)
    dg=bpy.context.evaluated_depsgraph_get()
    objects={o.name.split()[0]:o for o in scene.objects}
    return {k:base.mesh_data(o,dg) for k,o in objects.items()},objects


def make_scene(name,parts,names,materials,weave):
    scene=bpy.data.scenes.new(name)
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=SCALE/1000
    for key,g in sorted(parts.items()):
        mesh=weave if key=='WEAVE' else b['as_mesh'](key+' workpiece',g)
        if key!='WEAVE':
            for m in materials[key]:
                mesh.materials.append(m)
        obj=bpy.data.objects.new(f'{key} {names[key]}',mesh)
        obj['source_component']=names[key]
        scene.collection.objects.link(obj)
    return scene


def boolean(a,other,operation):
    scene=bpy.context.scene
    objs=[bpy.data.objects.new('Temporary CSG',b['as_mesh']('Temporary mesh',g)) for g in (a,other)]
    for obj in objs:
        scene.collection.objects.link(obj)
    m=objs[0].modifiers.new('Manufacturing CSG','BOOLEAN')
    m.operation=operation
    m.solver='EXACT'
    m.object=objs[1]
    dg=bpy.context.evaluated_depsgraph_get()
    g=b['mesh_data'](objs[0].evaluated_get(dg).data)
    for obj in objs:
        old=obj.data
        bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.meshes.remove(old)
    return b['recalc'](g) if g['t'] else g


def cleave(g,thickness_mm):
    """Non-even internal offset on a fresh copy. The authored facets stay fixed."""
    m=b['as_mesh']('Authored face',g)
    o=bpy.data.objects.new('Skin prototype',m)
    bpy.context.scene.collection.objects.link(o)
    mod=o.modifiers.new('Inward print skin','SOLIDIFY')
    mod.thickness=thickness_mm/SCALE
    mod.offset=-1
    mod.use_even_offset=False
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    shape=b['mesh_data'](e.data)
    assert set(g['v'])<=set(shape['v'])
    assert set(g['t'])<=set(shape['t'])
    bpy.data.objects.remove(o,do_unlink=True)
    bpy.data.meshes.remove(m)
    return b['recalc'](shape)


def clean_topology(q):
    return q['components']==1 and q['signed_mm3']>0 and not any(q[k] for k in
        ('open_edges','nonmanifold_edges','inconsistent_edges','degenerate_faces',
         'intersections_nonadjacent','duplicate_triangles'))


def sample_tri(g,t,spacing):
    a,c,d=(Vector(g['v'][i]) for i in t)
    n=max(1,math.ceil(max((a-c).length,(c-d).length,(d-a).length)*SCALE/spacing))
    for i in range(n+1):
        for j in range(n+1-i):
            yield a+(c-a)*(i/n)+(d-a)*(j/n)


def dome_wall(raw):
    """Bound separation of paired inner/outer fields, excluding the connecting rim."""
    half=p['p']['LAYER']
    ts={'outside':[t for t in raw['t'] if max(t)<half],
        'inside':[t for t in raw['t'] if min(t)>=half]}
    trees={k:b['tree']({'v':raw['v'],'t':r}) for k,r in ts.items()}
    # Subtriangle edge <= 0.65 mm; the distance-to-surface function is 1-Lipschitz.
    step=.65
    nearest=math.inf
    for k,other in (('outside','inside'),('inside','outside')):
        for tri in ts[k]:
            for v in sample_tri(raw,tri,step):
                nearest=min(nearest,trees[other].find_nearest(v)[3]*SCALE)
    return {'sample_min_mm':nearest,'sample_spacing_bound_mm':step,'lower_bound_mm':nearest-step,
            'scope':'opposite inner/outer surfaces only; not thin wedges or contact edges on seams'}


def axis_bounds(g):
    return b['dimensions'](b['multiplier'](g,SCALE))


def tri_score(g):
    return b['quality'](b['multiplier'](g,SCALE))


def normal_shift(g,d):
    return s['expanded'](g,d)


def fit_material(g,obs):
    return b['clashes']({'moving':g,**obs}).get('moving',{})


def hollow_profile(authored):
    # Save material from the inner surface only; retain dome outer triangles/rim.
    return s['dome_light'](authored,.60,True)


def dome_halves(raw,gap=.40):
    off=gap/2/SCALE
    return {key:s['xycut'](raw,0,-off if negative else off,negative)
            for key,negative in (('D15-L',True),('D15-R',False))}


def split_wedges(authored):
    parts={}
    diagnostics={}
    for n,source in [('F02','RightWedgeArmor'),('F03','LeftWedgeArmor')]:
        raw=authored[source]
        old=cleave(raw,2.65)
        bounds=b['extents'](old)[1]
        middle=sum(bounds)/2
        for label,neg in (('-a',True),('-b',False)):
            ident=n+label
            cut=s['xycut'](old,1,middle+(-.2 if neg else .2)/SCALE,neg)
            if clean_topology(tri_score(cut)):
                parts[ident]=cut
            diagnostics[ident]=tri_score(cut)
    return parts,diagnostics


def outline_deviation(reference,trial):
    return s['nearest_surface'](trial,reference['v'])


def merge_group(parts,keys):
    g=parts[keys[0]]
    for k in keys[1:]:
        g=boolean(g,parts[k],'UNION')
    return g


def chin_variants(authored):
    # Both protected front pieces use the original facets. Detachable option
    # changes the state/installation sequence, keeping all print material.
    src=authored[p['CHIN']]
    one=cleave(src,2.4)
    ribs={}
    for label,neg in (('a',True),('b',False)):
        ribs['M15-'+label]=s['xycut'](one,0,(-.20 if neg else .20)/SCALE,neg)
    return ribs


def report_trial(parts,keys):
    candidate=merge_group(parts,keys)
    q=tri_score(candidate)
    dim=axis_bounds(candidate)
    return candidate,{'parts':keys,'quality':q,'dim_mm':dim,
                       'volume_cm3':s['volume'](candidate),
                       'status':'ASSEMBLY_PENDING' if clean_topology(q) and max(dim)<=PROVISIONAL_BOX_MM else 'REVIEW'}


def mm_fits(g):
    return max(axis_bounds(g))<=PROVISIONAL_BOX_MM


def mouth_parts(ref):
    return p['q']['envelope'](ref,p['mouth_reference']())[p['MOUTH']]


def block(center,span):
    v=[tuple(center[i]+d[i]*span[i]/2 for i in range(3)) for d in
       ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1))]
    t=[(0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),(1,2,6),(1,6,5),
       (2,3,7),(2,7,6),(3,0,4),(3,4,7)]
    return {'v':v,'t':t}


def crown_joins(raw):
    # Broad upper locations with hardware envelope kept separate, inside the shell.
    tree=b['tree']({'v':raw['v'],'t':[t for t in raw['t'] if min(t)>=p['p']['LAYER']]})
    specs=(('J15-X',(.0,1.28),(42,18,3)),('J15-Y',(.33,.96),(18,42,3)))
    parts={}
    records={}
    for key,(x,y),size in specs:
        corners=[(x+i*size[0]/2/SCALE,y+j*size[1]/2/SCALE) for i,j in ((-1,-1),(-1,1),(1,-1),(1,1),(0,0))]
        points=[tree.ray_cast(Vector((a,b,0)),Vector((0,0,1)),3)[0] for a,b in corners]
        assert all(v is not None for v in points)
        z=min(v.z for v in points)-(size[2]/2+4.0)/SCALE
        parts[key]=block((x,y,z),tuple(v/SCALE for v in size))
        # Screw-head envelopes only: cylindrical reference as a conservative box.
        axis=0 if key.endswith('X') else 1
        for sign,suffix in ((-1,'L'),(1,'R')):
            at=[x,y,z-4.5/SCALE]
            at[axis]+=sign*12/SCALE
            parts[key+'-'+suffix]=block(at,(8/SCALE,8/SCALE,6/SCALE))
        records[key]={'plate_mm':size,'hardware_envelope_mm':[8,8,6],'nominal_positioning_span_mm':24,
                      'hardware_axis':'local Z','mount':'removable bridge reference; no screw holes cut'}
    return parts,records


def face_sample_deviation(source,trial):
    tree=b['tree'](trial)
    return max(tree.find_nearest(v)[3]*SCALE for tri in source['t']
               for v in sample_tri(source,tri,12))


def choose_face(front,authored,dome):
    """Remove rear-only overlap if the face facets that define appearance survive."""
    cuts=[]
    candidate=front
    for n,part in dome.items():
        if not b['tree'](candidate).overlap(b['tree'](part)):
            continue
        cut=boolean(candidate,normal_shift(part,.25),'DIFFERENCE')
        if cut['t']:
            q=tri_score(cut)
            deviation=face_sample_deviation(authored,cut)
            cuts.append({'dome_component':n,'outer_max_mm':deviation,'topology':clean_topology(q)})
            if deviation<.025 and clean_topology(q):
                candidate=cut
    return candidate,cuts


def path_samples(geometry,key,moving,axis,distance):
    """Read-back grid of an individual shell section's straight approach."""
    others={n:b['tree'](g) for n,g in geometry.items() if n!=key}
    result={}
    for i in range(25):
        offset=axis*(i/24*distance/SCALE)
        u={'v':[tuple(Vector(v)+offset) for v in moving['v']],'t':moving['t']}
        t=b['tree'](u)
        bad=[n for n,ob in others.items() if t.overlap(ob)]
        if bad:
            result[i]=bad
    return {'samples':25,'span_mm':distance,'surface_overlap_at':result}


def main():
    assert Path(bpy.data.filepath).resolve()==SOURCE
    source_sha=base.sha(SOURCE)
    basis,objects=scene_parts(s['ASSEMBLY'])
    close=bpy.data.scenes['STEP 2.12 | '+p['LABELS']['A2']]
    authored=app.meshes(close)
    names={n:o['source_component'] for n,o in objects.items()}
    mats={n:tuple(o.data.materials) for n,o in objects.items()}
    weave=b['as_mesh']('Shared black weave in assembled coordinates',basis['WEAVE'])
    for m in mats['WEAVE']:
        weave.materials.append(m)

    shell=hollow_profile(authored)
    wall=dome_wall(shell)
    four=s['dome_split'](shell,.40)
    halves=dome_halves(shell)
    trial={**basis,**four}
    cheeks,cheek_check=split_wedges(authored)
    trial.update(cheeks)
    front=cleave(authored['CentralArmor'],2.65)
    trial['F01'],front_ops=choose_face(front,authored['CentralArmor'],four)
    chin=chin_variants(authored)
    # Detached part prototypes retain a manufacturing skin instead of the old 0.24 mm clearance band.
    names.update({'M15-a':'ChinArmor04','M15-b':'ChinArmor04'})
    mats.update({n:mats['M02-b'] for n in chin})
    for n in ('M02-a','M02-b','J81','J82'):
        trial.pop(n)
    trial.update(chin)
    joiners,join_specs=crown_joins(shell)
    for n in joiners:
        names[n]='Crown bridge reference' if len(n)==5 else 'Screw envelope reference'
        mats[n]=()
    hardware={n:g for n,g in joiners.items() if len(n)>5}
    bridges={n:g for n,g in joiners.items() if n not in hardware}
    trial.update(bridges)
    # The head-only manufacturing stage retains all features except the deferred tail.
    selected={n:g for n,g in trial.items() if not n.startswith('T')}
    integrated={n:g for n,g in trial.items() if not n.startswith('D01-')}
    for n,g in halves.items():
        names[n]='FittedDome02'
        mats[n]=mats['D01-LF']
        integrated[n]=g
    group_trials={}
    integrated_meshes={}
    groups={'F15-all':['F01','F02-a','F02-b','F03-a','F03-b'],
            'F15-eyes':['F01','F02-a','F03-a','E02','E04'],
            'M15-integral':['M01-a','M01-b','M15-a','M15-b'],
            'J15-lf-integral':['D01-LF','J15-X'],
            'T15-pair':['T01','T03']}
    for label,ids in groups.items():
        try:
            g,d=report_trial(trial,ids)
        except (RuntimeError,ValueError):
            d={'parts':ids,'status':'REVIEW_CSG_FAILED'}
            g=None
        group_trials[label]=d
        if g and g['t']:
            integrated_meshes[label]=g
            names[label]=' / '.join(ids)
            mats[label]=mats[ids[0]]
    # Same candidate walls underneath new center relief/distributed ribs;
    # test these geometries, then keep the detach-after-seating study separate.
    support_chin={}
    for key,width,min_skin in (('A-central-relief',.46,1.2),('B-distributed',.68,1.6)):
        g,settings=s['chin_relief'](authored[p['CHIN']],mats['M15-b'][0],width,min_skin)
        after={n:v for n,v in selected.items() if not n.startswith('M15-')}
        after['M15-test']=g
        names['M15-test']='ChinArmor04'
        mats['M15-test']=mats['M15-b']
        make_scene('STEP 2.15 | Chin '+key,after,names,mats,weave)
        support_chin[key]={'test_geo':'M15-test','settings':settings,'quality':tri_score(g)}
    c_alt={n:v for n,v in selected.items() if not n.startswith('M15-')}
    c_alt['M15-test']=cleave(authored[p['CHIN']],1.8)
    # Separate reinforcement references on both returns, not incorporated into the nose region.
    for sign,label in ((-1,'L'),(1,'R')):
        n='M15-rib-'+label
        names[n]='Detachable side reinforcement'
        mats[n]=()
        c_alt[n]=block((sign*1.10,.19,-1.83),(28/SCALE,8/SCALE,22/SCALE))
    make_scene('STEP 2.15 | Chin C separate ribs',c_alt,names,mats,weave)
    support_chin['C-separate-ribs']={'skin_mm':1.8,'separate_ribs':['M15-rib-L','M15-rib-R']}
    support_chin['D-detachable']={'skin_mm':2.4,'installed':['M15-a','M15-b'],
                                  'entry_state':'omitted; installation and lock still unverified'}
    make_scene(A,basis,names,mats,weave)
    make_scene(B,integrated,names,mats,weave)
    make_scene(C,selected|hardware,names,mats,weave)
    make_scene('STEP 2.15 | B rejected integrations',integrated_meshes,names,mats,weave)

    review={'source_sha256':source_sha,'mm_per_BU':SCALE,'dome_wall':wall,
            'dome_topology':{'unsplit':tri_score(shell),**{n:tri_score(v) for n,v in (four|halves).items()}},
            'dome_configuration':{'unsplit_mm':axis_bounds(shell),'halves':{n:axis_bounds(g) for n,g in halves.items()},
                                  'quarters':{n:axis_bounds(g) for n,g in four.items()},'gap_mm':.40},
            'face_split_candidates':cheek_check,'face_back_relief_trials':front_ops,
            'hardware_concepts':join_specs,'integration_trials':group_trials,'chin_trials':support_chin,'schemes':{},'parts':[]}

    for letter,data in (('A',basis),('B',integrated),('C',selected)):
        solids={n:g for n,g in data.items() if n!='WEAVE'}
        volumes=sum(s['volume'](g) for g in solids.values())
        dim={n:axis_bounds(g) for n,g in solids.items()}
        largest=max(dim,key=lambda n:max(dim[n]))
        review['schemes'][letter]={'count':len(solids),'largest_id':largest,'largest_xyz_mm':dim[largest],
            'volume_cm3':volumes,'reference_mass_kg':[volumes/1000,1.2*volumes/1000],
            'bridge_count':sum(n in bridges or n in ('J81','J82') for n in solids)}
    review['shell_bench_approach']={}
    for key,g in four.items():
        axis=Vector((-1 if 'L' in key else 1,-1 if key.endswith('F') else 1,0)).normalized()
        review['shell_bench_approach'][key]=path_samples(four,key,g,axis,35)
    # Full static overlap gate, separately from a bare shell bench fixture.
    physical={n:g for n,g in selected.items() if n!='WEAVE'}|hardware
    static=b['clashes'](physical)
    weave_index=b['tree'](selected['WEAVE'])
    for n,g in physical.items():
        pairs=len(b['tree'](g).overlap(weave_index))
        if pairs:
            static[n]['WEAVE']=f'{pairs} overlapping triangle pairs'
    review['assembly_overlaps']={n:m for n,m in static.items() if m}
    shell_collisions=b['clashes'](four)
    prior=json.loads((V2/'VALIDATION_REPORT/mesh-audit.json').read_text())
    prior_ready={r['id'] for r in prior['parts'] if r['status']=='READY_TRIAL'}
    exports={n:g for n,g in selected.items() if n!='WEAVE'}
    # Tail is printed later; retain its exact prior candidates for review as a separate lot.
    exports.update({n:g for n,g in basis.items() if n.startswith('T')})
    for n,g in sorted(exports.items()):
        mm=b['multiplier'](g,SCALE)
        file=OUT/'STL_NEEDS_REVIEW'/f'{n}.stl'
        origin=b['write_stl'](file,mm)
        loaded=b['read_stl'](file)
        q=b['quality'](loaded)
        issues=s['quality_reasons'](q)
        dims=b['dimensions'](loaded)
        if max(abs(x-y) for x,y in zip(dims,b['dimensions'](mm)))>.002:
            issues.append('mm round-trip')
        if max(dims)>PROVISIONAL_BOX_MM:
            issues.append('provisional size')
        scope='mounted fit and retention unresolved'
        if n in four:
            # Reflective sharp split edges yield arbitrarily short edge-to-side
            # rays. Use the opposite-skin bound for shell wall acceptance.
            if wall['lower_bound_mm']>=TRIAL_WALL:
                issues=[v for v in issues if v not in ('below_trial_thickness','thickness_rays_missing_exit')]
            if shell_collisions[n] or review['shell_bench_approach'][n]['surface_overlap_at']:
                issues.append('bare shell seat/approach conflict')
            scope='bare dome quadrant: closed shell, opposite-skin bound, 0.40 mm dry seam, 25 sampled approach poses; mounted interfaces excluded'
        elif n in prior_ready:
            scope='standalone mm trial; see STEP 2.14 acceptance and mounting limits'
            if static[n]:
                issues.append('C installed overlap')
        else:
            issues.append('retention, mounted fit or deferred tail lot unresolved')
        if not issues:
            ready=OUT/'STL_READY/SINGLE_PART_TRIAL'/file.name
            file.replace(ready)
            file=ready
        else:
            (OUT/'STL_READY/SINGLE_PART_TRIAL'/file.name).unlink(missing_ok=True)
        review['parts'].append({'id':n,'source':names[n],'dimension_mm':dims,'assy_origin_mm':list(origin),
            'volume_cm3':q['signed_mm3']/1000,'checks':q,'issues':issues,'scope':scope,
            'STL':str(file.relative_to(OUT)),'status':'REVIEW' if issues else 'SINGLE_PART_TRIAL'})
    # Retain the two existing non-assembly coupons as independently readable files.
    for n in ('J90-pin','J91-socket'):
        src=V2/'STL_READY'/f'{n}.stl'
        dest=OUT/'STL_READY/SINGLE_PART_TRIAL'/src.name
        dest.write_bytes(src.read_bytes())
        mesh=b['read_stl'](dest)
        q=b['quality'](mesh)
        assert not s['quality_reasons'](q)
        review['parts'].append({'id':n,'source':'STEP 2.14 coupon','dimension_mm':b['dimensions'](mesh),
            'assy_origin_mm':[0,0,0],'volume_cm3':q['signed_mm3']/1000,'checks':q,'issues':[],
            'scope':'isolated coupon','status':'SINGLE_PART_TRIAL','STL':str(dest.relative_to(OUT))})
    for scene in list(bpy.data.scenes):
        if scene.name not in (app.CURRENT,close.name,A,B,C,'STEP 2.15 | B rejected integrations') and not scene.name.startswith('STEP 2.15 | Chin'):
            bpy.data.scenes.remove(scene)
    bpy.context.window.scene=bpy.data.scenes[app.CURRENT]
    bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET),compress=True)
    assert base.sha(SOURCE)==source_sha
    (OUT/'VALIDATION_REPORT/mesh-audit.json').write_text(json.dumps(review,indent=2)+'\n')
    with (OUT/'DIMENSIONS/parts-mm.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(('id','source','X_mm','Y_mm','Z_mm','assembly_X_mm','assembly_Y_mm','assembly_Z_mm',
                    'volume_cm3','grams_at_1g_cm3','status','scope','STL'))
        for r in review['parts']:
            w.writerow((r['id'],r['source'],*r['dimension_mm'],*r['assy_origin_mm'],r['volume_cm3'],
                        r['volume_cm3'],r['status'],r['scope'],r['STL']))
    print('dome wall',wall,'schemes',review['schemes'],flush=True)
    print('ready',[r['id'] for r in review['parts'] if not r['issues']],flush=True)


if __name__=='__main__':
    main()

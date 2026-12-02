"""STEP 2.12 virtual wearability; dimensions are uncalibrated."""
from collections import Counter
import gzip
import itertools
import json
import math
from pathlib import Path
import runpy

import bpy
from mathutils import Matrix, Vector

OUT = Path(__file__).resolve().parent
PREV = OUT.parent/'zard-head-phase2-step2-11-dome-cutout'
p = runpy.run_path(str(PREV/'compare.py'))
q = p['s']
app,base,fit,previous,prior = (p[k] for k in ('app','base','fit','previous','prior'))
SOURCE = p['RESULT']
TARGET = OUT/'zard-head-step2-12-wearability-comparison.blend'
REF, DOME, MOUTH = (p[k] for k in ('REF','DOME','MOUTH'))
CHIN, RING = 'ChinArmor04',base.RING
SIZES = (560,580,590,600)
LAYER = p['LAYER']
LABELS = {'A':'A insertion | inner chin and released ring',
          'A2':'A2 insertion | inner chin and stock ring',
          'B':'B retention | adjustable crown and temples',
          'C1':'C1 IEM | inner ear clearance',
          'C2':'C2 IEM | removable internal cassette',
          'C3':'C3 IEM | put IEM on first',
          'integrated':'Integrated | released harness and pre-worn IEM'}
LEGACY = {'rear_pitch':(.0,.60,22,0,0,0),'mild':(.10,.82,12,8,0,0)}
SEAT = (0,0,0,0,0)
SAMPLES = 121
CABLE_RADIUS_MM = 1.8


def shift_mesh(raw, m):
    return {'v':[tuple(m@Vector(v)) for v in raw['v']],'t':raw['t']}


def without(meshes,key):
    return {n:g for n,g in meshes.items() if n!=key}


def local_boxes(meshes):
    return {n:(Vector(b['min']),Vector(b['max'])) for n,b in fit.assign_bounds(meshes).items()}


def separation(p,q):
    return math.sqrt(sum(max(0,max(l-u2,l2-u))**2 for l,u,l2,u2 in zip(p[0],p[1],q[0],q[1])))


def mouth_reference():
    path = p['SOURCE']
    name = p['old']['REFERENCE']
    if name not in bpy.data.scenes:
        with bpy.data.libraries.load(str(path),link=False) as (available,requested):
            assert name in available.scenes
            requested.scenes = [name]
    return app.meshes(bpy.data.scenes[name])


def inner_chin(raw):
    assert len(raw['v'])==11
    outer = [t for t in raw['t'] if 10 not in t]
    assert len(outer)==8
    return {'v':raw['v'][:10],'t':outer}


def ear_relief(geo,scale):
    raw = geo[DOME]
    vertices = list(raw['v'])
    buds = app.prev.headset(fit.anatomy(scale,590)[0],scale)
    points = [c+Vector((math.copysign(.04,c.x),.075,.085)) for c,_ in buds.values()]
    edits = []
    for i in range(base.SIDES,LAYER):
        a,b = Vector(vertices[i+LAYER]),Vector(vertices[i])
        distance = min((a-c).length for c in points)
        t = max(0,1-distance/.55)
        if t:
            frac = .24*t*t*(3-2*t)
            v = a.lerp(b,frac)
            vertices[i+LAYER] = tuple(v)
            edits.append([(a-v).length,(v-b).length/(a-b).length])
    assert edits
    raw_new = {'v':vertices,'t':raw['t']}
    assert not any(app.prev.step2.shell_metrics(raw_new).values())
    return raw_new,{'moved_inner_vertices':len(edits),'max_move_BU':max(x[0] for x in edits),
                    'min_paired_gap_ratio':min(x[1] for x in edits)}


def ellipsoid(center,radii):
    unit = q['pad_mesh']((0,0,0),1)
    return {'v':[tuple(center+Vector((v[0]*radii[0],v[1]*radii[1],v[2]*radii[2]))) for v in unit['v']],
            't':unit['t']}


def strut(a,b,width,depth):
    axis = (b-a).normalized()
    x = axis.cross(Vector((0,1,0))).normalized()
    if x.length<.5:
        x = axis.cross(Vector((1,0,0))).normalized()
    z = axis.cross(x)
    vertices = [tuple(p+x*i*width/2+z*j*depth/2) for p in (a,b) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    return {'v':vertices,'t':[(0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),
               (1,2,6),(1,6,5),(2,3,7),(2,7,6),(3,0,4),(3,4,7)]}


def harness(size,scale,geometry):
    body,_ = fit.anatomy(scale,size)
    center,r = body['cranium']
    inner = base.mesh_tree(q['dome_patches'](geometry)['dome_inner'])
    pads,records = {},{}
    def radius(n):
        return 1/math.sqrt(sum((n[i]/r[i])**2 for i in range(3)))
    def stop(n):
        _,_,_,d = inner.ray_cast(center,n,4)
        return d
    def strap_node(n):
        head,wall = radius(n),stop(n)
        assert wall is not None and wall-head>.07
        return center+n*((head+wall)/2)
    for name,n in (('crown',Vector((0,0,1))),('temple_L',Vector((-.89,.18,.42)).normalized()),
                   ('temple_R',Vector((.89,.18,.42)).normalized())):
        length = radius(n)
        thickness = .080 if name=='crown' else .065
        pad = center+n*(length+thickness+.013)
        out = pad+n*(thickness+.012)
        far = min(stop(n)-.044,(out-center).length+.15)
        assert far>(out-center).length+.052
        attachment = center+n*far
        pads['pad_'+name] = ellipsoid(pad,(thickness,thickness,thickness))
        pads['slider_'+name] = strut(out,attachment,.045,.045)
        records[name] = {'pad':tuple(pad),'radius_BU':thickness,'slider_start':tuple(out),
                         'slider_end':tuple(attachment),'nominal_unloaded_gap_BU':.013}
    for side,sign in (('L',-1),('R',1)):
        nodes = [Vector(records['temple_'+side]['slider_end'])]
        for angle in (22,35,48,61,74,86):
            yaw = math.radians(angle)
            elev = math.radians(25+(angle-22)*.30)
            nodes.append(strap_node(Vector((sign*math.cos(yaw)*math.cos(elev),
                                            math.sin(yaw)*math.cos(elev),math.sin(elev)))))
        for i,(a,b) in enumerate(zip(nodes,nodes[1:]),1):
            pads[f'webbing_{side}_{i}'] = strut(a,b,.090,.025)
    buckle = strap_node(Vector((0,math.cos(math.radians(44)),math.sin(math.radians(44)))))
    tip = buckle+Vector((0,.018,-.115))
    pads['release_buckle'] = ellipsoid(buckle,(.095,.041,.045))
    pads['release_pull'] = strut(buckle,tip,.060,.020)
    records['release'] = {'center':tuple(buckle),'tip':tuple(tip)}
    return pads,records


def cable(bud,side,scale,route='rear'):
    sign = 1 if side=='R' else -1
    x = 14 if route=='rear' else 10
    # The first segment locates the connector; slack, clothed routing and
    # actual strain-relief details are not represented.
    points = [(0,0,0),(x,8,13),(x+2,25,14),(x+1,39,-8),(-1,53,-30),
              (-25,70,-62),(-44,83,-105)] if route=='rear' else [
              (0,0,0),(x,8,15),(x+2,25,14),(x+1,36,-9),(-2,40,-39),(-17,41,-70),(-33,42,-105)]
    return [bud+Vector((sign*a,b,c))/scale for a,b,c in points]


def route_matrix(t,recipe,seat=SEAT):
    x,y,pitch,yaw,bow,roll = recipe
    w = math.sin(math.pi*t)
    early = math.sin(math.tau*t)
    dx,dy,dz,dp,dw = seat
    return app.transform(x=dx*t+x*w,y=dy*t+y*w+bow*early,z=dz*t-5.45*(1-t),
                         pitch=dp*t+pitch*w,roll=roll*w,yaw=dw*t+yaw*w)


def sample_contacts(geo,boxes,anatomy,m):
    rotation = m.to_3x3()
    data = {}
    lower = math.inf
    for part,(center,radii) in anatomy.items():
        c = m@center
        ex = Vector(fit.ellipsoid_extent(radii,rotation))
        for name,raw in geo.items():
            bound = separation(boxes[name],(c-ex,c+ex))
            if bound>.10:
                lower = min(lower,bound)
                continue
            hit = base.solid_test(raw,c,radii,rotation)
            if hit['rho']<1-1e-5:
                data.setdefault(part,{})[name] = hit['helmet_point']
            lower = min(lower,hit['lower_BU'])
    return data,lower


def continuous_bound(anatomy,recipe,seat,count):
    x,y,pitch,yaw,bow,roll = recipe
    delta = Vector((seat[0],seat[1],seat[2]+5.45))
    linear = delta.length+math.pi*math.hypot(x,y)+math.tau*abs(bow)
    angular = math.radians(abs(seat[3])+abs(seat[4])+math.pi*(abs(pitch)+abs(yaw)+abs(roll)))
    radius = max((c-base.PIVOT).length+max(r) for c,r in anatomy.values())
    return (linear+radius*angular)/(2*(count-1))


def route(geo,person,buds,scale,recipe,seat=SEAT,count=SAMPLES,include_accessory=True,cable_layout='rear'):
    boxes = local_boxes(geo)
    shell = base.mesh_tree(p['combined'](geo,list(geo))) if include_accessory else None
    hold = {f'IEM_{n}':r for n,r in buds.items()}
    cables = {side:fit.samples(cable(c,side,scale,cable_layout),4/scale) for side,(c,r) in buds.items()}
    records=[]
    speed_bound = continuous_bound(person,recipe,seat,count) if include_accessory else 0
    for i in range(count):
        t=i/(count-1)
        m=route_matrix(t,recipe,seat)
        contact,margin = sample_contacts(geo,boxes,person,m)
        record={'t':t,'head':tuple(m@person['cranium'][0]),'contacts':contact,'margin_lower_BU':margin}
        if include_accessory:
            record['iem'] = sample_contacts(geo,boxes,hold,m)[0]
            record['cable'] = {n:sum(shell.find_nearest(m@pt)[3] < CABLE_RADIUS_MM/scale for pt in hh)
                               for n,hh in cables.items()}
        records.append(record)
    return {'recipe':recipe,'seat':seat,'samples':records,
            'span_margin_bound_BU':speed_bound,
            'body_blocked':sum(bool(r['contacts']) for r in records),
            'unresolved_body_spans':sum(min(a['margin_lower_BU'],b['margin_lower_BU'])<=speed_bound
                                        for a,b in zip(records,records[1:])),
            'body_IEM_cable_blocked':sum(bool(r['contacts'] or r.get('iem') or any(r.get('cable',{}).values()))
                                         for r in records)}


def optimize(geo,scale):
    person,_ = fit.anatomy(scale,590)
    buds = app.prev.headset(person,scale)
    pool = dict(LEGACY)
    for y,pitch,bow in itertools.product((.40,.80,1.18),(0,12,24,-12),(-.26,.18)):
        pool[f'grid-{y}-{pitch}-{bow}'] = (.09,y,pitch,5,bow,0)
    for pitch in (10,20,30):
        pool[f'roll-{pitch}'] = (.28,1.02,pitch,12,.12,12)
    coarse=[]
    for name,v in pool.items():
        r=route(geo,person,buds,scale,v,count=19,include_accessory=False)
        coarse.append((r['body_blocked'],-min(x['margin_lower_BU'] for x in r['samples']),name))
    center = pool[min(coarse)[2]]
    x,y,pitch,yaw,bow,roll=center
    for i,(dy,dp,db) in enumerate(itertools.product((-.08,0,.08),(-6,0,6),(-.07,0,.07))):
        name=f'local-{i:02d}'
        pool[name]=(x,y+dy,pitch+dp,yaw,bow+db,roll)
        r=route(geo,person,buds,scale,pool[name],count=27,include_accessory=False)
        coarse.append((r['body_blocked']*18/26,-min(z['margin_lower_BU'] for z in r['samples']),name))
    shortlist = dict.fromkeys([*LEGACY,*[x[2] for x in sorted(coarse)[:8]],
                               'grid-0.4-0-0.18'])
    full={n:route(geo,person,buds,scale,pool[n]) for n in shortlist}
    best=min(full,key=lambda n:(full[n]['body_blocked'],full[n]['unresolved_body_spans'],
                                full[n]['body_IEM_cable_blocked'],n))
    return best,pool[best],coarse,full


def released_harness(pieces, dimensions):
    result = without(without(pieces,'release_buckle'),'release_pull')
    for key,p in dimensions.items():
        if key=='release':
            continue
        a,b = (Vector(p[k]) for k in ('slider_start','slider_end'))
        direction = (b-a).normalized()
        result['pad_'+key] = shift_mesh(pieces['pad_'+key],Matrix.Translation(.045*direction))
        result['slider_'+key] = strut(a+.045*direction,b,.045,.045)
    return result


def iem_routes(geo,size,scale):
    trees = app.MeshTrees(geo)
    person,_ = fit.anatomy(scale,size)
    buds = app.prev.headset(person,scale)
    results = {}
    for side,(bud,radii) in buds.items():
        sign = 1 if side=='R' else -1
        def mark(x,y,z):
            return bud+Vector((sign*x,y,z))/scale
        body = without(person,'ear_'+side)
        results[side] = {
            'seated':fit.closest(fit.solid_readings(geo,bud,radii,Matrix.Identity(3))),
            'routes':{}}
        for label,rx,ry in (('front',18,-52),('rear',18,52),('hook',42,43),('lateral-low',65,28)):
            way = ((rx,ry,-167),(rx,.7*ry,-96),(17,.3*ry,-40),(13,0,0))
            samples = {}
            for name,radius,hy,hz,pad in (('finger_front',8,-9,0,0),('finger_back',8,9,0,0),('palm',23,0,-43,10)):
                samples[name] = prior.contact_route(trees,person,Matrix.Identity(4),
                    [mark(x+pad,y+hy,z+hz) for x,y,z in way],radius,scale)
            device = [bud,mark(18,-6,-5),*[mark(*r) for r in reversed(way[:-1])]]
            samples['IEM'] = prior.contact_route(trees,body,Matrix.Identity(4),device,7,scale)
            lead = cable(bud,side,scale,'rear' if label in ('rear','hook') else 'closer')
            samples['seated_cable'] = prior.contact_route(trees,body,Matrix.Identity(4),
                                                            lead,CABLE_RADIUS_MM,scale)
            # Translation of the modeled lead with the IEM connector. This
            # rigid lead witness cannot establish real flexible-cable behavior.
            compact = fit.samples(lead,5/scale)
            motion = fit.samples(device,5/scale)
            snag = []
            for point in motion:
                dx = point-bud
                hit = min((fit.ball_helmet(trees,v+dx,CABLE_RADIUS_MM/scale) for v in compact),
                          key=lambda a:a[0])
                snag.append({'connector':tuple(point),'margin_BU':hit[0],'part':hit[1]})
            results[side]['routes'][label] = {
                'scores':{n:prior.route_score(r) for n,r in samples.items()},
                'geometry':{n:r['waypoints_BU'] for n,r in samples.items()},
                'shell_blocked_device_and_lead_samples':sum(r['margin_BU']<0 for r in snag),
                'device_and_lead_samples':snag,
                'first_shell_hits':{n:next((s for s in r['samples'] if s['shell_margin_BU']<0),None)
                                    for n,r in samples.items()}}
    return results


def cassette_sweep(geo,scale):
    fixed = without(geo,RING)
    trees = app.MeshTrees(fixed)
    ring = geo[RING]
    body,_ = fit.anatomy(scale,590)
    body.update({f'IEM_{k}':v for k,v in app.prev.headset(body,scale).items()})
    rows = {}
    for name,dy,pitch,z in (('vertical',0,0,-3.5),('forward tilt',-.45,24,-3.5),
                             ('small adjustment',.10,0,.07)):
        entries=[]
        for i in range(41):
            t = i/40
            m = app.transform(y=dy*t,z=z*t,pitch=pitch*math.sin(math.pi*t))
            moving=shift_mesh(ring,m)
            index=base.mesh_tree(moving)
            # Ignore eventual authored mating contacts only in reporting
            # their identity; they still appear in the swept overlap count.
            shell = sorted(n for n,tree in trees.items() if tree.overlap(index))
            contact=app.contact({RING:moving},fit.assign_bounds({RING:moving}),body,Matrix.Identity(4))
            entries.append({'t':t,'shell':shell,'anatomy':sorted(contact)})
        rows[name]=entries
    return rows


def tail_trial(geo,scale,recipe):
    # STEP 2.6 articulated +20 degree test, evaluated only at frame 1.
    # The authored tail data and animation are shared and untouched in the file.
    b = previous.b
    root=b.stage.PIVOT+1.20*(app.prev.ROOT-b.stage.PIVOT)
    transform=Matrix.Translation(root)@Matrix.Rotation(math.radians(20),4,'X')@Matrix.Translation(-root)
    alternate={n:shift_mesh(g,transform) if n.startswith('Tail02_') else g for n,g in geo.items()}
    person,_=fit.anatomy(scale,590)
    buds=app.prev.headset(person,scale)
    return route(alternate,person,buds,scale,recipe)


def component_clearance(geometry,components,size,scale):
    person,_=fit.anatomy(scale,size)
    buds=app.prev.headset(person,scale)
    static=app.contact(components,fit.assign_bounds(components),person,Matrix.Identity(4))
    iem=app.contact(components,fit.assign_bounds(components),buds,Matrix.Identity(4))
    stock = {n:base.mesh_tree(g) for n,g in geometry.items() if not n.startswith('Tail02_')}
    overlaps={}
    for n,g in components.items():
        tree=base.mesh_tree(g)
        hits={k:len(intersections) for k,shape in stock.items() if (intersections:=tree.overlap(shape))}
        if hits:
            overlaps[n]=hits
    return {'body':{n:sorted(q) for n,q in static.items()},'IEM':{n:sorted(q) for n,q in iem.items()},
            'stock_surface_intersections':overlaps}


def candidate_routes(geo,scale,recipes,sizes=SIZES):
    results={}
    for size in sizes:
        person,_=fit.anatomy(scale,size)
        buds=app.prev.headset(person,scale)
        results[str(size)]={name:route(geo,person,buds,scale,x) for name,x in recipes.items()}
    return results


def all_studies(raw,authored,scale):
    stock=q['envelope'](raw,authored)
    chin=inner_chin(raw[CHIN])
    relieved,relief=ear_relief(raw,scale)
    A2=stock|{CHIN:chin}
    A=without(A2,RING)
    C1=stock|{DOME:relieved}
    C2=without(stock,RING)
    best,recipe,coarse,full=optimize(A,scale)
    print('Selected A',best,[(k,v['body_blocked'],v['body_IEM_cable_blocked']) for k,v in full.items()],flush=True)
    dimensions,components,parked,B,B_released,integrated={},{},{},{},{},{}
    for size in SIZES:
        part,measures=harness(size,scale,raw)
        dimensions[size]=measures
        components[size]=part
        park=parked[size]=released_harness(part,measures)
        B[size]=C2|part
        B_released[size]=C2|park
        integrated[size]=A|{DOME:relieved}|park
    report={'relief':relief,'size_reference_mm_per_BU':scale,'A_search':{'selected':best,'recipe':recipe,
              'coarse':[{'name':n,'blocked':v,'negative_min_clearance_BU':g} for v,g,n in coarse],
              'refined_590':full},
            'retention':{str(size):{'dimensions':dimensions[size],
                'seated':component_clearance(C2,components[size],size,scale),
                'released':component_clearance(C2,parked[size],size,scale)} for size in SIZES}}
    options={
        'baseline':candidate_routes(stock,scale,LEGACY,(590,)),
        'A':candidate_routes(A,scale,{'selected':recipe,'legacy rear':LEGACY['rear_pitch']}),
        'C1':candidate_routes(C1,scale,{'selected':recipe},(590,)),
        'C2':candidate_routes(C2,scale,{'selected':recipe},(590,)),
        'C3':candidate_routes(stock,scale,{'selected prewear':recipe},(590,)),
    }
    for key in ('B','B_released','integrated'):
        assemblies={'B':B,'B_released':B_released,'integrated':integrated}[key]
        options[key]={str(size):candidate_routes(assemblies[size],scale,{'selected':recipe},(size,))[str(size)]
                      for size in SIZES}
    stock_ang=candidate_routes(stock,scale,{'selected':recipe},(590,))
    chin_only=candidate_routes(A2,scale,{'selected':recipe},(590,))
    report['A_controls']={'angle_only':stock_ang,'inner_chin_ring_installed':chin_only,
                          'tail_plus20_frame1':tail_trial(A,scale,recipe)}
    options['A2']=chin_only
    report['paths']=options
    print('Motion analysis complete',flush=True)
    iem_options = {'baseline':stock,'A_released':A,'A_ring_installed':A2,'B':B[590],'B_released':B_released[590],
                   'C1':C1,'C2_released':C2,'C3_postwear':stock,'integrated_seated':A|{DOME:relieved}|components[590]}
    iem = {k:iem_routes(g,590,scale) for k,g in iem_options.items() if k!='C3_postwear'}
    iem['C3_postwear']=iem['baseline']
    report['IEM_590']=iem
    report['cassette_sweep_590']=cassette_sweep(stock,scale)
    report['common_route_is_relative_to_frame1']=True
    return report,{'A':A,'A2':A2,'C1':C1,'C2':C2,'C3':stock,'B':B[590],'integrated':integrated[590]},components,parked


def path_collection(scene,name,visible):
    col=bpy.data.collections.new('STEP 2.12 | '+name)
    scene.collection.children.link(col)
    col.hide_render=True
    col.hide_viewport=not visible
    return col


def trace(scene, label, record, visible=False):
    col=path_collection(scene,label,visible)
    samples=record['samples']
    line=p['old']['line']
    line(col,'Head center / insertion (reverse for removal)',
         [Vector(r['head']) for r in samples],(.15,.83,.78,1),.012)
    for i,r in enumerate(samples):
        if i%4:
            continue
        center=Vector(r['head'])
        if r['contacts']:
            for part,hits in r['contacts'].items():
                for item,w in hits.items():
                    s=q['pad_mesh'](w,.016)
                    q['add_mesh'](col,f'{i:03d} {part} / {item}',s,(.95,.19,.24,1))
        elif r.get('iem') or any(r.get('cable',{}).values()):
            q['add_mesh'](col,f'{i:03d} IEM or cable contact at this pose',
                          q['pad_mesh'](center,.020),(.98,.63,.16,1))


def draw_iem(scene, data):
    line=p['old']['line']
    color={'IEM':(.21,.84,.56,1),'finger_front':(.34,.61,.98,1),
           'finger_back':(.48,.75,.98,1),'palm':(.78,.41,.94,1),
           'seated_cable':(.99,.72,.17,1)}
    for label in ('rear','front','hook','lateral-low'):
        col=path_collection(scene,'IEM | '+label,False)
        for side,record in data.items():
            row=record['routes'][label]
            for name,coords in row['geometry'].items():
                points=[Vector(v) for v in coords]
                line(col,side+' '+name,points,color[name],.007 if name!='seated_cable' else .004)
                hit=row['first_shell_hits'][name]
                if hit:
                    q['add_mesh'](col,f"{side} {name}: {hit['part']}",
                                  q['pad_mesh'](hit['shell_point_BU'],.019),(.95,.17,.25,1))


def mount_release(stock,components,records,scale):
    # Probe a fingertip approaching the modeled release pull from below.
    # A close approach is not a test of unlatching force or mechanics.
    index=app.MeshTrees(without(stock,RING)|without(components,'release_pull'))
    end=Vector(records['release']['tip'])
    out={}
    for label,offset in (('rear',Vector((0,.31,-.64))),('right',Vector((.31,.05,-.64))),
                         ('left',Vector((-.31,.05,-.64)))):
        data=fit.ball_route([end+offset,end+offset*.35,end],8,scale,index)
        out[label]={'blocked':sum(r['shell_margin_BU']<0 for r in data['samples']),
                    'samples':len(data['samples']),'waypoints':data['waypoints_BU'],
                    'first':next((r for r in data['samples'] if r['shell_margin_BU']<0),None)}
    return out


def draw_cassette(scene, stock):
    ring=stock[RING]
    col=path_collection(scene,'Cassette | original seat and trial extraction',False)
    obj=q['add_mesh'](col,'Internal cassette | installed reference',ring,(.94,.54,.24,1))
    obj.display_type='WIRE'
    for tag,y,angle,z in (('vertical',0,0,-3.5),('forward tilt',-.45,24,-3.5)):
        points=[app.transform(y=y*i/20,z=z*i/20,pitch=angle*math.sin(math.pi*i/20))@
                Vector((0,1,.36)) for i in range(21)]
        p['old']['line'](col,tag,points,(.35,.81,.96,1),.01)


def make_scene(reference,key,raw,geo,report,components,parked,scale):
    scene=prior.clone(reference,'STEP 2.12 | '+LABELS[key])
    scene.frame_set(1)
    scene['review']='Wearability comparison only. Virtual dimensions. Select collections for paths and states.'
    objects=app.physical_objects(scene)
    objects[MOUTH].data=app.physical_objects(reference)[MOUTH].data
    for col in list(scene.collection.children):
        if col.name.startswith(('Rays / pupils','Support proxy')):
            scene.collection.children.unlink(col)
        elif 'candidate pose' in col.name or 'fit guides' in col.name:
            col.hide_viewport=col.hide_render=True
    if key in ('A','A2','integrated'):
        app.prev.step2.interior_chin(objects[CHIN])
    if key in ('C1','integrated'):
        obj=objects[DOME]
        inv=obj.matrix_world.inverted()
        for i in range(LAYER+base.SIDES,len(geo[DOME]['v'])):
            if geo[DOME]['v'][i]!=raw[DOME]['v'][i]:
                obj.data.vertices[i].co=inv@Vector(geo[DOME]['v'][i])
        obj.data.update()
    if key in ('A','B','C2','integrated'):
        objects[RING].hide_render=objects[RING].hide_viewport=True
    if key in ('B','integrated'):
        for size in SIZES:
            for mode,group in (('seated',components[size]),('released',parked[size])):
                col=path_collection(scene,f'{size} mm | harness {mode}',
                     size==590 and mode==('seated' if key=='B' else 'released'))
                for name,mesh in group.items():
                    q['add_mesh'](col,name,mesh,(.17,.66,.86,1) if name.startswith('pad') else
                                  (.98,.57,.18,1) if name.startswith('release') else (.64,.72,.83,1))
    baseline=report['paths']['baseline']['590']
    path=report['paths'][key]['590']
    answer=next(iter(path.values()))
    trace(scene,'Insertion and reverse removal | selected',answer,key in ('A','A2','C3','integrated'))
    if key=='A':
        trace(scene,'Reference rear-pitch route',baseline['rear_pitch'])
        trace(scene,'Tail +20 degrees | quantitative witness only',
              report['A_controls']['tail_plus20_frame1'])
    if key in ('B','integrated'):
        col=path_collection(scene,'Reach to release pull',False)
        for name,row in report['release_access_590'].items():
            p['old']['line'](col,name,[Vector(v) for v in row['waypoints']],(.99,.58,.19,1),.008)
    if key in ('A','C2'):
        draw_cassette(scene,raw)
    route_key={'A':'A_released','A2':'A_ring_installed','B':'B','C1':'C1','C2':'C2_released','C3':'C3_postwear',
               'integrated':'integrated_seated'}[key]
    draw_iem(scene,report['IEM_590'][route_key])
    start={c.name for c in scene.collection.children}
    person,_=fit.anatomy(scale,590)
    app.add_guides(scene,590,person,app.prev.headset(person,scale),Matrix.Identity(4))
    col=next(c for c in scene.collection.children if c.name not in start)
    col.name='STEP 2.12 | virtual head, ears and worn IEM'
    col.hide_viewport=col.hide_render=True
    if key=='A2':
        for layout in ('rear','closer'):
            cable_col=path_collection(scene,'Pre-worn cable | '+layout,False)
            for side,(point,_) in app.prev.headset(person,scale).items():
                p['old']['line'](cable_col,side+' lead, seated',cable(point,side,scale,layout),(.99,.72,.17,1),.007)
    scene['legend']='Cyan insertion path, red measured body-contact witnesses, gold IEM/cable collision pose. Enable named alternate collections.'
    return scene


def verify(expected,sha):
    bpy.ops.wm.open_mainfile(filepath=str(TARGET),load_ui=False)
    keys=['ref',*LABELS]
    scenes=[bpy.data.scenes[REF]]+[bpy.data.scenes['STEP 2.12 | '+LABELS[k]] for k in LABELS]
    objs=[app.physical_objects(s) for s in scenes]
    comparable=lambda s:{n:a for n,a in p['old']['material_assignments'](s).items() if n!=CHIN}
    for s,oo,k in zip(scenes[1:],objs[1:],LABELS):
        assert comparable(s)==comparable(scenes[0]),k
        assert [m.material for m in oo[CHIN].material_slots]==[m.material for m in objs[0][CHIN].material_slots]
        assert oo[MOUTH].data==objs[0][MOUTH].data
        conditional=k in ('A','B','C2','integrated')
        assert bool(oo[RING].hide_viewport)==conditional
        oo[RING].hide_viewport=False # read the stored mesh without resaving.
        for obj in oo.values():
            assert obj.type=='MESH'
    for f in range(1,110):
        meshes=[]
        transforms=[]
        for s,oo,k in zip(scenes,objs,keys):
            bpy.context.window.scene=s
            s.frame_set(f)
            dg=bpy.context.evaluated_depsgraph_get()
            assert not oo[MOUTH].modifiers and oo[MOUTH].data.shape_keys is None
            transforms.append([oo[n].evaluated_get(dg).matrix_world.copy() for n in (MOUTH,DOME,CHIN,RING)])
            maps=app.prev.step2.mesh_map({n:o for n,o in oo.items() if n!=MOUTH or k=='ref' and f in (1,109)})
            meshes.append(maps)
        assert transforms.count(transforms[0])==len(transforms),f
        for k,g in zip(LABELS,meshes[1:]):
            ref=meshes[0]
            for n,m in g.items():
                if n==CHIN and k in ('A','A2','integrated'):
                    assert m==inner_chin(ref[n]),(k,f,n)
                elif n==DOME and k in ('C1','integrated'):
                    assert m['t']==ref[n]['t'] and m['v'][:LAYER+base.SIDES]==ref[n]['v'][:LAYER+base.SIDES]
                    if f==1:
                        assert max(math.dist(a,b) for a,b in zip(m['v'],expected[k][n]['v']))<1e-5
                else:
                    assert m==ref[n],(k,f,n)
    assert base.sha(SOURCE)==sha
    return {'source_sha256':sha,'frames':[1,109],'tail_and_fixed_exterior_equal':True,
            'chin_exterior_equal':True,'dome_outer_and_rim_equal':True,
            'woven_shared_and_transforms_equal':True}


def save_model(ref,raw,states,report,components,parked,scale):
    for scene in list(bpy.data.scenes):
        if scene.name not in (REF,app.CURRENT):
            bpy.data.scenes.remove(scene)
    for k in LABELS:
        make_scene(ref,k,raw,states[k],report,components,parked,scale)
    bpy.context.window.scene=bpy.data.scenes[app.CURRENT]
    bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET),compress=True)


def main():
    assert Path(bpy.data.filepath).resolve()==SOURCE
    sha=base.sha(SOURCE)
    ref=bpy.data.scenes[REF]
    raw=app.meshes(ref)
    authored=mouth_reference()
    scale=json.loads((PREV/'summary.json').read_text())['scale_reference_mm_per_BU']
    report,states,components,parked=all_studies(raw,authored,scale)
    report['release_access_590']=mount_release(q['envelope'](raw,authored),components[590],
                                             report['retention']['590']['dimensions'],scale)
    report['release_access_counts']={k:v['blocked'] for k,v in report['release_access_590'].items()}
    save_model(ref,raw,states,report,components,parked,scale)
    results=OUT/'analysis.json.gz'
    def write_results():
        results.write_bytes(gzip.compress(json.dumps(report,separators=(',',':')).encode(),mtime=0))
    write_results()
    report['protection']=verify(states,sha)
    write_results()
    print('PASS saved comparison, protected exterior and all 109 tail frames',flush=True)


if __name__=='__main__':
    main()

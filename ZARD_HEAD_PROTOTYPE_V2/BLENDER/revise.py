"""STEP 2.14 manufacturing-only revisions to the STEP 2.13 C assembly."""
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import runpy
import shutil

import bmesh
import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

OUT=Path(__file__).resolve().parents[1]
V1=OUT.parent/'ZARD_HEAD_PROTOTYPE_V1'
b=runpy.run_path(str(V1/'BLENDER/build.py'))
p=b['p']
app,base=p['app'],p['base']
SOURCE=b['OUTPUT']
TARGET=OUT/'BLENDER/ZARD_HEAD_STEP_2_14.blend'
BASELINE='STEP 2.13 | C manufacturing comparison'
ASSEMBLY='STEP 2.14 | revised C assembly'
MIN_MM=1.2
SCALE=json.loads((V1/'VALIDATION_REPORT/mesh-audit.json').read_text())['scale_mm_per_BU']


def positions(g):
    return [Vector(v) for v in g['v']]


def part_scene(label,parts,source):
    scene=bpy.data.scenes.new(label)
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=SCALE/1000
    for ident,g in sorted(parts.items()):
        old=source[ident]
        m=b['as_mesh'](ident+' revised workpiece',g) if ident!='WEAVE' else old.data
        if ident!='WEAVE':
            for mat in old.data.materials:
                m.materials.append(mat)
        obj=bpy.data.objects.new(ident+' '+old['source_component'],m)
        obj['source_component']=old['source_component']
        scene.collection.objects.link(obj)
    return scene


def tubular(g,wall_mm,stiffened=True):
    """Replace hidden end caps with annular ends through a connected void."""
    side=16
    source=positions(g)
    assert len(source)%side==0
    layer_count=len(source)//side
    assert layer_count>=7
    rings=[source[i:i+side] for i in range(0,len(source),side)]
    inner=[]
    min_radius=math.inf
    for i,ring in enumerate(rings):
        c=sum(ring,Vector())/side
        widths=[wall_mm + (1.5 if stiffened and (i in (0,1,layer_count-2,layer_count-1)
                    or j in (0,8)) else 0) for j in range(side)]
        for v,w in zip(ring,widths):
            radius=(v-c).length
            inset=min(radius*.58,w/SCALE)
            min_radius=min(min_radius,(radius-inset)*SCALE)
            inner.append(v-(v-c).normalized()*inset)
    last=len(source)-side
    retained=[t for t in g['t'] if not (max(t)<side or min(t)>=last)]
    n=len(source)
    tris=retained+[tuple(i+n for i in reversed(t)) for t in retained]
    for offset in (0,last):
        for i in range(side):
            a=offset+i
            d=offset+(i+1)%side
            tris.extend(((a,d,d+n),(a,d+n,a+n)))
    out=b['recalc']({'v':g['v']+[tuple(v) for v in inner],'t':tris})
    return out,min_radius


def dome_light(geo,retained_ratio, ribs):
    raw=geo[p['DOME']]
    outer=p['p']['LAYER']
    rings=base.SIDES
    vs=positions(raw)
    for i in range(rings,outer):
        row,col=divmod(i,rings)
        blend=min(1,row/3)
        ratio=retained_ratio
        if ribs and (col%16 in (0,1,15) or row in (7,14)):
            ratio=.90
        a,d=vs[i],vs[i+outer]
        vs[i+outer]=d.lerp(a,blend*(1-ratio))
    return {'v':[tuple(v) for v in vs],'t':raw['t']}


def close_cut(bm,edges,point,normal):
    graph=defaultdict(list)
    for e in edges:
        a,b=e.verts
        graph[a].append(b)
        graph[b].append(a)
    if any(len(ns)!=2 for ns in graph.values()):
        bmesh.ops.holes_fill(bm,edges=edges,sides=0)
        return
    u=normal.cross(Vector((0,0,1)))
    if u.length<.5:
        u=normal.cross(Vector((0,1,0)))
    u.normalize()
    v=normal.cross(u)
    verts=list(graph)
    idx={item:i for i,item in enumerate(verts)}
    xy=[Vector(((x.co-point).dot(u),(x.co-point).dot(v))) for x in verts]
    remains=set(verts)
    loops=[]
    while remains:
        start=min(remains,key=idx.__getitem__)
        here=start
        prev=None
        loop=[]
        while True:
            loop.append(idx[here])
            remains.remove(here)
            nxt=next(q for q in graph[here] if q!=prev)
            prev,here=here,nxt
            if here==start:
                break
        if sum(xy[i].cross(xy[j]) for i,j in zip(loop,loop[1:]+loop[:1]))<0:
            loop.reverse()
        loops.append(loop)
    _,_,faces,source_vertices,_,cover=delaunay_2d_cdt(xy,[],loops,1,1e-8)
    if any(len(src)!=1 for src in source_vertices):
        bmesh.ops.holes_fill(bm,edges=edges,sides=0)
        return
    for face,inside in zip(faces,cover):
        if len(inside)%2:
            bm.faces.new([verts[source_vertices[i][0]] for i in face])


def cut(g,normal,point,negative,triangulate_cap=True):
    mesh=b['as_mesh']('split workpiece',g)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.bisect_plane(bm,geom=[*bm.verts,*bm.edges,*bm.faces],dist=1e-7,
                          plane_co=point,plane_no=normal,clear_outer=negative,clear_inner=not negative)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.008/SCALE)
    border=[e for e in bm.edges if e.is_boundary and
            all(abs((v.co-point).dot(normal))<.012/SCALE for v in e.verts)]
    if border:
        if triangulate_cap:
            close_cut(bm,border,point,normal)
        else:
            bmesh.ops.holes_fill(bm,edges=border,sides=0)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    result=b['mesh_data'](mesh)
    bpy.data.meshes.remove(mesh)
    return result


def xycut(g,axis,pos,negative):
    normal=Vector(tuple(float(i==axis) for i in range(3)))
    return cut(g,normal,pos*normal,negative)


def dome_split(g,gap_mm):
    gap=gap_mm/2/SCALE
    pieces={}
    for x,neg in (('L',True),('R',False)):
        lr=xycut(g,0,-gap if neg else gap,neg)
        for y,front in (('F',True),('B',False)):
            pieces['D01-'+x+y]=xycut(lr,1,.96+(-gap if front else gap),front)
    return pieces


def core_section(g,first,last):
    low=first*16
    high=(last+1)*16
    return {'v':g['v'][low:high],'t':[tuple(i-low for i in t) for t in g['t'] if min(t)>=low and max(t)<high]}


def seated_spike(g,face,side):
    suffix='R' if side==1 else 'L'
    a,h,j=(Vector(face[n]) for n in ('F02'+suffix,'S02'+suffix,'TempleJ_'+suffix))
    normal=(h-a).cross(j-a).normalized()
    if normal.x*side<0:
        normal.negate()
    plane=a+normal*.34/SCALE
    return cut(g,normal,plane,False,triangulate_cap=False),normal


def insertion_probe(g,normal,key,fixed):
    # Linear approach in the measured normal direction of the approved seat.
    neighbors={n:b['tree'](m) for n,m in fixed.items() if n!=key and
               all(a[1]+16/SCALE>=c[0] and c[1]+16/SCALE>=a[0]
                   for a,c in zip(b['extents'](g),b['extents'](m)))}
    hits={}
    for distance in range(16):
        trial={'v':[tuple(Vector(v)+normal*distance/SCALE) for v in g['v']],'t':g['t']}
        tree=b['tree'](trial)
        members=sorted(n for n,m in neighbors.items() if tree.overlap(m))
        if members:
            hits[str(distance)]=members
    return {'sample_count':16,'span_mm':15,'surface_hits_by_offset_mm':hits}


def refine_triangles(g,n=2):
    v=positions(g)
    ts=g['t']
    for _ in range(n):
        indices={}
        def mid(a,c):
            edge=tuple(sorted((a,c)))
            if edge not in indices:
                indices[edge]=len(v)
                v.append((v[a]+v[c])/2)
            return indices[edge]
        out=[]
        for a,c,d in ts:
            ac,cd,da=mid(a,c),mid(c,d),mid(d,a)
            out.extend(((a,ac,da),(ac,c,cd),(da,cd,d),(ac,cd,da)))
        ts=out
    return {'v':[tuple(q) for q in v],'t':ts}


def chin_relief(g,material,radius,minimum=.24):
    fine=refine_triangles(g)
    # Interpolate the legacy inner miter independently of tessellation. The
    # lateral ends keep their exact STEP 2.13 nominal shell profile.
    coarse=b['solidify'](g,material,SCALE,1.)
    offset=refine_triangles({'v':coarse['v'][len(g['v']):],'t':g['t']})
    unit=b['solidify'](fine,material,SCALE,1.)
    n=len(fine['v'])
    assert len(unit['v'])==2*n
    vertices=positions(unit)
    weights=[]
    for i in range(n):
        x,y,z=vertices[i]
        # Lower A2 witness region. Both lateral wings retain thick return ribs.
        start=radius
        r=max(abs(x)-start, max(-z-2.55,z+1.95),0)
        t=min(1,r/.42)
        ridge=max(0,1-abs(abs(x)-1.0)/.22) if z<-1.20 else 0
        stiff=2.4+1.2*ridge
        thickness=minimum+(stiff-minimum)*t*t*(3-2*t)
        vertices[i+n]=vertices[i]+thickness*(Vector(offset['v'][i])-vertices[i])
        weights.append(thickness)
    mesh=b['recalc']({'v':[tuple(v) for v in vertices],'t':unit['t']})
    return mesh,{'nominal_min_mm':min(weights),'nominal_max_mm':max(weights),'relief_half_width_BU':radius}


def difference(g,cutter):
    scene=bpy.context.scene
    a=bpy.data.objects.new('trial stock',b['as_mesh']('stock',g))
    c=bpy.data.objects.new('trial cutter',b['as_mesh']('cutter',cutter))
    for obj in (a,c):
        scene.collection.objects.link(obj)
    m=a.modifiers.new('Manufacturing clearance pocket','BOOLEAN')
    m.object=c
    m.operation='DIFFERENCE'
    m.solver='EXACT'
    dg=bpy.context.evaluated_depsgraph_get()
    result=b['mesh_data'](a.evaluated_get(dg).data)
    for obj in (a,c):
        mesh=obj.data
        bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.meshes.remove(mesh)
    return b['recalc'](result)


def expanded(g,d):
    mesh=b['as_mesh']('normal clearance cutter',g)
    result={'v':[tuple(v.co+v.normal*d/SCALE) for v in mesh.vertices],'t':g['t']}
    bpy.data.meshes.remove(mesh)
    return result


def nearest_surface(g,pts):
    t=b['tree'](g)
    return max(t.find_nearest(Vector(p))[3] for p in pts)*SCALE


def quality_reasons(q):
    reasons=[k for k in ('open_edges','nonmanifold_edges','inconsistent_edges','degenerate_faces',
                         'intersections_nonadjacent','duplicate_triangles') if q[k]]
    if q['components']!=1:
        reasons.append('connected_component_count')
    if q['signed_mm3']<=0:
        reasons.append('nonpositive_volume')
    if q['sample_min_mm'] is None or q['sample_min_mm']<MIN_MM:
        reasons.append('below_trial_thickness')
    if q['thickness_samples']!=q['thickness_expected_samples']:
        reasons.append('thickness_rays_missing_exit')
    return reasons


def volume(g):
    return b['volume'](b['multiplier'](g,SCALE))/1000


def write_inventory(report):
    with (OUT/'DIMENSIONS/parts-mm.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(('id','source','revision','before_cm3','after_cm3','mass_at_1g_cm3_g','X_mm','Y_mm','Z_mm',
                    'assembly_X_mm','assembly_Y_mm','assembly_Z_mm','status','submission_scope','STL'))
        for r in report['parts']:
            w.writerow((r['id'],r['source'],r['revision'],r['before_cm3'],r['after_cm3'],r['after_cm3'],
                        *r['dimension_mm'],*r['assembly_origin_mm'],r['status'],r['scope'],r['file']))


def main():
    assert Path(bpy.data.filepath).resolve()==SOURCE
    original_hash=base.sha(SOURCE)
    source=bpy.data.scenes[BASELINE]
    bpy.context.window.scene=source
    source.frame_set(1)
    dg=bpy.context.evaluated_depsgraph_get()
    objects={o.name.split()[0]:o for o in source.objects}
    c={n:base.mesh_data(o,dg) for n,o in objects.items()}
    a2=bpy.data.scenes['STEP 2.12 | '+p['LABELS']['A2']]
    authored=app.meshes(a2)
    selected=dict(c)
    revisions={n:'C geometry carried forward and rechecked' for n in c}
    comparisons={}
    raw_dome=authored[p['DOME']]
    uniform=dome_light(authored,.60,False)
    ribbed=dome_light(authored,.60,True)
    d=dome_split(ribbed,.40)
    comparisons['dome']={'baseline_cm3':sum(volume(c[n]) for n in d),'uniform_60_unsplit_cm3':volume(uniform),
                         'ribbed_60_90_unsplit_cm3':volume(ribbed),'ribbed_gapped_cm3':sum(map(volume,d.values())),
                         'total_gap_mm':.40}
    selected.update(d)
    revisions.update({n:'inner wall lightened; retained ribs and 0.40 mm nominal split gap' for n in d})
    tail_uniform=tail_ribbed=0
    apertures={}
    tail_ids=[]
    for n,obj in objects.items():
        nm=obj['source_component']
        if nm.startswith('Tail02_Segment') or nm=='Tail02_FlexibleCore':
            tail_ids.append(n)
            original=authored[nm]
            if nm=='Tail02_FlexibleCore':
                # Divide at an authored section, so annular bores stay open at both ends.
                original=core_section(original,50,100) if n.endswith('-a') else core_section(original,0,50)
            u,_=tubular(original,2.6,False)
            r,opening=tubular(original,2.6)
            tail_uniform+=volume(u)
            tail_ribbed+=volume(r)
            selected[n]=r
            apertures[n]=opening
            revisions[n]='open-through bore; retained outer side triangles; thicker ends and side lands'
    comparisons['tail']={'baseline_reworked_only_cm3':sum(volume(c[n]) for n in tail_ids),
                         'uniform_reworked_only_cm3':tail_uniform,'ribbed_reworked_only_cm3':tail_ribbed,
                         'minimum_inner_radial_sample_mm':apertures}
    chin,settings=chin_relief(authored[p['CHIN']],objects['M02-b'].data.materials[0],.58)
    comparisons['chin']=settings
    selected['M02-a']=xycut(chin,0,-.20/SCALE,True)
    selected['M02-b']=xycut(chin,0,.20/SCALE,False)
    for n in ('M02-a','M02-b'):
        revisions[n]='localized lower relief, thick lateral lands, and 0.40 mm total seam gap'
    eyes={}
    for ring,support in (('E01','E02'),('E03','E04')):
        cutter=expanded(c[ring],.40)
        pocket=difference(c[support],cutter)
        if len(pocket['t']) and volume(pocket)>0:
            selected[support]=pocket
            revisions[support]='clearance pocket behind removable outer ring'
            eyes[ring]={'support':support,'nominal_cutter_growth_mm':.40}
    original_objs=app.physical_objects(a2)
    spike_axes={}
    for i in range(1,7):
        ident=f'S{i:02d}'
        side=1 if i%2==1 else -1
        wedge='RightWedgeArmor' if side>0 else 'LeftWedgeArmor'
        controls=dict(zip(original_objs[wedge]['control_ids'],authored[wedge]['v']))
        if side>0:
            spike,normal=seated_spike(c[ident],controls,side)
        else:
            right=f'S{i-1:02d}'
            reflect=lambda v:(-v[0],v[1],v[2])
            assert nearest_surface(c[ident],[reflect(v) for v in c[right]['v']])<.003
            g=selected[right]
            spike={'v':[reflect(v) for v in g['v']],'t':[tuple(reversed(t)) for t in g['t']]}
            normal=Vector(reflect(spike_axes[right]))
        if spike['t']:
            selected[ident]=spike
            spike_axes[ident]=normal
            revisions[ident]='root trimmed at the hidden seat plane with 0.34 mm nominal gap'
    indexed={n:g for n,g in selected.items() if n!='WEAVE'}
    sweep={n:insertion_probe(indexed[n],ax,n,selected) for n,ax in spike_axes.items()}
    clashes=b['clashes'](indexed)
    weave_index=b['tree'](selected['WEAVE'])
    weave_bounds=b['extents'](selected['WEAVE'])
    for n,g in indexed.items():
        if all(a[1]>=c[0] and c[1]>=a[0] for a,c in zip(b['extents'](g),weave_bounds)):
            overlaps=len(b['tree'](g).overlap(weave_index))
            if overlaps:
                clashes[n]['WEAVE']=f'{overlaps} overlapping surface-triangle pairs'
    report={'base_file_sha256':original_hash,'mm_per_BU':SCALE,'trial_minimum_mm':MIN_MM,
            'comparisons':comparisons,'parts':[],'eye_pockets':eyes,'spike_approach':sweep,'cuts':{'chin':.40,'dome':.40}}
    for n,g in sorted(indexed.items()):
        mm=b['multiplier'](g,SCALE)
        file=OUT/'STL_NEEDS_REVIEW'/f'{n}.stl'
        origin=b['write_stl'](file,mm)
        loaded=b['read_stl'](file)
        q=b['quality'](loaded)
        reasons=quality_reasons(q)
        if max(abs(i-j) for i,j in zip(b['dimensions'](mm),b['dimensions'](loaded)))>.002:
            reasons.append('mm_round_trip_difference')
        if clashes[n]:
            reasons.append('assembly_overlap_or_contact_requires_review')
        scope='assembly and fastening unresolved'
        if n=='J01':
            scope='standalone sizing prototype, no installed fasteners'
        elif n in eyes:
            scope='standalone replacement ring trial within verified static C pocket; no retention approval'
        elif n in sweep:
            scope='standalone replacement spike trial; seat approach sampled, no installed attachment'
            if sweep[n]['surface_hits_by_offset_mm']:
                reasons.append('sampled_seat_approach_overlap')
        else:
            reasons.append('mechanical_retention_or_fit_unresolved')
        if not reasons:
            new=OUT/'STL_READY'/file.name
            file.replace(new)
            file=new
        else:
            (OUT/'STL_READY'/file.name).unlink(missing_ok=True)
        row={'id':n,'source':objects[n]['source_component'],'revision':revisions[n],
             'before_cm3':volume(c[n]),'after_cm3':q['signed_mm3']/1000,
             'dimension_mm':b['dimensions'](loaded),'assembly_origin_mm':list(origin),
             'checks':q,'overlap':clashes[n],'reasons':reasons,
             'status':'REVIEW' if reasons else 'READY_TRIAL','scope':scope,'file':str(file.relative_to(OUT))}
        report['parts'].append(row)
    for n in ('J90-pin','J91-socket'):
        src=V1/'STL_READY/JOINTS'/f'{n}.stl'
        dest=OUT/'STL_READY'/src.name
        shutil.copyfile(src,dest)
        q=b['quality'](b['read_stl'](dest))
        assert not quality_reasons(q)
        report['parts'].append({'id':n,'source':'STEP 2.13 coupon','revision':'unchanged coupon',
            'before_cm3':q['signed_mm3']/1000,'after_cm3':q['signed_mm3']/1000,
            'dimension_mm':b['dimensions'](b['read_stl'](dest)),'assembly_origin_mm':[0,0,0],
            'checks':q,'overlap':{},'reasons':[],'status':'READY_TRIAL','scope':'isolated fit coupon',
            'file':str(dest.relative_to(OUT))})
    report['assembly_before_cm3']=sum(volume(g) for n,g in c.items() if n!='WEAVE')
    report['assembly_after_cm3']=sum(volume(g) for g in indexed.values())
    part_scene(ASSEMBLY,selected,objects)
    for scene in list(bpy.data.scenes):
        if scene.name not in (app.CURRENT,a2.name,BASELINE,ASSEMBLY):
            bpy.data.scenes.remove(scene)
    bpy.context.window.scene=bpy.data.scenes[app.CURRENT]
    bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET),compress=True)
    assert base.sha(SOURCE)==original_hash
    (OUT/'VALIDATION_REPORT/mesh-audit.json').write_text(json.dumps(report,indent=2)+'\n')
    write_inventory(report)
    print(report['comparisons'],flush=True)
    print('Ready', [r['id'] for r in report['parts'] if r['status']=='READY_TRIAL'],flush=True)


if __name__=='__main__':
    main()

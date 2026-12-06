"""Generate uncalibrated mm STL candidates and audit the STEP 2.12 A2 assembly."""
from collections import Counter, defaultdict
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path
import runpy
import struct

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[1]
PREV = ROOT.parent/'artifacts/zard-head-phase2-step2-12-wearability'
p = runpy.run_path(str(PREV/'compare.py'))
SOURCE = p['TARGET']
OUTPUT = ROOT/'BLENDER/ZARD_HEAD_PROTOTYPE_V1.blend'
app,base = p['app'],p['base']
MIN_MM = 1.2
SKIN_MM = 2.4
BOX_MM = 300
COUPON_CLEARANCE = .30
OPTIONS = 'ABC'


def mesh_data(mesh):
    mesh.calc_loop_triangles()
    return {'v':[tuple(v.co) for v in mesh.vertices],'t':[tuple(t.vertices) for t in mesh.loop_triangles]}


def as_mesh(name,g):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(g['v'],[],g['t'])
    mesh.update()
    return mesh


def tree(g):
    return BVHTree.FromPolygons(g['v'],g['t'],all_triangles=True)


def solidify(raw,material,scale,thickness=SKIN_MM):
    """Retain authored outside vertices. Add 2.4 mm inward on a test copy."""
    mesh=as_mesh('Authored exterior facets',raw)
    mesh.materials.append(material)
    obj=bpy.data.objects.new('Inward skin workpiece',mesh)
    bpy.context.scene.collection.objects.link(obj)
    modifier=obj.modifiers.new('2.4 mm trial skin','SOLIDIFY')
    modifier.thickness=thickness/scale
    modifier.offset=-1
    modifier.use_even_offset=True
    g=mesh_data(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
    bpy.data.objects.remove(obj,do_unlink=True)
    bpy.data.meshes.remove(mesh)
    assert set(raw['v']) <= set(g['v'])
    assert set(raw['t']) <= set(g['t'])
    return g


def recalc(raw):
    m=as_mesh('temporary geometry',raw)
    bm=bmesh.new()
    bm.from_mesh(m)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(m)
    bm.free()
    output=mesh_data(m)
    bpy.data.meshes.remove(m)
    return output


def bisect(raw,axis,position,negative):
    m=as_mesh('temporary division',raw)
    bm=bmesh.new()
    bm.from_mesh(m)
    v=Vector(tuple(float(i==axis) for i in range(3)))
    bmesh.ops.bisect_plane(bm,geom=[*bm.verts,*bm.edges,*bm.faces],dist=1e-7,
        plane_co=position*v,plane_no=v,clear_outer=negative,clear_inner=not negative)
    border=[e for e in bm.edges if e.is_boundary and all(abs(a.co[axis]-position)<3e-6 for a in e.verts)]
    if border:
        bmesh.ops.holes_fill(bm,edges=border,sides=0)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(m)
    bm.free()
    g=mesh_data(m)
    bpy.data.meshes.remove(m)
    assert g['t']
    return g


def extents(g):
    return [(min(v),max(v)) for v in zip(*g['v'])]


def dimensions(g):
    return [b-a for a,b in extents(g)]


def plan(kind,name,g,scale):
    if kind=='A':
        return [('',g)]
    pending=[('',g)]
    if kind=='C' and name==p['DOME']:
        pending=[('L',bisect(g,0,0,True)),('R',bisect(g,0,0,False))]
        pending=[(k+side,bisect(m,1,.96,side=='F')) for k,m in pending for side in ('F','B')]
    out=[]
    while pending:
        k,piece=pending.pop(0)
        ds=dimensions(piece)
        axis=max(range(3),key=ds.__getitem__)
        if ds[axis]*scale<=BOX_MM+.01:
            out.append((k,piece))
            continue
        a,b=extents(piece)[axis]
        pending += [(k+side,bisect(piece,axis,(a+b)/2,side=='a')) for side in ('a','b')]
        assert len(out)+len(pending)<24
    return out


def components(g):
    neighbors=defaultdict(set)
    for a,b,c in g['t']:
        for i,j in ((a,b),(b,c),(c,a)):
            neighbors[i].add(j)
            neighbors[j].add(i)
    count=0
    while neighbors:
        queue=[next(iter(neighbors))]
        count+=1
        while queue:
            queue.extend(neighbors.pop(queue.pop(),()))
    return count


def volume(g):
    origin=Vector(g['v'][0])
    return math.fsum((Vector(g['v'][i])-origin).dot(
        (Vector(g['v'][j])-origin).cross(Vector(g['v'][k])-origin))/6 for i,j,k in g['t'])


def quality(g):
    signed=defaultdict(list)
    area=[]
    for tri in g['t']:
        a,b,c=(Vector(g['v'][i]) for i in tri)
        area.append((b-a).cross(c-a).length*.5)
        for i,j in zip(tri,tri[1:]+tri[:1]):
            signed[tuple(sorted((i,j)))].append(i<j)
    mesh_tree=tree(g)
    local=[set(t) for t in g['t']]
    cross=sum(i<j and not local[i]&local[j] for i,j in mesh_tree.overlap(mesh_tree))
    wall=[]
    # A facetwise three-point screen. Edge tips and curved profiles still
    # require supplier analysis and a physical coupon.
    for tri in g['t']:
        a,b,c=(Vector(g['v'][i]) for i in tri)
        n=(b-a).cross(c-a).normalized()
        if n.length<.5:
            continue
        for pt in ((a+b+c)/3,.6*a+.2*b+.2*c,.2*a+.6*b+.2*c,.2*a+.2*b+.6*c):
            hit,_,_,d=mesh_tree.ray_cast(pt-n*.002,-n)
            if hit is not None:
                wall.append(d+.002)
    return {'open_edges':sum(len(r)==1 for r in signed.values()),
            'nonmanifold_edges':sum(len(r)>2 for r in signed.values()),
            'inconsistent_edges':sum(len(r)==2 and r[0]==r[1] for r in signed.values()),
            'degenerate_faces':sum(a<1e-7 for a in area),'intersections_nonadjacent':cross,
            'duplicate_triangles':len(g['t'])-len({tuple(sorted(t)) for t in g['t']}),
            'components':components(g),'signed_mm3':volume(g),
            'thickness_samples':len(wall),'thickness_expected_samples':4*len(g['t']),
            'sample_min_mm':min(wall,default=None)}



def inside(index,point,direction):
    hits=0
    for _ in range(1000):
        hit,_,_,_=index.ray_cast(point,direction)
        if hit is None:
            return bool(hits%2)
        hits+=1
        point=hit+direction*.00021
    raise RuntimeError('nonconverging parity ray')


def clashes(entries):
    results=defaultdict(dict)
    bvhs={k:tree(g) for k,g in entries.items()}
    boxes={k:extents(g) for k,g in entries.items()}
    direction=Vector((1,.31219,.09341)).normalized()
    for i,j in itertools.combinations(entries,2):
        if any(a[1]<b[0]-1e-6 or b[1]<a[0]-1e-6 for a,b in zip(boxes[i],boxes[j])):
            continue
        overlap=len(bvhs[i].overlap(bvhs[j]))
        if overlap:
            v=f'{overlap} triangle pairs'
        elif any(inside(bvhs[b],Vector(entries[a]['v'][0]),direction) for a,b in ((i,j),(j,i))):
            v='containment witness'
        else:
            continue
        results[i][j]=results[j][i]=v
    return results


def write_stl(path,g):
    aabb=extents(g)
    # Put each exported part on Z=0. Keep its assembly translation in the CSV.
    offset=Vector([a for a,_ in aabb])
    with path.open('wb') as f:
        f.write(b'ZARD HEAD | provisional millimetres'.ljust(80,b'\0'))
        f.write(struct.pack('<I',len(g['t'])))
        for tri in g['t']:
            a,b,c=(Vector(g['v'][i])-offset for i in tri)
            n=(b-a).cross(c-a).normalized()
            f.write(struct.pack('<12fH',*n,*a,*b,*c,0))
    return tuple(offset)


def read_stl(path):
    pts,idx,tri=[],{},[]
    with path.open('rb') as f:
        f.read(80)
        count,=struct.unpack('<I',f.read(4))
        for _ in range(count):
            values=struct.unpack('<12fH',f.read(50))
            loop=[]
            for q in (values[3:6],values[6:9],values[9:12]):
                if q not in idx:
                    idx[q]=len(pts)
                    pts.append(q)
                loop.append(idx[q])
            tri.append(tuple(loop))
        assert not f.read(1)
    return {'v':pts,'t':tri}


def category(n):
    if n==p['DOME']: return 'DOME'
    if n in (p['CHIN'],'MouthFrame02'): return 'MOUTH'
    if n.startswith('Eye'): return 'EYES'
    if n.startswith('Tail'): return 'TAIL'
    if n.startswith('Panel'): return 'SPIKES'
    if n==p['RING'] or n.startswith('Hidden seam'): return 'JOINTS'
    return 'FACE'


def fastener(socket,scale):
    # Two geometry-only coupons in a common analytical coaxial test position.
    outer=8 if socket else 3
    inside_radius=3+COUPON_CLEARANCE if socket else 0
    count=48
    ring=lambda r,z:[(r*math.cos(i*math.tau/count)/scale,r*math.sin(i*math.tau/count)/scale,z/scale) for i in range(count)]
    if socket:
        vs=ring(outer,0)+ring(outer,8)+ring(inside_radius,0)+ring(inside_radius,8)
        faces=[]
        for i in range(count):
            j=(i+1)%count
            faces.extend(((i,j,j+count,i+count),(i+2*count,i+3*count,j+3*count,j+2*count),
                (i,i+2*count,j+2*count,j),(i+count,j+count,j+3*count,i+3*count)))
    else:
        vs=ring(outer,0)+ring(outer,10)
        faces=[tuple(reversed(range(count))),tuple(range(count,2*count))]
        for i in range(count):
            j=(i+1)%count
            faces.append((i,j,j+count,i+count))
    m=bpy.data.meshes.new('joint test')
    m.from_pydata(vs,[],faces)
    g=mesh_data(m)
    bpy.data.meshes.remove(m)
    return recalc(g)


def bridge(outer_dome,z,scale):
    """Two-hole removable bridge mock, installed in the hidden seam study."""
    hit,_,_,_=tree(outer_dome).ray_cast(Vector((0,-3,z)),Vector((0,1,0)),5)
    assert hit is not None
    class Plane:
        boundary=[Vector((x/scale,h/scale)) for x,h in ((-22,-9),(22,-9),(22,9),(-22,9))]

        def point(self,uv,depth):
            return (uv.x,hit.y+depth/scale,z+uv.y)
    loops=[[Vector(((x+3.3*math.cos(i*math.tau/32))/scale,3.3*math.sin(i*math.tau/32)/scale))
                                  for i in range(32)] for x in (-12,12)]
    vertices,faces=[],[]
    p['p']['old']['solid_plate'](Plane(),loops,-5,-1,vertices,faces)
    m=bpy.data.meshes.new('trial bridge')
    m.from_pydata(vertices,[],faces)
    g=mesh_data(m)
    bpy.data.meshes.remove(m)
    return recalc(g)


def attempt(raw,scale,material):
    opened={n for n in raw if n in ('CentralArmor','RightWedgeArmor','LeftWedgeArmor',p['CHIN'])}
    canonical={}
    for n,g in raw.items():
        if n==p['MOUTH']:
            continue # purchased replaceable black weave
        canonical[n]=recalc(solidify(g,material[n],scale) if n in opened else g)
    return canonical


def create_scene(kind,entries,material,shared=None):
    scene=bpy.data.scenes.new('STEP 2.13 | '+kind+' manufacturing comparison')
    scene.unit_settings.system='METRIC'
    scene.unit_settings.scale_length=SCALE/1000
    scene['note']='Frame-1 assembly study. STL export coordinates are provisional millimetres.'
    for key,n,g in entries:
        if n=='MouthMesh02' and shared is not None:
            mesh=shared
        else:
            mesh=as_mesh(key,g)
            if n in material:
                mesh.materials.append(material[n])
        obj=bpy.data.objects.new(key+' '+n,mesh)
        obj['source_component']=n
        scene.collection.objects.link(obj)
    return scene


def multiplier(g,factor):
    return {'v':[tuple(x*factor for x in v) for v in g['v']],'t':g['t']}


def codebook(n):
    return {'DOME':'D','FACE':'F','EYES':'E','MOUTH':'M','SPIKES':'S','TAIL':'T','JOINTS':'J'}[category(n)]


def main():
    global SCALE
    assert Path(bpy.data.filepath).resolve()==SOURCE
    fingerprint=base.sha(SOURCE)
    approved=bpy.data.scenes[app.CURRENT]
    a2=bpy.data.scenes['STEP 2.12 | '+p['LABELS']['A2']]
    raw=app.meshes(a2)
    objects=app.physical_objects(a2)
    material={n:o.data.materials[0] for n,o in objects.items()}
    with __import__('gzip').open(PREV/'analysis.json.gz','rt') as f:
        SCALE=json.load(f)['size_reference_mm_per_BU']
    canonical=attempt(raw,SCALE,material)
    for scene in list(bpy.data.scenes):
        if scene not in (approved,a2):
            bpy.data.scenes.remove(scene)
    coupons={'J90-pin':fastener(False,SCALE),'J91-socket':fastener(True,SCALE)}
    assert not clashes(coupons)
    socket=3.3*math.cos(math.pi/48)
    assert socket-3>.29
    report={'scale_mm_per_BU':SCALE,'trial_box_axis_mm':BOX_MM,
        'provisional_screen_min_mm':MIN_MM,'trial_skin_mm':SKIN_MM,'source_sha256':fingerprint,
        'assembly_contact_checks':'surface BVH incl. static weave; closed containment witness; split seams separate',
        'coupon_min_geometric_radial_clearance_mm':socket-3,'schemes':{},'parts':[]}
    weave_visual=as_mesh('STEP 2.13 shared black weave, world BU',raw[p['MOUTH']])
    weave_visual.materials.append(material[p['MOUTH']])
    for kind in OPTIONS:
        entries=[]
        names=Counter()
        for n,g in canonical.items():
            prefix=codebook(n)
            names[prefix]+=1
            for suff,result in plan(kind,n,g,SCALE):
                entries.append((f'{prefix}{names[prefix]:02d}'+('-'+suff if suff else ''),n,result))
        if kind=='C':
            outer=p['q']['dome_patches'](raw)['dome_outer']
            entries.extend((f'J8{i}',f'Hidden seam bridge {i}',bridge(outer,z,SCALE))
                           for i,z in enumerate((.05,.35),1))
        create_scene(kind,entries+[('WEAVE','MouthMesh02',raw[p['MOUTH']])],material,weave_visual)
        indexdict={key:g for key,n,g in entries}
        sibling={key:n for key,n,g in entries}
        # Re-use the actual weave as an obstacle but don't check it for containment using parity:
        # its intersecting fibers form a visual/fit representation rather than a printable solid.
        collisions=clashes(indexdict)
        weave_tree=tree(raw[p['MOUTH']])
        for key,g in indexdict.items():
            overlaps=len(tree(g).overlap(weave_tree))
            if overlaps:
                collisions[key]['commercial weave envelope']=f'{overlaps} surface triangle pairs'
        old_totals={n:volume(multiplier(g,SCALE)) for n,g in canonical.items()}
        new_totals=Counter()
        exported=[]
        for key,n,g in entries+[(k,'coupon',v) for k,v in coupons.items()]:
            part_mm=multiplier(g,SCALE)
            checks=quality(part_mm)
            physical=[]
            for test in ('open_edges','nonmanifold_edges','inconsistent_edges','degenerate_faces',
                         'intersections_nonadjacent','duplicate_triangles'):
                if checks[test]:
                    physical.append(test)
            if checks['components']!=1: physical.append('disconnected components')
            if checks['signed_mm3']<=0: physical.append('nonpositive enclosed volume')
            if checks['sample_min_mm'] is None or checks['sample_min_mm']<MIN_MM:
                physical.append('thickness below provisional screen')
            if checks['thickness_samples']!=checks['thickness_expected_samples']:
                physical.append('thickness rays did not all exit')
            conflicts={a:b for a,b in collisions[key].items() if sibling.get(a)!=n}
            seams={a:b for a,b in collisions[key].items() if sibling.get(a)==n}
            if conflicts: physical.append('unresolved assembly overlap')
            if seams: physical.append('zero-gap split seam needs hardware and tolerance')
            if max(dimensions(part_mm))>BOX_MM+.02: physical.append('exceeds provisional axis envelope')
            if n=='Tail02_FlexibleCore':
                physical.append('flexible core material and joints unresolved')
            # Separate isolated fit coupons from parts that still require a real mount.
            if n not in ('coupon',p['RING']):
                physical.append('installed fastener and replacement interface unresolved')
            suffix=category(n) if n!='coupon' else 'JOINTS'
            relative=''
            origin=[a for a,b in extents(part_mm)]
            if kind=='C':
                out=ROOT/('STL_NEEDS_REVIEW' if physical else f'STL_READY/{suffix}')/(key+'.stl')
                origin=write_stl(out,part_mm)
                reread=read_stl(out)
                if max(abs(a-b) for a,b in zip(dimensions(part_mm),dimensions(reread)))>.002:
                    physical.append('STL mm round-trip mismatch')
                if quality(reread)!=checks:
                    # Classification may move at floating precision; retain audit of the actual export.
                    reread_checks=quality(reread)
                    if any(reread_checks[test]!=checks[test] for test in ('open_edges','nonmanifold_edges',
                            'inconsistent_edges','degenerate_faces','duplicate_triangles','components')):
                        physical.append('serialized STL topology differs')
                    if reread_checks['intersections_nonadjacent']>checks['intersections_nonadjacent'] or (
                      reread_checks['sample_min_mm'] is not None and reread_checks['sample_min_mm']<MIN_MM):
                        physical.append('serialized STL intersection or thickness')
                if physical and out.parent!=ROOT/'STL_NEEDS_REVIEW':
                    revised=ROOT/'STL_NEEDS_REVIEW'/out.name
                    out.rename(revised)
                    out=revised
                counterpart=ROOT/('STL_NEEDS_REVIEW' if not physical else f'STL_READY/{suffix}')/out.name
                if counterpart.is_file():
                    counterpart.unlink()
                relative=str(out.relative_to(ROOT))
            if n in canonical: new_totals[n]+=checks['signed_mm3']
            record={'scheme':kind,'id':key,'source':n,'group':suffix,
                'dimension_mm':dimensions(part_mm),'assembly_origin_mm':origin,
                'checks':checks,'overlap':conflicts,'seams':seams,'review_reasons':physical,
                'stl':relative}
            report['parts'].append(record)
            if n!='coupon':
                exported.append(record)
        vols=[max(0,r['checks']['signed_mm3']) for r in exported]
        report['schemes'][kind]={'pieces':len(entries),'max_part':max(exported,key=lambda r:max(r['dimension_mm']))['id'],
            'max_dimension_mm':max(max(r['dimension_mm']) for r in exported),
            'trial_volume_cm3':sum(vols)/1000,
            'per_source_split_volume_delta_mm3':{n:new_totals[n]-old_totals[n] for n in old_totals}}
        print(kind,report['schemes'][kind]['pieces'],report['schemes'][kind]['max_dimension_mm'],flush=True)
    # Keep A2 with its rig plus the unchanged approved scene for repository guards.
    simple_coupon_scene=create_scene('Joint coupons',[(k,'coupon',g) for k,g in coupons.items()],material)
    simple_coupon_scene['note']='Coaxial assembled test. Print pin and socket separately.'
    bpy.context.window.scene=approved
    bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=False,do_recursive=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT),compress=True)
    assert base.sha(SOURCE)==fingerprint
    (ROOT/'VALIDATION_REPORT/mesh-audit.json').write_text(json.dumps(report,indent=2)+'\n')
    with (ROOT/'DIMENSIONS/parts-mm.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['scheme','part_id','source','group','X_mm','Y_mm','Z_mm','assembly_X_mm','assembly_Y_mm',
                         'assembly_Z_mm','signed_volume_cm3','sample_min_mm','status','STL'])
        for r in report['parts']:
            writer.writerow([r['scheme'],r['id'],r['source'],r['group'],*[f'{x:.4f}' for x in r['dimension_mm']+list(r['assembly_origin_mm'])],
                r['checks']['signed_mm3']/1000,r['checks']['sample_min_mm'],
                'REVIEW' if r['review_reasons'] else 'PASS_PROVISIONAL',r['stl']])


if __name__=='__main__':
    main()

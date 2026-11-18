"""Independent shell segments and fins following the tail 01 motion envelope."""
import json
import math
import sys
from itertools import combinations
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_inner_helmet_shell_01 import tree
from build_mouth_jaw_04 import points, triangles
from build_rear_shell_study_01 import material_state
from build_three_layer_helmet_03 import state
from build_zard_head_tail_01 import FPS, LAST, SOURCE, TARGET as PRIOR, head_angle, matte, model_proxy, rotation, sway
from verify_approved_mouth_jaw import ROOT, sha, verify

OUT=ROOT/'artifacts/zard-head-tail-02'
TARGET=OUT/'zard-head-tail-02.blend'
BREAKS=(0,.166,.325,.476,.619,.751,.867,.951,1)
SIDES=16


def trajectory(root):
    controls=(root,Vector((0,3.50,.69)),Vector((0,3.12,-2.12)),Vector((0,2.19,-3.55)))
    curve=[]
    for i in range(1201):
        s=i/1200
        q=1-s
        curve.append(sum((v*w for v,w in zip(controls,(q**3,3*q*q*s,3*q*s*s,s**3))),Vector((0,0,0))))
    lengths=[0.]
    for a,b in zip(curve,curve[1:]):
        lengths.append(lengths[-1]+(a-b).length)
    index=1
    sampled=[]
    for i in range(501):
        target=lengths[-1]*i/500
        while lengths[index]<target:
            index+=1
        sampled.append(curve[index-1].lerp(curve[index],(target-lengths[index-1])/(lengths[index]-lengths[index-1])))
    return sampled,lengths[-1]


def basis(s,time,curve):
    def interpolate(u):
        seq=max(0,min(500,u*500))
        index=min(499,int(seq))
        p=curve[index].lerp(curve[index+1],seq-index)
        # Small, growing lateral motion with the same delay and decay as 01.
        p.x+=.82*sway(time,max(0,min(1,u)))
        return p
    p=interpolate(s)
    along=(interpolate(s+.002)-interpolate(s-.002)).normalized()
    side=Vector((1,0,0))
    side=(side-along*side.dot(along)).normalized()
    dorsal=side.cross(along)
    return p,along,side,dorsal


def radius(s):
    return .022+.395*(1-s)**.84


def tube_faces(count):
    faces=[]
    for ring in range(count-1):
        for k in range(SIDES):
            a=ring*SIDES+k
            b=ring*SIDES+(k+1)%SIDES
            faces.append((b,a,a+SIDES,b+SIDES))
    faces += [tuple(range(SIDES)),tuple(reversed(range((count-1)*SIDES,count*SIDES)))]
    return [tuple(reversed(f)) for f in faces]


def tube_vertices(curve,time,sections,seat=None):
    vertices=[]
    for j,(s,factor) in enumerate(sections):
        p,_,side,dorsal=basis(s,time,curve)
        for k in range(SIDES):
            angle=math.tau*k/SIDES
            r=radius(s)*factor
            q=p+r*(side*math.sin(angle)+dorsal*math.cos(angle)*.94)
            if seat is not None:
                q.y+=seat[j*SIDES+k]
            vertices.append(q)
    return vertices


def rounded_fin(curve,time,s):
    p,tangent,side,dorsal=basis(s,time,curve)
    root=p+dorsal*(radius(s)*.94-.023)
    span=.27*(1-s)**.45
    rise=.31*(1-s)**.70
    triangle=[root-tangent*span/2,root+tangent*span/2,root+tangent*span*.25+dorsal*rise]
    outline=[]
    for i,v in enumerate(triangle):
        a=v.lerp(triangle[i-1],.18)
        b=v.lerp(triangle[(i+1)%3],.18)
        outline += [a,(a+v*2+b)/4,b]
    return [p+side*d for d in (-.032,.032) for p in outline]


def prism_faces():
    return [tuple(reversed(range(9))),tuple(range(9,18))]+[
        (i,(i+1)%9,(i+1)%9+9,i+9) for i in range(9)]


def mesh_object(scene,name,vertices,faces,materials,trim=None):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    obj=bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    for mat in materials:
        mesh.materials.append(mat)
    for f in mesh.polygons:
        f.use_smooth=len(f.vertices)==4
        if trim and trim[0]<=f.index<trim[1]:
            f.material_index=1
    return obj


def main():
    assert not OUT.exists()
    hashes={}
    for source in (PRIOR,SOURCE):
        expected=json.loads(source.with_name('artifact-hashes.json').read_text())['sha256'][source.name]
        assert sha(source)==expected
        hashes[source.name]=expected
    verify(SOURCE)
    scene=bpy.context.scene
    fixed=[o for o in scene.objects if o.type=='MESH']
    assert len(fixed)==19
    snapshot={o.name:state(o) for o in fixed}
    materials=material_state(fixed)
    fixed_bvhs={o.name:tree(triangles(o)) for o in fixed}
    dome=fixed_bvhs['FittedDome02']
    hit=dome.ray_cast(Vector((0,8,.64)),Vector((0,-1,0)))[0]
    root=Vector((0,hit.y-.025,.64))
    curve,length=trajectory(root)
    gray=matte('Tail02_Graphite',(.069,.073,.078),.63)
    orange=matte('Tail02_OrangeEdging',(.8,.28,.065),.56)
    black=matte('Tail02_FlexibleBlack',(.012,.015,.017),.80)

    specifications={}
    for i,(a,b) in enumerate(zip(BREAKS,BREAKS[1:])):
        lo=a+(.006 if i else 0)
        hi=b-(.006 if i<7 else 0)
        def at(t):
            return lo+(hi-lo)*t
        sections=[(at(t),f) for t,f in [(0,.86),(.08,.97),(.24,1.03),(.76,1),
                                       (.89,.997),(.96,.94),(1,.81 if i<7 else .68)]]
        seat=None
        if i==0:
            neutral=tube_vertices(curve,0,sections)
            seat=[]
            for j,p in enumerate(neutral):
                surface=dome.ray_cast(Vector((p.x,8,p.z)),Vector((0,-1,0)))[0]
                if j<SIDES:
                    assert surface is not None
                    seat.append(surface.y-p.y-.004)
                else:
                    seat.append(max(0,surface.y-p.y+.038) if surface is not None else 0.)
            seat=[(v+seat[j//SIDES*SIDES+(-j)%SIDES])/2 for j,v in enumerate(seat)]
        name=f'Tail02_Segment{i+1:02d}'
        specifications[name]=(lambda t,sections=sections,seat=seat:tube_vertices(curve,t,sections,seat),
                              tube_faces(len(sections)),(gray,orange), (4*SIDES,6*SIDES) if i != 7 else None)
        if i<6:
            s=at(.51)
            specifications[f'Tail02_Fin{i+1:02d}']=(lambda t,s=s:rounded_fin(curve,t,s),
                                                     prism_faces(),(orange,),None)
    core_sections=[(.125+i*.850/100,.72) for i in range(101)]
    specifications['Tail02_FlexibleCore']=(lambda t:tube_vertices(curve,t,core_sections),
                                            tube_faces(len(core_sections)),(black,),None)
    parts={n:mesh_object(scene,n,fn(0),faces,mats,trim)
           for n,(fn,faces,mats,trim) in specifications.items()}
    proxies=model_proxy()
    bpy.context.view_layer.update()
    bodies={o.name:tree(triangles(o)) for o in proxies}
    rig=bpy.data.objects.new('Tail02_HeadYawPreview',None)
    scene.collection.objects.link(rig)
    for o in fixed+list(parts.values()):
        assert o.parent is None
        o.parent=rig
    scene.frame_start=1
    scene.frame_end=LAST
    scene.render.fps=FPS
    frame_coords={}
    for frame in range(1,LAST+1,2):
        time=(frame-1)/FPS
        frame_coords[frame]={n:fn(time) for n,(fn,*_) in specifications.items()}
        for n,o in parts.items():
            if frame==1:
                o.shape_key_add(name='Rest',from_mix=False)
                continue
            shape=o.shape_key_add(name=f'Sway {frame:03d}',from_mix=False)
            shape.data.foreach_set('co',[x for v in frame_coords[frame][n] for x in v])
            for f,value in ((frame-2,0),(frame,1),(frame+2,0)):
                shape.value=value
                shape.keyframe_insert('value',frame=f)
    for o in parts.values():
        for fcurve in o.data.shape_keys.animation_data.action.fcurves:
            for key in fcurve.keyframe_points:
                key.interpolation='LINEAR'
    gaps=[]
    trace=[]
    for frame in range(1,LAST+1):
        t=(frame-1)/FPS
        coords=frame_coords.get(frame)
        if coords is None:
            coords={n:[a.lerp(b,.5) for a,b in zip(v,frame_coords[frame+1][n])]
                    for n,v in frame_coords[frame-1].items()}
        rot,offset=rotation(t)
        rig.location=offset
        rig.rotation_euler.z=head_angle(t)
        rig.keyframe_insert('location',frame=frame)
        rig.keyframe_insert('rotation_euler',index=2,frame=frame)
        bvhs={n:BVHTree.FromPolygons(v,specifications[n][1]) for n,v in coords.items()}
        for n,bvh in bvhs.items():
            for old,fixed_bvh in fixed_bvhs.items():
                intersections=bvh.overlap(fixed_bvh)
                if old=='FittedDome02' and n=='Tail02_Segment01':
                    assert intersections and all(face<3*SIDES or face==6*SIDES for face,_ in intersections)
                else:
                    assert not intersections,(frame,n,old)
            world=BVHTree.FromPolygons([rot@v+offset for v in coords[n]],specifications[n][1])
            assert not any(world.overlap(b) for b in bodies.values()),(frame,n,'body')
        for a,b in combinations(bvhs,2):
            contact=bvhs[a].overlap(bvhs[b])
            if b=='Tail02_FlexibleCore' and 'Segment' in a:
                assert contact,(frame,a,b,"core disconnected")
                continue
            index=a[-2:]
            intended='Segment' in a and b==f'Tail02_Fin{index}'
            if intended:
                assert contact,(frame,a,b,'fin disconnected')
            else:
                assert not contact,(frame,a,b)
        for i in range(1,8):
            a=coords[f'Tail02_Segment{i:02d}'][-SIDES:]
            b=coords[f'Tail02_Segment{i+1:02d}'][:SIDES]
            gaps.append(min((x-y).length for x,y in zip(a,b)))
        curve_tip=sum(coords['Tail02_Segment08'][-SIDES:],Vector((0,0,0)))/SIDES
        trace.append({'frame':frame,'head_degrees':math.degrees(head_angle(t)),'tip_local_x':curve_tip.x})
    for name,frame in [('A Rest',1),('B Delayed sway',13),('C Decaying sway',65)]:
        scene.timeline_markers.new(name,frame=frame)
    camdata=bpy.data.cameras.new('Tail02 Motion Review')
    camdata.type='ORTHO'
    camdata.ortho_scale=6.9
    camera=bpy.data.objects.new('Tail02 Motion Review',camdata)
    scene.collection.objects.link(camera)
    look=Vector((0,1,-1.50))
    camera.location=look+Vector((4,10,2.3))
    camera.rotation_euler=(look-camera.location).to_track_quat('-Z','Y').to_euler()
    scene.camera=camera
    scene.name='ZardHeadTail02_REVIEW'
    scene['assembly_policy']='Fixed exterior; appearance preview only'
    scene.frame_set(1)
    bpy.context.view_layer.update()
    assert {o.name:state(o) for o in fixed}==snapshot
    rest_mirror=max(min((Vector((-p.x,p.y,p.z))-q).length for q in v)
                    for name,v in frame_coords[1].items() if 'Core' not in name for p in v)
    assert rest_mirror<1e-5,rest_mirror
    OUT.mkdir()
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
    protection=verify(TARGET)
    scene=bpy.context.scene
    assert {n:state(scene.objects[n]) for n in snapshot}==snapshot
    assert material_state([scene.objects[n] for n in materials])==materials
    for row in trace:
        scene.frame_set(row['frame'])
        o=scene.objects['Tail02_Segment08'].evaluated_get(bpy.context.evaluated_depsgraph_get())
        tip=sum((p.co for p in list(o.data.vertices)[-SIDES:]),Vector((0,0,0)))/SIDES
        assert abs(tip.x-row['tip_local_x'])<2e-5
    scene.frame_set(1)
    assert sha(PRIOR)==hashes[PRIOR.name] and sha(SOURCE)==hashes[SOURCE.name]
    report={'source_blends':hashes,'protection':protection,'rest_centerline_length':length,
            'root_xyz':list(root),'segments':8,'dorsal_fins':6,'minimum_corresponding_end_vertex_gap':min(gaps),
            'rest_mirror_distance':rest_mirror,'frames_audited':LAST,'unexpected_intersections':0,
            'intentional_contacts':['segment 01 to center of dome','each fin to its own shell',
                                    'black core passing through the segment interior'],
            'trace':trace,'animated_tip_trace_verified':True}
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()

"""Build and audit a hollow corrugated appearance hose with delayed sway."""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_inner_helmet_shell_01 import tree
from build_mouth_jaw_04 import triangles
from build_rear_shell_study_01 import material_state
from build_three_layer_helmet_03 import state
from build_zard_head_spikes_07 import TARGET as SOURCE
from verify_approved_mouth_jaw import ROOT, sha, verify

OUT=ROOT/'artifacts/zard-head-tail-01'
TARGET=OUT/'zard-head-tail-01.blend'
RIBS=35
STEPS=RIBS*7
SIDES=20
FPS=18
LAST=109
PIVOT=Vector((0,.96,-.18))


def matte(name,color,roughness):
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=(*color,1)
    mat.use_nodes=True
    bsdf=mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value=mat.diffuse_color
    bsdf.inputs['Roughness'].default_value=roughness
    return mat


def bezier(root):
    controls=[root,Vector((0,3.64,.74)),Vector((0,2.80,-1.83)),Vector((0,2.39,-3.82))]
    samples=[]
    for i in range(1201):
        t=i/1200
        u=1-t
        samples.append(controls[0]*u**3+controls[1]*(3*u*u*t)+controls[2]*(3*u*t*t)+controls[3]*t**3)
    lengths=[0.]
    for a,b in zip(samples,samples[1:]):
        lengths.append(lengths[-1]+(a-b).length)
    j=1
    centers=[]
    for i in range(STEPS+1):
        target=lengths[-1]*i/STEPS
        while lengths[j]<target:
            j+=1
        centers.append(samples[j-1].lerp(samples[j],(target-lengths[j-1])/(lengths[j]-lengths[j-1])))
    return centers,lengths[-1]


def head_angle(t):
    u=(t-.65)/2.9
    if not 0<u<1:
        return 0.
    return .31*math.sin(math.tau*1.60*u)*math.sin(math.pi*u)**2


def sway(t,s):
    phase=head_angle(t-.43*s)
    delay=-1.44*(phase-head_angle(t))*s**1.4
    after=max(0.,t-3.55)
    tail=.43*math.exp(-1.5*after)*math.sin(7.8*after)*s**2
    return delay+tail


def geometry(centers,t,seat=None):
    curve=[p+Vector((sway(t,i/STEPS),0,0)) for i,p in enumerate(centers)]
    points=[]
    for layer,inner in enumerate((False,True)):
        for i,p in enumerate(curve):
            s=i/STEPS
            tangent=(curve[min(i+1,STEPS)]-curve[max(i-1,0)]).normalized()
            a=Vector((1,0,0))
            a=(a-tangent*a.dot(tangent)).normalized()
            b=tangent.cross(a)
            radius=.248-.111*s
            # A smooth ridge profile follows the local tube frame through the bend.
            rib=(.5+.5*math.cos(math.tau*i/7))**2
            radius=radius-.060 if inner else radius+.040*rib
            for k in range(SIDES):
                angle=math.tau*k/SIDES
                v=p+radius*(a*math.cos(angle)+b*math.sin(angle))
                if seat is not None and i<30:
                    u=1-i/30
                    v.y+=seat[layer*SIDES+k]*u*u*(3-2*u)
                points.append(v)
    return points,curve


def hose_faces():
    faces=[]
    wall=(STEPS+1)*SIDES
    for i in range(STEPS):
        for k in range(SIDES):
            current=i*SIDES+k
            after=i*SIDES+(k+1)%SIDES
            f=(current,after,after+SIDES,current+SIDES)
            faces.append(f)
    faces+= [tuple(i+wall for i in reversed(f)) for f in faces]
    for ring in (0,STEPS):
        for k in range(SIDES):
            a=ring*SIDES+k
            b=ring*SIDES+(k+1)%SIDES
            f=(b,a,a+wall,b+wall)
            faces.append(f if ring==0 else tuple(reversed(f)))
    return faces


def model_proxy():
    material=matte('HumanGuide_CoolSlate',(.19,.24,.27),.89)
    proxies=[]
    for name,loc,scale in [
        ('Shoulders and torso',(0,.85,-3.09),(1.91,.71,1.30)),
        ('Neck',(0,.92,-1.93),(.49,.55,.69)),
    ]:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=20,location=loc)
        o=bpy.context.object
        o.name='TailReview_'+name
        o.scale=scale
        o.data.materials.append(material)
        for f in o.data.polygons:
            f.use_smooth=True
        proxies.append(o)
    return proxies


def rotation(t):
    matrix=Matrix.Rotation(head_angle(t),3,'Z')
    return matrix,PIVOT-matrix@PIVOT


def get_bvh(coords,faces):
    return BVHTree.FromPolygons(coords,faces)


def main():
    assert not OUT.exists()
    expected=json.loads(SOURCE.with_name('artifact-hashes.json').read_text())['sha256'][SOURCE.name]
    assert sha(SOURCE)==expected
    verify(SOURCE)
    scene=bpy.context.scene
    fixed=[o for o in scene.objects if o.type=='MESH']
    assert len(fixed)==19
    snapshot={o.name:state(o) for o in fixed}
    materials=material_state(fixed)
    geometry_by_part={o.name:triangles(o) for o in fixed}
    bvhs={n:tree(ts) for n,ts in geometry_by_part.items()}
    hit=bvhs['FittedDome02'].ray_cast(Vector((0,8,.74)),Vector((0,-1,0)))[0]
    assert hit is not None
    root=Vector((0,hit.y-.045,.74))
    centers,length=bezier(root)
    neutral,_=geometry(centers,0)
    wall=(STEPS+1)*SIDES
    seat=[]
    for v in [*neutral[:SIDES],*neutral[wall:wall+SIDES]]:
        surface=bvhs['FittedDome02'].ray_cast(Vector((v.x,8,v.z)),Vector((0,-1,0)))[0]
        assert surface is not None
        seat.append(surface.y-v.y-.016)
    rest,rest_curve=geometry(centers,0,seat)
    for v in [*rest[:SIDES],*rest[wall:wall+SIDES]]:
        surface=bvhs['FittedDome02'].ray_cast(Vector((v.x,8,v.z)),Vector((0,-1,0)))[0]
        assert abs(surface.y-v.y-.016)<1e-6
    faces=hose_faces()
    mesh=bpy.data.meshes.new('Tail01_ContinuousCorrugatedWall')
    mesh.from_pydata(rest,[],faces)
    mesh.update()
    hose=bpy.data.objects.new('Tail01_HollowCorrugatedHose',mesh)
    scene.collection.objects.link(hose)
    mesh.materials.append(matte('Tail01_MatteBrownBlack',(.028,.019,.014),.71))
    mesh.materials.append(matte('Tail01_Inside',(.011,.007,.006),.87))
    exterior_faces=STEPS*SIDES
    for f in mesh.polygons:
        f.use_smooth=f.index<2*exterior_faces
        if exterior_faces<=f.index<2*exterior_faces:
            f.material_index=1
    proxies=model_proxy()
    bpy.context.view_layer.update()
    proxy_bvhs={o.name:tree(triangles(o)) for o in proxies}
    rig=bpy.data.objects.new('Tail01_HeadYawPreview',None)
    scene.collection.objects.link(rig)
    for o in fixed+[hose]:
        assert o.parent is None
        o.parent=rig
    scene.frame_start=1
    scene.frame_end=LAST
    scene.render.fps=FPS
    frame_cache={}
    hose.shape_key_add(name='A - resting hose',from_mix=False)
    for frame in range(1,LAST+1,2):
        coords,curve=geometry(centers,(frame-1)/FPS,seat)
        frame_cache[frame]=(coords,curve)
        if frame==1:
            continue
        key=hose.shape_key_add(name=f'Sway {frame:03d}',from_mix=False)
        key.data.foreach_set('co',[component for vector in coords for component in vector])
        for f,v in ((frame-2,0),(frame,1),(frame+2,0)):
            key.value=v
            key.keyframe_insert('value',frame=f)
    for fcurve in hose.data.shape_keys.animation_data.action.fcurves:
        for key in fcurve.keyframe_points:
            key.interpolation='LINEAR'

    intersections=[]
    root_counts=[]
    traces=[]
    min_bend=math.inf
    min_step=math.inf
    for frame in range(1,LAST+1):
        time=(frame-1)/FPS
        if frame in frame_cache:
            coords,curve=frame_cache[frame]
        else:
            prev,nxt=frame_cache[frame-1],frame_cache[frame+1]
            coords,curve=([a.lerp(b,.5) for a,b in zip(g,h)] for g,h in zip(prev,nxt))
        rot,offset=rotation(time)
        rig.location=offset
        rig.rotation_euler.z=head_angle(time)
        rig.keyframe_insert(data_path='location',frame=frame)
        rig.keyframe_insert(data_path='rotation_euler',index=2,frame=frame)
        tail=get_bvh(coords,faces)
        for name,bvh in bvhs.items():
            if name=='HeadEnvelope_Provisional':
                continue
            overlaps=tail.overlap(bvh)
            if name=='FittedDome02':
                wall=(STEPS+1)*SIDES
                rings=[(vert%wall)//SIDES for i,_ in overlaps for vert in faces[i]]
                assert overlaps and max(rings)<=15,(frame,max(rings,default=-1))
                root_counts.append(len(overlaps))
            elif overlaps:
                intersections.append((frame,name,len(overlaps)))
        world=get_bvh([rot@v+offset for v in coords],faces)
        for name,bvh in proxy_bvhs.items():
            overlaps=world.overlap(bvh)
            if overlaps:
                intersections.append((frame,name,len(overlaps)))
        for a,b,c in zip(curve,curve[1:],curve[2:]):
            u,v=b-a,c-b
            min_step=min(min_step,u.length,v.length)
            angle=u.angle(v)
            if angle>1e-6:
                min_bend=min(min_bend,(u.length+v.length)/2/angle)
        traces.append({'frame':frame,'head_degrees':math.degrees(head_angle(time)),
                       'tip_local_x':curve[-1].x,'tip_world_x':(rot@curve[-1]+offset).x})
    assert not intersections,intersections[:12]
    assert min_bend>.30 and min_step>0
    assert max(abs(r['tip_local_x']) for r in traces[67:88])>.06
    assert abs(traces[-1]['tip_local_x'])<.03
    for name,frame in [('A Rest',1),('B Head yaw and lag',13),('C Decaying sway',65)]:
        scene.timeline_markers.new(name,frame=frame)
    camera_data=bpy.data.cameras.new('Tail01 Motion Review')
    camera_data.type='ORTHO'
    camera_data.ortho_scale=6.9
    camera=bpy.data.objects.new('Tail01 Motion Review',camera_data)
    scene.collection.objects.link(camera)
    look=Vector((0,1,-1.56))
    camera.location=look+Vector((4,10,2.3))
    camera.rotation_euler=(look-camera.location).to_track_quat('-Z','Y').to_euler()
    scene.camera=camera
    scene.name='ZardHeadTail01_REVIEW'
    scene['assembly_policy']='Fixed exterior; motion preview only; physical donning untested'
    scene.frame_set(1)
    bpy.context.view_layer.update()
    assert {o.name:state(o) for o in fixed}==snapshot
    OUT.mkdir()
    bpy.ops.wm.save_as_mainfile(filepath=str(TARGET))
    hose_name=hose.name
    report={'source_sha256':expected,'prototype_sha256':sha(TARGET),
            'parameters':{'root':list(root),'dome_surface_at_axis':list(hit),'tip_rest':list(rest_curve[-1]),
                          'centerline_rest_length':length,'rib_count':RIBS,
                          'first_rib_diameter':.576,'last_rib_diameter':.354,'sample_pitch':length/RIBS},
            'movement':'Analytic delay and damped sine; tube shape keys every other frame',
            'frames_audited':LAST,'dome_end_rim_seat_depth':.016,'fitted_rim_vertices':len(seat),'root_overlap_pairs_range':[min(root_counts),max(root_counts)],
            'unexpected_intersections':intersections,'minimum_sampled_bend_radius':min_bend,
            'min_adjacent_center_distance':min_step,'trace':traces,'trial_spikes':'07 displayed; selection pending',
            'protection':verify(TARGET)}
    scene=bpy.context.scene
    assert {n:state(scene.objects[n]) for n in snapshot}==snapshot
    assert material_state([scene.objects[n] for n in materials])==materials
    assert sha(SOURCE)==expected
    animated_hose=scene.objects[hose_name]
    for row in traces:
        scene.frame_set(row['frame'])
        eval_hose=animated_hose.evaluated_get(bpy.context.evaluated_depsgraph_get())
        tip=list(eval_hose.data.vertices)[STEPS*SIDES:(STEPS+1)*SIDES]
        tip_position=sum((v.co for v in tip),Vector((0,0,0)))/SIDES
        assert abs(tip_position.x-row['tip_local_x'])<2e-5
        assert abs((eval_hose.matrix_world@tip_position).x-row['tip_world_x'])<2e-5
    scene.frame_set(1)
    report['saved_animation_trace_verified']=True
    (OUT/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()

"""Reconstruct face depth and eye apertures; preserve the rounded shell and all old scenes."""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt, tessellate_polygon
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).resolve().parent))
from front_geometry import ROOT,load,xyz
from face_appearance_geometry import eye_point
from multireference_face_geometry import config,vertex,PANELS,mouth_delta,reflect,inside_polygon

p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--skip-render',action='store_true')
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
out=a.output_dir.resolve()
if not out.is_relative_to(ROOT/'outputs') or (out.exists() and any(out.iterdir())):raise ValueError('New empty outputs/ directory required')
out.mkdir(parents=True,exist_ok=True)
c=config();source=ROOT/c['source_blend']
assert hashlib.sha256(source.read_bytes()).hexdigest()==c['source_sha256']
manifest=json.loads((ROOT/'references/manifest.json').read_text())
for ref in manifest['references']:
    assert hashlib.sha256((ROOT/'references'/ref['path']).read_bytes()).hexdigest()==ref['sha256'],ref['id']
base_dir=source.parent
hashes=json.loads((base_dir/'artifact-hashes.json').read_text())['files']
assert hashes[source.name]==c['source_sha256']
bpy.ops.wm.open_mainfile(filepath=str(source))
base=bpy.data.scenes['Surface_After']
for s in bpy.data.scenes:s.use_fake_user=True


def clone_scene(name,prefix):
    scene=base.copy();scene.name=name;scene.use_fake_user=True
    for obj in list(scene.collection.objects):scene.collection.objects.unlink(obj)
    for col in list(scene.collection.children):scene.collection.children.unlink(col)
    col=bpy.data.collections.new(name+'_ProtectedSource');scene.collection.children.link(col)
    mapping={}
    for obj in base.objects:
        clone=obj.copy();clone.name=prefix+obj.name;clone['reconstruction_source']=obj.name
        col.objects.link(clone);mapping[obj.name]=clone
    scene.camera=mapping[base.camera.name]
    return scene,mapping

before,old=clone_scene('Reconstruction_Before','ReconBefore_')
after,mapping=clone_scene('MultiReference_Face_Trial','ReconSource_')
bpy.context.window.scene=after
parts=bpy.data.collections.new('Reconstructed_Face_Depth_Hypothesis');after.collection.children.link(parts)
red=bpy.data.materials['Prototype red']
# Use the existing ridge material, without changing its shader.
source_ridge=next(o for o in base.objects if o.type=='CURVE' and o.name.endswith('Ridge_00'))
line=source_ridge.data.materials[0]


def mesh(name,vertices,faces,category,material=red):
    data=bpy.data.meshes.new(name);data.from_pydata(vertices,[],faces);data.update()
    bm=bmesh.new();bm.from_mesh(data);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(data);bm.free()
    obj=bpy.data.objects.new(name,data);parts.objects.link(obj);data.materials.append(material)
    obj['reconstruction_region']=category;obj['status']=c['status']
    return obj


def pair(name,vertices,faces,category,material=red):
    result=[]
    for side in ('L','R'):
        v,f=reflect(vertices,faces) if side=='R' else (vertices,faces)
        obj=mesh('Recon_'+name+'_'+side,v,f,category,material);obj['side']=side;result.append(obj)
    return result

hidden=[]
for name,obj in mapping.items():
    if obj.hide_render:continue
    legacy_face=(obj.type=='MESH' and obj.get('category') in ('cheek','jaw')) or any(name.endswith(s) for s in ('ForeheadLeftUpper','ForeheadRightUpper','ForeheadLeftLower','ForeheadRightLower','NoseLeft','NoseRight','MouthLeftSeam','MouthRightSeam'))
    legacy_lines=obj.type=='CURVE' and ('Ridge_' in name or name.endswith('OuterContour'))
    legacy_housing=obj.get('category')=='eye' and 'EyeHousing_' in name
    if legacy_face or legacy_lines or legacy_housing:
        obj.hide_render=True;obj.hide_viewport=True;obj['reconstruction_hidden']=True;hidden.append(name)

# Explicit triangulation on the left, followed by reflection, preserves true surface symmetry.
landmark_records={}
for name,names in PANELS.items():
    if name=='Cheek':continue
    v=[vertex(n) for n in names]
    vectors=[Vector((p[0],p[2],0)) for p in v]
    faces=[tuple(tri) for tri in tessellate_polygon([vectors])]
    suffix={'ForeheadUpper':'ForeheadLeftUpper','ForeheadLower':'ForeheadLeftLower','Nose':'NoseLeft','MouthSeam':'MouthLeftSeam','Jaw':'FacetedJaw_L'}[name]
    source_part=next(o for o in base.objects if not o.hide_render and o.name.endswith(suffix))
    pair(name,v,faces,name.lower(),source_part.data.materials[0])
    landmark_records[name]={'landmarks':names,'coordinates_left':v}

# Cheek with an actual eye aperture. Constrained edges prevent triangles crossing the hole.
outer=[vertex(n) for n in PANELS['Cheek']]
ring=[eye_point(2*3.141592653589793*i/c['eye']['ring_samples'],1,c['eye']['opening_depth']) for i in range(c['eye']['ring_samples'])]
inputs=outer+ring;count=len(outer);n=len(ring)
points=[Vector((p[0],p[2])) for p in inputs]
edges=[(i,(i+1)%count) for i in range(count)]+[(count+i,count+(i+1)%n) for i in range(n)]
coords,_,triangles,orig,_,_=delaunay_2d_cdt(points,edges,[],0,1e-8)
cheek=[]
for pos,ids in zip(coords,orig):
    if not ids:raise ValueError('Unexpected CDT intersection; review aperture vs face outline')
    p0=inputs[ids[0]]
    if (pos-points[ids[0]]).length>1e-7:raise ValueError('CDT moved a design point')
    cheek.append((p0[0],p0[1],p0[2]))
outer2=[(p[0],p[2]) for p in outer];hole2=[(p[0],p[2]) for p in ring]
faces=[]
for face in triangles:
    center=(sum(cheek[i][0] for i in face)/len(face),sum(cheek[i][2] for i in face)/len(face))
    if inside_polygon(center,outer2) and not inside_polygon(center,hole2):faces.append(tuple(face))
landmark_records['CheekSocket']={'landmarks':PANELS['Cheek'],'landmark_vertex_indices':{name:next(j for j,ids in enumerate(orig) if i in ids) for i,name in enumerate(PANELS['Cheek'])},'aperture_vertex_indices':[next(j for j,ids in enumerate(orig) if count+i in ids) for i in range(n)]}
cheek_objects=pair('CheekSocket',cheek,faces,'cheek')
for obj in cheek_objects:
    for polygon in obj.data.polygons:polygon.use_smooth=True
# Cavity wall goes behind the armor lip; a slight widening avoids coplanar eye-ring sidewalls.
back=[eye_point(2*3.141592653589793*i/n,1.015,c['eye']['well_back_depth']) for i in range(n)]
v=ring+back
f=[tri for i in range(n) for tri in ((i,(i+1)%n,n+(i+1)%n),(i,n+(i+1)%n,n+i))]
pair('EyeWell',v,f,'eye-well')

# Recess existing visual eye components, keeping their exact projected outlines and colors.
eye_changes=[];mouth_changes=[]
for name,obj in mapping.items():
    if obj.hide_render or obj.type!='MESH':continue
    if obj.get('category')=='eye':
        if 'EyeOuterRing_' in name:shift=c['eye']['outer_front_depth']-.055
        elif 'EyeDarkDish_' in name:shift=c['eye']['dish_depth']-.042
        elif 'EyeInnerSegment_' in name:shift=c['eye']['inner_segment_front_depth']-.052
        else:continue
        obj.data=obj.data.copy()
        for p0 in obj.data.vertices:p0.co.y-=shift
        obj['reconstruction_modified']=True;eye_changes.append({'source':name,'depth_shift':shift})
    elif obj.get('category')=='mouth':
        obj.data=obj.data.copy()
        for p0 in obj.data.vertices:p0.co.y-=mouth_delta(p0.co.x,p0.co.z)
        obj['reconstruction_modified']=True;mouth_changes.append(name)

# Return surfaces from newly projected facial outline to the UNCHANGED rounded shell rim.
shell=next(o for o in base.objects if o.name.endswith('Continuous_Helmet_Envelope'))
old_rim=[tuple(v.co) for v in shell.data.vertices[:int(shell['front_ring_points'])]]
arch=json.loads((ROOT/'design/integrated-helmet.json').read_text())['front_arch']
front=[]
for i in range(len(arch)-1):
    pa,pb=vertex(arch[i]),vertex(arch[i+1])
    for j in range(4):front.append(tuple(x*(1-j/4)+y*(j/4) for x,y in zip(pa,pb)))
front.append(vertex(arch[-1]))
assert len(front)==len(old_rim)
# Start from one half and explicitly mirror all rows, including source float32 X/Z.
v=[];steps=c['temple_return_steps'];m=len(front)
for row in range(steps+1):
    t=row/steps
    band=[tuple(a*(1-t)+b*t for a,b in zip(p,q)) for p,q in zip(front,old_rim)]
    for j in range(m//2):band[-1-j]=(-band[j][0],band[j][1],band[j][2])
    band[m//2]=(0,band[m//2][1],band[m//2][2])
    v.extend(band)
f=[]
for row in range(steps):
    for j in range(m//2):
        x=row*m+j;triangles=[(x,x+1,x+1+m),(x,x+1+m,x+m)]
        for tri in triangles:
            f.append(tri)
            f.append(tuple((idx//m)*m+(m-1-idx%m) for idx in reversed(tri)))
mesh('Recon_TempleAndJawReturn',v,f,'temple-return')

# Recreate only design ridge strokes at the new landmark depths.
for i,names in enumerate(load()['ridges'][:4]):
    data=bpy.data.curves.new('Recon_Ridge_%02d'%i,'CURVE');data.dimensions='3D'
    data.bevel_depth=source_ridge.data.bevel_depth;data.bevel_resolution=source_ridge.data.bevel_resolution
    spline=data.splines.new('POLY');spline.points.add(len(names)-1)
    for point,name in zip(spline.points,names):
        x,y,z=vertex(name);point.co=(x,y-.002,z,1)
    obj=bpy.data.objects.new(data.name,data);parts.objects.link(obj);data.materials.append(line);obj['reconstruction_region']='ridge'

meta={'baseline_commit':c['baseline_commit'],'source_sha256':c['source_sha256'],
      'references':manifest['references'],'hidden_source_copies':hidden,'new_landmark_geometry':landmark_records,
      'eye_depth_changes':eye_changes,'mouth_depth_changes':mouth_changes,
      'cheek_aperture':{'samples':n,'mesh_vertices':len(cheek),'triangles':len(faces),'opening_depth':c['eye']['opening_depth']},
      'before_render_reuse':{},'views':{}}
views=('front','left','right','oblique','oblique-left','rear','top')
for scene,role,objects in [(before,'before',old),(after,'after',mapping)]:
    bpy.context.window.scene=scene;bpy.context.view_layer.update()
    scene.cycles.samples=32;scene.cycles.device='CPU';scene.cycles.use_denoising=False
    for view in views:
        original=base.objects['SurfaceAfter_TrialReview_'+view]
        camera=objects[original.name];scene.camera=camera
        w,h=(1195,1536) if view=='front' else (960,960)
        scene.render.resolution_x=w;scene.render.resolution_y=h;scene.render.resolution_percentage=100
        scene.render.filepath=str(out/(role+'-'+view+'.png'))
        if not a.skip_render:
            if role=='before':
                image=base_dir/('after-'+view+'.png');sha=hashlib.sha256(image.read_bytes()).hexdigest()
                assert sha==hashes[image.name]
                shutil.copy2(image,out/('before-'+view+'.png'));meta['before_render_reuse'][view]={'source':str(image.relative_to(ROOT)),'sha256':sha}
            else:bpy.ops.render.render(write_still=True)
        if role=='after':
            boxes={}
            for region in ('eye','nose','cheek','jaw','spike'):
                points=[]
                for obj in scene.objects:
                    if obj.hide_render or obj.type!='MESH':continue
                    category=obj.get('reconstruction_region',obj.get('category'))
                    if category!=region or obj.get('side','L')!='L':continue
                    points.extend(world_to_camera_view(scene,camera,obj.matrix_world@p0.co) for p0 in obj.data.vertices)
                if points:
                    boxes[region]=[max(0,int(min(p.x for p in points)*w)-24),max(0,int((1-max(p.y for p in points))*h)-24),min(w,int(max(p.x for p in points)*w)+25),min(h,int((1-min(p.y for p in points))*h)+25)]
            meta['views'][view]={'resolution':[w,h],'camera_matrix':[list(row) for row in camera.matrix_world],'ortho_scale':camera.data.ortho_scale,'detail_boxes':boxes}
    scene.camera=objects['SurfaceAfter_TrialReview_front'];scene.render.resolution_x=1195;scene.render.resolution_y=1536
bpy.context.window.scene=after;after.render.filepath='//after-front.png';after['status']=c['status']
bpy.ops.wm.save_as_mainfile(filepath=str(out/'zard-multireference-face-trial.blend'))
(out/'parameters.json').write_text(json.dumps(c,indent=2)+'\n')
(out/'build-report.json').write_text(json.dumps(meta,indent=2)+'\n')
print('PASS: depth reconstruction, real eye apertures, fixed rounded shell and seven matched views')

"""Non-destructive surface review from the approved rounded silhouette baseline."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0, str(Path(__file__).resolve().parent))
from front_geometry import ROOT
from surface_refinement_geometry import fair_front_band, mirrored_triangles

p=argparse.ArgumentParser()
p.add_argument('--output-dir', type=Path, required=True)
p.add_argument('--skip-render', action='store_true')
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
out=args.output_dir.resolve()
if not out.is_relative_to(ROOT/'outputs') or (out.exists() and any(out.iterdir())):
    raise ValueError('New empty outputs/ directory required')
out.mkdir(parents=True, exist_ok=True)
c=json.loads((ROOT/'design/surface-refinement.json').read_text())
source=ROOT/c['source_blend']
assert hashlib.sha256(source.read_bytes()).hexdigest()==c['source_sha256']
bpy.ops.wm.open_mainfile(filepath=str(source))
base=bpy.data.scenes['Integrated_Helmet_Trial']
for scene in bpy.data.scenes: scene.use_fake_user=True


def clone_scene(name, prefix):
    s=base.copy(); s.name=name; s.use_fake_user=True
    for o in list(s.collection.objects): s.collection.objects.unlink(o)
    for col in list(s.collection.children): s.collection.children.unlink(col)
    col=bpy.data.collections.new(name+'_Parts'); s.collection.children.link(col)
    mapping={}
    for obj in base.objects:
        obj2=obj.copy(); obj2.name=prefix+obj.name
        obj2['surface_source_object']=obj.name
        col.objects.link(obj2); mapping[obj.name]=obj2
    s.camera=mapping[base.camera.name]
    return s,col,mapping

before,bc,bm=clone_scene('Surface_Before', 'SurfaceBefore_')
after,col,mapping=clone_scene('Surface_After', 'SurfaceAfter_')
bpy.context.window.scene=after


def replace_mesh(obj, vertices, faces):
    old=obj.data
    mesh=bpy.data.meshes.new(obj.name+'_RefinedMesh')
    mesh.from_pydata(vertices, [], faces); mesh.update()
    for material in old.materials: mesh.materials.append(material)
    bm=bmesh.new(); bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh); bm.free()
    obj.data=mesh
    obj['surface_modified']=True
    return mesh

body=mapping['Continuous_Helmet_Envelope']
original=[tuple(v.co) for v in body.data.vertices]
n=int(body['front_ring_points'])
vertices=fair_front_band(original,n,c['front_band_rows'],c['front_band_fairing_weight'],c['front_band_max_displacement_units'])
faces=mirrored_triangles(vertices,[tuple(f.vertices) for f in body.data.polygons])
mesh=replace_mesh(body,vertices,faces)
for face in mesh.polygons: face.use_smooth=True
shell_tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(f.vertices) for f in mesh.polygons])
# Keep all front vertices and the left panel tessellation; reflect triangles on the right.
# Remove only obsolete rear caps and side walls. This is a zero-thickness appearance surface.
panels=[]
for label in ('Cheek','Jaw'):
    left=mapping['Trial_Faceted'+label+'_L']
    old_mesh=left.data
    old_mesh.calc_loop_triangles()
    v=[tuple(p.co) for p in old_mesh.vertices[:len(old_mesh.vertices)//2]]
    f=[tuple(t.vertices) for t in old_mesh.loop_triangles if t.polygon_index==0]
    replace_mesh(left,v,f)
    right=mapping['Trial_Faceted'+label+'_R']
    replace_mesh(right,[(-x,y,z) for x,y,z in v],[tuple(reversed(t)) for t in f])
    panels.extend([left['surface_source_object'],right['surface_source_object']])

# Preserve each front triangular spike design. Extend the root toward the shell,
# stopping at the FIRST actual shell hit instead of retaining a buried rear apex.
roots=[]
for level in ('upper','middle','lower'):
    left=mapping['Trial_Spike_'+level+'_L']
    front=[v.co.copy() for v in left.data.vertices[:3]]
    tip,a,b=front
    start=[a,b,(a+b)/2]
    root=[]
    for i,origin in enumerate(start):
        target=Vector((origin.x,c['spike_root_target_y']+(c['spike_root_center_y_offset'] if i==2 else 0),origin.z))
        support,_,support_face,_=shell_tree.find_nearest(target)
        direction=support-origin
        hit,normal,face,distance=shell_tree.ray_cast(origin,direction.normalized(),direction.length+1e-6)
        if hit is None:
            hit,face,distance=support,support_face,direction.length
        root.append(hit)
        roots.append({'level':level,'sample':i,'front':list(origin),'shell_hit':list(hit),'shell_face':face,'distance_units':distance})
    v=[tuple(p) for p in front+root]
    # The concealed old rear apex is replaced by a shell-seated open root.
    f=[(0,2,1),(0,1,3),(0,3,5),(0,5,4),(0,4,2),(1,2,4),(1,4,3)]
    replace_mesh(left,v,f)
    right=mapping['Trial_Spike_'+level+'_R']
    replace_mesh(right,[(-x,y,z) for x,y,z in v],[tuple(reversed(face)) for face in f])

views={v:base.objects['TrialReview_'+v] for v in ('front','left','right','oblique','oblique-left','rear','top')}
meta={'source_sha256':c['source_sha256'],'modified_source_objects':sorted([name for name,obj in mapping.items() if obj.get('surface_modified')]),'panels_front_only':panels,'spike_root_samples_left':roots,'views':{}}
for scene,role,objects in [(before,'before',bm),(after,'after',mapping)]:
    bpy.context.window.scene=scene
    scene.cycles.samples=32; scene.cycles.use_denoising=False; scene.cycles.device='CPU'
    for name,source_camera in views.items():
        camera=objects[source_camera.name]
        scene.camera=camera
        scene.render.resolution_x,scene.render.resolution_y=(1195,1536) if name=='front' else (960,960)
        scene.render.resolution_percentage=100
        scene.render.filepath=str(out/(role+'-'+name+'.png'))
        if not args.skip_render: bpy.ops.render.render(write_still=True)
        if role=='after':
            boxes={}
            for region,category in [('spike','spike'),('cheek','cheek')]:
                points=[world_to_camera_view(scene,camera,o.matrix_world@v.co) for o in scene.objects if o.type=='MESH' and not o.hide_render and o.get('category')==category and o.get('side')=='R' for v in o.data.vertices]
                w,h=scene.render.resolution_x,scene.render.resolution_y
                boxes[region]=[max(0,int(min(p.x for p in points)*w)-32),max(0,int((1-max(p.y for p in points))*h)-32),min(w,int(max(p.x for p in points)*w)+33),min(h,int((1-min(p.y for p in points))*h)+33)]
            meta['views'][name]={'resolution':[scene.render.resolution_x,scene.render.resolution_y],'camera_matrix':[list(r) for r in camera.matrix_world],'ortho_scale':camera.data.ortho_scale,'detail_boxes':boxes}
    scene.camera=objects[views['front'].name]
    scene.render.resolution_x,scene.render.resolution_y=1195,1536
bpy.context.window.scene=after
after.render.filepath='//after-front.png'
after['status']=c['status']
after['surface_notes']='Local front-band fairing; exact front face polygons; shell-seated spike roots. Open, zero-thickness appearance surfaces; no manufacturing joints.'
bpy.ops.wm.save_as_mainfile(filepath=str(out/'zard-surface-refined.blend'))
(out/'parameters.json').write_text(json.dumps(c,indent=2)+'\n')
(out/'build-report.json').write_text(json.dumps(meta,indent=2)+'\n')
print('PASS: surface refinement saved')

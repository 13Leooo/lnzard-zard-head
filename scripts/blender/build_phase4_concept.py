"""Independent coarse concept blockout; never loads any prior Blender or landmark file."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
sys.path.insert(0,str(Path(__file__).resolve().parent))
from phase4_concept_tools import ROOT,config,camera,signature,STANDARD

p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,required=True)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:]);out=a.output_dir.resolve()
if not out.is_relative_to(ROOT/'outputs') or (out.exists() and any(out.iterdir())):raise ValueError('New empty outputs/ required')
out.mkdir(parents=True,exist_ok=True);c=config()
refs=json.loads((ROOT/'references/manifest.json').read_text())
for r in refs['references']:assert hashlib.sha256((ROOT/'references'/r['path']).read_bytes()).hexdigest()==r['sha256']
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene;s.name='ConceptA_Blockout';s['status']=c['status'];s.unit_settings.system='NONE'


def material(name,color,rough=.62):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    node=m.node_tree.nodes.get('Principled BSDF');node.inputs['Base Color'].default_value=(*color,1);node.inputs['Roughness'].default_value=rough;node.inputs['Metallic'].default_value=.05
    return m

red=material('ConceptA_Red',(.25,.016,.026));redlight=material('ConceptA_FacetRed',(.33,.025,.033));dark=material('ConceptA_Dark',(.008,.012,.02));blue=material('ConceptA_Blue',(.02,.32,.75));orange=material('ConceptA_Orange',(.85,.17,.018))


def mesh(name,vertices,faces,mat,desired=None,smooth=False):
    data=bpy.data.meshes.new('ConceptA_'+name);data.from_pydata(vertices,[],faces);data.update()
    if desired is not None:
        for poly in data.polygons:
            if poly.normal.dot(Vector(desired))<0:poly.flip()
    for poly in data.polygons:poly.use_smooth=smooth
    obj=bpy.data.objects.new('ConceptA_'+name,data);s.collection.objects.link(obj);data.materials.append(mat);obj['status']='Rough review blockout, not final topology'
    return obj


def pair(name,vertices,faces,mat,desired=None,smooth=False):
    mesh(name+'_L',vertices,faces,mat,desired,smooth)
    mirrored=[(-x,y,z) for x,y,z in vertices];flipped=[tuple(reversed(f)) for f in faces]
    direction=(-desired[0],desired[1],desired[2]) if desired is not None else None
    mesh(name+'_R',mirrored,flipped,mat,direction,smooth)


def curve(name,points,mat,radius=.012):
    data=bpy.data.curves.new('ConceptA_'+name,'CURVE');data.dimensions='3D';data.bevel_depth=radius;data.bevel_resolution=0
    spline=data.splines.new('POLY');spline.points.add(len(points)-1)
    for p,v in zip(spline.points,points):p.co=(*v,1)
    obj=bpy.data.objects.new(data.name,data);s.collection.objects.link(obj);data.materials.append(mat)

points=c['points']
for name,ids in c['left_panels'].items():
    if name.startswith(('forehead','nose','jaw_front')):normal=(0,-1,0)
    elif name.startswith('crown'):normal=(0,0,1)
    elif name in ('chin_underside','lower_return','neck_rear_return'):normal=(0,0,-1)
    elif name.startswith('rear_') and name!='rear_jaw':normal=(0,1,0)
    else:normal=(-1,0,0)
    pair(name,[points[n] for n in ids],[tuple(range(len(ids)))],redlight if name=='forehead_lower' else red,normal)

# A small coarse opening gives the concept's circular eye a definite seat; no production housing.
eye=c['eye'];center=Vector(eye['center_left']);angle=math.radians(eye['outward_degrees']);elev=math.radians(eye['elevation_degrees'])
normal=Vector((-math.sin(angle)*math.cos(elev),-math.cos(angle)*math.cos(elev),math.sin(elev)))
u=Vector((math.cos(angle),-math.sin(angle),0));v=normal.cross(u);N=eye['segments']


def circle(radius,offset):return [tuple(center+normal*offset+radius*(math.cos(2*math.pi*i/N)*u+math.sin(2*math.pi*i/N)*v)) for i in range(N)]


def annulus(name,outer,inner,offset,mat,start=0,end=2*math.pi,steps=None):
    count=N if steps is None else steps
    closed=steps is None
    ts=[start+(end-start)*i/count for i in range(count if closed else count+1)]
    coords=[tuple(center+normal*offset+radius*(math.cos(t)*u+math.sin(t)*v)) for radius in (outer,inner) for t in ts]
    n=len(ts);faces=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n if closed else n-1)]
    pair(name,coords,faces,mat,normal)

outer=[points[n] for n in c['cheek_outer']];rim=circle(eye['opening_radius'],.035);inputs=outer+rim;n=len(outer)
coords=[Vector((p[0],p[2])) for p in inputs];edges=[(i,(i+1)%n) for i in range(n)]+[(n+i,n+(i+1)%N) for i in range(N)]
verts,_,triangles,orig,_,_=delaunay_2d_cdt(coords,edges,[],0,1e-8)
if any(not ids for ids in orig):raise ValueError('Concept eye intersects outer contour; adjust design hypothesis')
verts3=[inputs[ids[0]] for ids in orig]


def inside(p,polygon):
    x,y=p;hit=False
    for a,b in zip(polygon,polygon[1:]+polygon[:1]):
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:hit=not hit
    return hit

boundary=[(p[0],p[2]) for p in outer];hole=[(p[0],p[2]) for p in rim];faces=[]
for f in triangles:
    p=(sum(verts3[i][0] for i in f)/len(f),sum(verts3[i][2] for i in f)/len(f))
    if inside(p,boundary) and not inside(p,hole):faces.append(tuple(f))
pair('eye_surround',verts3,faces,red,(0,-1,0),True)
back=circle(eye['radius'], -.025);pair('eye_seat',rim+back,[(i,(i+1)%N,N+(i+1)%N,N+i) for i in range(N)],red,normal,True)
annulus('blue_eye',eye['radius'],eye['radius']*.88,.012,blue)
pair('dark_eye',circle(eye['radius']*.89,-.010),[tuple(range(N))],dark,normal)
for j in range(12):annulus('inner_segment_%02d'%j,.195,.158,-.002,orange,j*2*math.pi/12,(j+.7)*2*math.pi/12,3)

# Fixed V-shaped identity mark, without electronics or a manufactured grille.
pair('mouth',[points[n] for n in ('mouth_L','mouth_C','v_C')],[(0,1,2)],dark,(0,-1,0))
left=points['mouth_L'];right=[-left[0],left[1],left[2]]
curve('mouth_upper',[left,points['mouth_C'],right],orange,.014)
curve('mouth_V',[left,points['v_C'],right],orange,.014)
for row in c['spikes']:
    x,y,z=row['base_left'];vertices=[row['tip_left'],(x,y-.14,z+.03),(x,y+.16,z-.03),(x-c['spike_base_width'],y,z-.06)]
    pair('spike_'+row['name'],vertices,[(0,2,1),(0,1,3),(0,3,2),(1,2,3)],red)

# Only the pre-existing design's identity lines, not extra ornament or manufacturing seams.
for side,sign in [('L',1),('R',-1)]:
    pts=[points[n] for n in ('top_C','brow_C','nose_ridge_C','nose_C')]
    if side=='L':curve('central_ridge',pts,dark,.006)
    curve('face_ridge_'+side,[(sign*p[0],p[1]-.004,p[2]) for p in [points[n] for n in ('top_L','brow_L','nose_side_L','nose_C')]],dark,.006)

s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=24;s.cycles.use_denoising=False
s.render.film_transparent=True;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA'
s.render.resolution_x=s.render.resolution_y=960;s.render.resolution_percentage=100
s.view_settings.view_transform='Standard';s.view_settings.look='None';s.view_settings.exposure=0
world=bpy.data.worlds.new('ConceptReviewWorld');world.use_nodes=True;world.node_tree.nodes['Background'].inputs['Color'].default_value=(.18,.18,.18,1);world.node_tree.nodes['Background'].inputs['Strength'].default_value=.5;s.world=world
for name,location,power,size in [('key',(4,-5,6),950,5),('fill',(-4,-2,3),700,4),('rear',(1,4,4),900,3)]:
    data=bpy.data.lights.new('ConceptReviewLight_'+name,'AREA');obj=bpy.data.objects.new(data.name,data);s.collection.objects.link(obj);obj.location=location;obj.rotation_euler=(Vector(c['view_target'])-obj.location).to_track_quat('-Z','Y').to_euler();data.energy=power;data.shape='DISK';data.size=size
cams={name:camera(s,'Review_'+name,*pose,c['view_target'],c['body_height']) for name,pose in STANDARD.items()}
for view in c['reference_views']:cams['reference-'+view['id']]=camera(s,'ReviewRef_'+view['id'],view['yaw'],view['elevation'],c['view_target'],c['body_height'])
s.camera=cams['front'];s.render.filepath='//concept-front.png';bpy.context.view_layer.update()
sig=signature(s);s['geometry_signature']=sig
bpy.ops.wm.save_as_mainfile(filepath=str(out/'zard-phase4-concept-a.blend'))
(out/'parameters.json').write_text(json.dumps(c,indent=2)+'\n')
(out/'build-report.json').write_text(json.dumps({'creation':'Factory-empty scene; independent manual concept parameters. No prior blend or front-landmark input.','geometry_signature':sig,'input_references':refs['references'],'status':c['status'],'camera_views':list(cams)},indent=2)+'\n')
print('PASS: independent Concept A blockout saved')

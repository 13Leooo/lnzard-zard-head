"""Add ONLY R outer ring + thin appearance support to immutable5B2 armor.
blender -b --threads 4 --python-exit-code 1 --python scripts/blender/phase5b3_right_eye.py -- build|render|contact OUTPUT_DIR
"""
import bpy,sys,json,hashlib,math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from bpy_extras.object_utils import world_to_camera_view
ROOT=Path(__file__).resolve().parents[2];mode,dest=sys.argv[sys.argv.index('--')+1:];out=Path(dest).resolve();out.mkdir(parents=True,exist_ok=True)
OLD=ROOT/'artifacts/phase5b2-symmetric-armor';source=OLD/'zard-phase5b2-symmetric-armor.blend';blend=out/'zard-phase5b3-right-eye-trial.blend';c=json.loads((ROOT/'design/phase5b3/eye-placement.json').read_text());old=json.loads((OLD/'build-proof.json').read_text());armor=set(old['geometry']);sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def snapshot():
 return {o.name:{'vertices':[list(v.co) for v in o.data.vertices],'faces':[list(p.vertices) for p in o.data.polygons],'matrix_world':[list(row) for row in o.matrix_world],'normals':[list(p.normal) for p in o.data.polygons],'modifiers':[x.type for x in o.modifiers]} for o in bpy.context.scene.objects if o.type=='MESH'}
def projections(names):
 s=bpy.context.scene;w,h=s.render.resolution_x,s.render.resolution_y;return {name:{k:[(q:=world_to_camera_view(s,s.camera,s.objects[name].matrix_world@v.co)).x*w,(1-q.y)*h] for k,v in zip(s.objects[name]['control_ids'],s.objects[name].data.vertices)} for name in names}
if mode=='build':
 assert not blend.exists();assert sha(source)==old['new_blend_sha256'];bpy.ops.wm.open_mainfile(filepath=str(source));s=bpy.context.scene;s.name='Phase5B3_RightEyeOnly';before=snapshot()
 for name in armor:
  for k in ['vertices','faces','normals']:assert before[name][k]==old['geometry'][name][k]
 # Freeze source camera projection of all3 armors before adding anything.
 baseline_proj={};baseline_cam={}
 for view in ['red-front','silver-side','7030','7032','7034']:
  s.camera=s.objects['Ref_'+view];w,h=c['cameras'][view]['original_resolution'];s.render.resolution_x=w;s.render.resolution_y=h;bpy.context.view_layer.update();baseline_proj[view]=projections(armor);baseline_cam[view]={'matrix_world':[list(row) for row in s.camera.matrix_world],'ortho_scale':s.camera.data.ortho_scale}
 # Subdivide radially and reproject each row onto actual Blender armor
 # tessellation so broad annular quads do not cut across an armor fold.
 av=[];af=[]
 for aname in armor:
  ao=s.objects[aname];ao.data.calc_loop_triangles();off=len(av);av.extend([ao.matrix_world@v.co for v in ao.data.vertices]);af.extend([[off+i for i in t.vertices] for t in ao.data.loop_triangles])
 surface=BVHTree.FromPolygons(av,af,all_triangles=True);nf=Vector(c['support_facet']['normal']);steps=8
 for name,prefix in [('EyeR_OuterRing','ring'),('EyeR_AnnularSupport','support')]:
  n=c['parameters']['segments'];vs=[];control_ids=[]
  for level in ['top','base']:
   height=c['parameters']['ring_'+level+'_surface_offset'] if prefix=='ring' else c['parameters']['support_'+level+'_offset']
   outer=c['bands'][prefix+'_outer_top'];inner=c['bands'][prefix+'_inner_top']
   for row in range(steps+1):
    t=row/steps
    for j in range(n):
     p=(1-t)*Vector(outer[j])+t*Vector(inner[j]);hit,nn,idx,dist=surface.ray_cast(p+nf,-nf,3);assert hit is not None;vs.append(list(hit+height*nf));control_ids.append(('ER_OUT_' if prefix=='ring' and level=='top' and row==0 else f'{prefix.upper()}_{level.upper()}_ROW{row}_')+f'{j:03}')
  fs=[];base=(steps+1)*n
  for row in range(steps):
   for i in range(n):
    j=(i+1)%n;a=row*n+i;b=row*n+j;aa=(row+1)*n+i;bb=(row+1)*n+j;fs.extend([[a,b,bb,aa],[base+a,base+aa,base+bb,base+b]])
  for i in range(n):
   j=(i+1)%n;fs.append([i,base+i,base+j,j]);a=steps*n+i;b=steps*n+j;fs.append([a,b,base+b,base+a])
  mesh=bpy.data.meshes.new(name);mesh.from_pydata(vs,[],fs);mesh.update();obj=bpy.data.objects.new(name,mesh);s.collection.objects.link(obj);obj['appearance_only']='surface-following rim; no lens, LED hardware, fastener or manufacturing joint';obj['control_ids']=control_ids;obj['radial_subdivisions']=steps;obj['mapping']='design/phase5b3/eye-placement.json';mat=bpy.data.materials.new(name);mat.use_nodes=True;bsdf=mat.node_tree.nodes.get('Principled BSDF')
  if prefix=='ring':
   bsdf.inputs['Base Color'].default_value=(.035,.55,.95,1);bsdf.inputs['Metallic'].default_value=.25;bsdf.inputs['Roughness'].default_value=.28;bsdf.inputs['Emission Color'].default_value=(.01,.34,.8,1);bsdf.inputs['Emission Strength'].default_value=.65
  else:bsdf.inputs['Base Color'].default_value=(.018,.027,.04,1);bsdf.inputs['Roughness'].default_value=.6
  obj.data.materials.append(mat)
 after=snapshot();assert {k:after[k] for k in armor}==before;s.camera=s.objects['Sym_oblique-right'];s.render.resolution_x=s.render.resolution_y=960;s.cycles.samples=20;s.cycles.use_denoising=False
 bpy.ops.wm.save_as_mainfile(filepath=str(blend));(out/'build-proof.json').write_text(json.dumps({'source_blend_sha256':sha(source),'new_blend_sha256':sha(blend),'armor_before':before,'armor_after':{k:after[k] for k in armor},'all_geometry':after,'baseline_source_projections':baseline_proj,'baseline_source_cameras':baseline_cam,'eye_data_sha256':sha(ROOT/'design/phase5b3/eye-placement.json'),'new_parts':['EyeR_OuterRing','EyeR_AnnularSupport']},indent=2)+'\n')
elif mode=='contact':
 path=out/'support-contact.json';assert not path.exists();before=sha(blend);bpy.ops.wm.open_mainfile(filepath=str(blend));s=bpy.context.scene;support=s.objects['EyeR_AnnularSupport'];support.data.calc_loop_triangles();tree=BVHTree.FromPolygons([v.co for v in support.data.vertices],[list(t.vertices) for t in support.data.loop_triangles],all_triangles=True);ring=s.objects['EyeR_OuterRing'];nf=Vector(c['support_facet']['normal']);n=c['parameters']['segments'];rows=9;samples=[v.co for v in ring.data.vertices[rows*n:]];ring.data.calc_loop_triangles()
 for t in ring.data.loop_triangles:
  if t.polygon_index<2*8*n and t.polygon_index%2==1:samples.append(sum((ring.data.vertices[j].co for j in t.vertices),Vector())/3)
 gaps=[];missing=0
 for p in samples:
  hit,normal,idx,d=tree.ray_cast(p+nf,-nf,3)
  if hit is None:missing+=1
  else:gaps.append(d-1)
 assert missing==0 and min(gaps)>-.015 and max(gaps)<.010,(missing,min(gaps),max(gaps));assert sha(blend)==before
 path.write_text(json.dumps({'blend_sha256':before,'sample_count':len(samples),'missing_support_hits':missing,'ring_base_to_support_top_signed_gap_min':min(gaps),'ring_base_to_support_top_signed_gap_max':max(gaps),'method':'all ring base vertices + bottom triangle centroids, ray along supporting-facet normal; negative = shallow ring/support overlap; not manufacturing joint validation'},indent=2)+'\n');print('PASS: ring base stays within thin annular support footprint')
else:
 bp=json.loads((out/'build-proof.json').read_text());assert sha(blend)==bp['new_blend_sha256'];bpy.ops.wm.open_mainfile(filepath=str(blend));s=bpy.context.scene;g=snapshot();assert g==bp['all_geometry'];assert {k:g[k] for k in armor}==bp['armor_before'];assert set(g)==armor|{'EyeR_OuterRing','EyeR_AnnularSupport'}
 proof={'reload_unchanged':True,'armor_vertices_faces_normals_transforms_modifiers_unchanged':True,'one_right_ring_no_left_eye':True,'views':{}}
 # Sample every evaluated new triangle at vertices, edge midpoints and centroid
 # against an immutable armor BVH. Deliberate shallow support overlap is reported.
 vs=[];fs=[]
 for name in armor:
  o=s.objects[name];off=len(vs);o.data.calc_loop_triangles();vs.extend([o.matrix_world@v.co for v in o.data.vertices]);fs.extend([[off+i for i in t.vertices] for t in o.data.loop_triangles])
 tree=BVHTree.FromPolygons(vs,fs,all_triangles=True);nf=Vector(c['support_facet']['normal']);mounting={}
 for name in ['EyeR_OuterRing','EyeR_AnnularSupport']:
  o=s.objects[name];o.data.calc_loop_triangles();vals=[];normal_vals=[];missing=0
  for tri in o.data.loop_triangles:
   p=[o.matrix_world@o.data.vertices[j].co for j in tri.vertices];samples=p+[(p[0]+p[1])/2,(p[1]+p[2])/2,(p[2]+p[0])/2,sum(p,Vector())/3]
   for q in samples:
    hit,n,idx,distance=tree.ray_cast(q+nf,-nf,3)
    if hit is None:missing+=1;continue
    gap=distance-1;vals.append(gap);normal_vals.append(gap*abs(nf.dot(n)))
  assert missing==0,(name,missing);mounting[name]={'samples':len(vals),'missing_armor_rays':missing,'min_signed_gap_along_support_normal':min(vals),'max_signed_gap_along_support_normal':max(vals),'min_normal_component_gap':min(normal_vals),'max_normal_component_gap':max(normal_vals),'sampling':'saved mesh evaluated triangles: vertices/edge midpoints/centroids; not an exhaustive volume or fastener validation'}
  assert min(vals)>(.008 if name=='EyeR_OuterRing' else -.012),(name,min(vals));assert max(vals)<(.060 if name=='EyeR_OuterRing' else .04)
 proof['mounting_sample_check']=mounting;sig=hashlib.sha256(json.dumps(g,sort_keys=True).encode()).hexdigest()
 for view in ['red-front','silver-side','7030','7032','7034','front','oblique-right','right']:
  path=out/(view+'-render.png');assert not path.exists();isref=view in c['cameras'];s.camera=s.objects[('Ref_' if isref else 'Sym_')+view];s.render.resolution_x,s.render.resolution_y=c['cameras'][view]['original_resolution'] if isref else (960,960);s.render.resolution_percentage=100
  for o in s.objects:
   if o.type=='LIGHT':o.hide_render=(o.name.startswith('SymLight_') if isref else not o.name.startswith('SymLight_'))
  bpy.context.view_layer.update();pp=projections(armor);delta=0
  if isref:
   for name in armor:
    for k,q in pp[name].items():delta=max(delta,math.dist(q,bp['baseline_source_projections'][view][name][k]))
   assert delta==0,(view,delta);assert [list(row) for row in s.camera.matrix_world]==bp['baseline_source_cameras'][view]['matrix_world']
  w,h=s.render.resolution_x,s.render.resolution_y;ring=s.objects['EyeR_OuterRing'];rim=[]
  for v in ring.data.vertices[:c['parameters']['segments']]:
   q=world_to_camera_view(s,s.camera,v.co);rim.append([q.x*w,(1-q.y)*h])
  s.render.filepath=str(path);bpy.ops.render.render(write_still=True);assert snapshot()==g;proof['views'][view]={'camera':s.camera.name,'resolution':[w,h],'armor_projection_change_px':delta if isref else None,'outer_rim_projected_pixels':rim,'camera_matrix_world':[list(row) for row in s.camera.matrix_world],'ortho_scale':s.camera.data.ortho_scale,'image_sha256':sha(path),'geometry_signature':sig,'blend_sha256':sha(blend),'lighting':'unchanged5B1' if isref else 'unchanged5B2 symmetric pair'}
 assert sha(source)==old['new_blend_sha256'];assert sha(blend)==bp['new_blend_sha256'];(out/'render-proof.json').write_text(json.dumps(proof,indent=2)+'\n');print('PASS: immutable3 armors/all5 source projections, reload, one R ring, sampled mounting checks and8 same-model views')

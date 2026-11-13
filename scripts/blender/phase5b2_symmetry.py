"""Mirror approved Phase5B1 surfaces in a NEW file; do not refit any right point.
blender -b --threads 4 --python-exit-code 1 --python scripts/blender/phase5b2_symmetry.py -- build|render|triangles OUTPUT_DIR
"""
import sys,json,hashlib,math
from pathlib import Path
import bpy
from mathutils import Vector,Matrix
from bpy_extras.object_utils import world_to_camera_view
ROOT=Path(__file__).resolve().parents[2]
mode,dest=sys.argv[sys.argv.index('--')+1:];out=Path(dest).resolve();out.mkdir(parents=True,exist_ok=True)
OLD=ROOT/'artifacts/phase5b1-armor-reconstruction';source=OLD/'zard-phase5b1-two-armor-trial.blend';blend=out/'zard-phase5b2-symmetric-armor.blend'
old=json.loads((OLD/'build-proof.json').read_text());R='RightWedgeArmor';L='LeftWedgeArmor';C='CentralArmor'
mirror_id=lambda k:k[:-1]+'L' if k.endswith('R') else k
mirror=lambda v:[-v[0],v[1],v[2]]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def geometry():
 return {o.name:{'vertices':[list(v.co) for v in o.data.vertices],'faces':[list(p.vertices) for p in o.data.polygons],'ids':list(o['control_ids']),'normals':[list(p.normal) for p in o.data.polygons]} for o in bpy.context.scene.objects if o.type=='MESH'}
def plain(g):return {k:{x:v[x] for x in ['vertices','faces','ids']} for k,v in g.items()}
def camera(n,yaw,el):
 s=bpy.context.scene;ya,ee=map(math.radians,[yaw,el]);r=Vector((math.cos(ya),math.sin(ya),0));u=Vector((-math.sin(ee)*math.sin(ya),math.sin(ee)*math.cos(ya),math.cos(ee)));d=Vector((math.cos(ee)*math.sin(ya),-math.cos(ee)*math.cos(ya),math.sin(ee)));data=bpy.data.cameras.new(n);data.type='ORTHO';data.ortho_scale=4.6;o=bpy.data.objects.new('Sym_'+n,data);s.collection.objects.link(o);o.location=Vector((0,.7,0))+d*10;o.rotation_euler=Matrix((r,u,d)).transposed().to_euler()
if mode=='build':
 assert not blend.exists(),'Preserve existing trial'
 assert sha(source)==old['blend_sha256'];bpy.ops.wm.open_mainfile(filepath=str(source));s=bpy.context.scene;s.name='Phase5B2_SymmetricArmor'
 assert plain(geometry())==old['geometry']
 center=s.objects[C];ids=list(center['control_ids']);changes=[]
 for a,b in [('F02L','F02R'),('F03L','F03R')]:
  i,j=ids.index(a),ids.index(b);before=list(center.data.vertices[i].co);after=mirror(center.data.vertices[j].co);center.data.vertices[i].co=after;changes.append({'id':a,'before':before,'after':after,'source':'mirror of '+b,'status':'mirror_estimate_replaces_asymmetric_estimate'})
 center.data.update();right=s.objects[R];rg=geometry()[R]
 mesh=bpy.data.meshes.new(L);mesh.from_pydata([mirror(v) for v in rg['vertices']],[],[list(reversed(f)) for f in rg['faces']]);mesh.update();left=bpy.data.objects.new(L,mesh);s.collection.objects.link(left);left['control_ids']=[mirror_id(k) for k in rg['ids']];left['evidence_class']='mirror_estimate_not_left_observation';left.data.materials.append(right.data.materials[0]);center['evidence_class']='right_based_symmetrization; L02/L03 mirrored';right['evidence_class']='unchanged_5B1_image_constrained_3D_estimate_not_measured_3D'
 for n,ya,el in [('front',0,0),('oblique-right',45,8),('oblique-left',-45,8),('right',90,0),('left',-90,0)]:camera(n,ya,el)
 for name,x in [('SymLight_R',4),('SymLight_L',-4)]:
  d=bpy.data.lights.new(name,'AREA');d.energy=750;d.size=5;o=bpy.data.objects.new(name,d);s.collection.objects.link(o);o.location=(x,-4,6);o.rotation_euler=(Vector((0,.7,0))-o.location).to_track_quat('-Z','Y').to_euler()
 for o in s.objects:
  if o.type=='LIGHT':o.hide_render=not o.name.startswith('SymLight_')
 s.camera=s.objects['Sym_front'];s.render.resolution_x=s.render.resolution_y=960;s.render.resolution_percentage=100;s.cycles.samples=16;s.cycles.use_denoising=False
 bpy.ops.wm.save_as_mainfile(filepath=str(blend));g=geometry();assert plain(g)[R]==old['geometry'][R]
 (out/'build-proof.json').write_text(json.dumps({'source_blend_sha256':sha(source),'new_blend_sha256':sha(blend),'geometry':g,'changes':changes,'right_unchanged':True,'mirror_face_rule':'same vertex indices, reversed order; normals must reflect X only','stage':'open surfaces, no thickness or manufacturing topology'},indent=2)+'\n')
elif mode=='triangles':
 path=out/'evaluated-triangles.json';assert not path.exists();before=sha(blend);bpy.ops.wm.open_mainfile(filepath=str(blend));triangles={}
 for o in bpy.context.scene.objects:
  if o.type=='MESH':
   o.data.calc_loop_triangles();triangles[o.name]={'vertices':[list(o.matrix_world@v.co) for v in o.data.vertices],'triangles':[list(t.vertices) for t in o.data.loop_triangles]}
 assert sha(blend)==before;path.write_text(json.dumps({'blend_sha256':before,'geometry':triangles},indent=2)+'\n')
else:
 bp=json.loads((out/'build-proof.json').read_text());assert sha(blend)==bp['new_blend_sha256'];bpy.ops.wm.open_mainfile(filepath=str(blend));s=bpy.context.scene;g=geometry();assert g==bp['geometry'];assert set(g)=={C,R,L};assert plain(g)[R]==old['geometry'][R]
 rg,lg,cg=g[R],g[L],g[C];assert rg['ids']==[k[:-1]+'R' if k.endswith('L') else k for k in lg['ids']]
 error=max(math.dist(mirror(v),w) for v,w in zip(rg['vertices'],lg['vertices']));assert error==0
 assert lg['faces']==[list(reversed(f)) for f in rg['faces']]
 normal_error=max(math.dist(mirror(v),w) for v,w in zip(rg['normals'],lg['normals']));assert normal_error<1e-6
 ci=dict(zip(cg['ids'],cg['vertices']));cmirror=max(math.dist(mirror(v),ci[mirror_id(k)]) for k,v in ci.items() if not k.endswith('L'));assert cmirror==0
 # Cyclic orientation-independent start, while preserving winding.
 cyclic=lambda f:min(tuple(f[i:]+f[:i]) for i in range(len(f)))
 cf={cyclic([cg['ids'][i] for i in f]) for f in cg['faces']}
 for f in cg['faces']:assert cyclic([mirror_id(cg['ids'][i]) if not cg['ids'][i].endswith('L') else cg['ids'][i][:-1]+'R' for i in reversed(f)]) in cf
 seams=[]
 for part,side in [(R,'R'),(L,'L')]:
  sg=dict(zip(g[part]['ids'],g[part]['vertices']))
  for k in ['F02'+side,'F03'+side,'F04']:
   e=math.dist(ci[k],sg[k]);assert e==0;seams.append({'part':part,'id':k,'gap':e})
 # Normals orient forward on central faces, outward on lateral faces.
 assert all(n[1]<0 for n in cg['normals'])
 assert all(n[0]>0 for n in rg['normals']) and all(n[0]<0 for n in lg['normals'])
 # Every shared boundary must be traversed in opposite directions by its faces.
 edgeuses={}
 for part,gg in g.items():
  for f in gg['faces']:
   for i,j in zip(f,f[1:]+f[:1]):
    a,b=tuple(gg['vertices'][i]),tuple(gg['vertices'][j]);edgeuses.setdefault(tuple(sorted((a,b))),[]).append((a,b,part))
 for es in edgeuses.values():
  assert len(es)<=2
  if len(es)==2:assert es[0][:2]==tuple(reversed(es[1][:2]))
 sig=hashlib.sha256(json.dumps(g,sort_keys=True).encode()).hexdigest();proof={'mirror_vertex_error':error,'central_mirror_vertex_error':cmirror,'mirror_normals_max_error':normal_error,'opposite_shared_edge_winding':True,'normals_forward_or_outward':True,'seams':seams,'reload_unchanged':True,'geometry_signature':sig,'views':{}}
 for view in ['front','oblique-right','oblique-left','right','left','7034']:
  path=out/(view+'-render.png');assert not path.exists()
  s.camera=s.objects['Ref_7034' if view=='7034' else 'Sym_'+view]
  for o in s.objects:
   if o.type=='LIGHT':o.hide_render=(o.name.startswith('SymLight_') if view=='7034' else not o.name.startswith('SymLight_'))
  s.render.resolution_x,s.render.resolution_y=(658,1536) if view=='7034' else (960,960);s.render.resolution_percentage=100;bpy.context.view_layer.update();w,h=s.render.resolution_x,s.render.resolution_y
  pp={part:{k:[(q:=world_to_camera_view(s,s.camera,Vector(v))).x*w,(1-q.y)*h] for k,v in zip(gg['ids'],gg['vertices'])} for part,gg in g.items()}
  if view=='7034':
   prior=json.loads((OLD/'render-proof.json').read_text())['views']['7034']['projected_pixels'];delta=max(math.dist(pp[R][k],prior[k]) for k in rg['ids']);assert delta<1e-6;proof['7034_right_projection_max_change_px']=delta
  if view=='front':
   frontsym=max(math.dist([w-p[0],p[1]],pp[L][mirror_id(k)]) for k,p in pp[R].items());assert frontsym<.001;proof['front_projection_mirror_error_px']=frontsym
  s.render.filepath=str(path);bpy.ops.render.render(write_still=True);assert geometry()==g;proof['views'][view]={'camera':s.camera.name,'camera_matrix_world':[list(row) for row in s.camera.matrix_world],'ortho_scale':s.camera.data.ortho_scale,'resolution':[w,h],'projected_pixels':pp,'image_sha256':sha(path),'geometry_signature':sig,'lighting':'unchanged5B1' if view=='7034' else 'symmetric pair','blend_sha256':sha(blend)}
 assert sha(source)==old['blend_sha256'];assert sha(blend)==bp['new_blend_sha256'];(out/'render-proof.json').write_text(json.dumps(proof,indent=2)+'\n');print('PASS: exact mirror, central symmetry, seams, reflected normals, unchanged right geometry/7034 projection, one saved shape')

"""Read old model only for comparison; normalize display height without saving its blend."""
import hashlib,json,sys
from pathlib import Path
import bpy
from mathutils import Vector,Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from phase4_concept_tools import ROOT,config,camera

# Blender opens the comparison baseline; --output-dir points at the NEW concept output.
args=sys.argv[sys.argv.index('--')+1:];out=Path(args[args.index('--output-dir')+1]).resolve()
assert out.is_relative_to(ROOT/'outputs')
policy=json.loads((ROOT/'design/phase4-reference-policy.json').read_text());baseline=policy['comparison_only_baseline']
oldfile=Path(bpy.data.filepath);sha=hashlib.sha256(oldfile.read_bytes()).hexdigest();assert sha==baseline['sha256']
base=bpy.data.scenes['SideOblique_Trial'];c=config()
visible=[o for o in base.objects if not o.hide_render and o.type in ('MESH','CURVE')]
body=base.objects['SideOblique_Integrated_Exterior'];z=[v.co.z for v in body.data.vertices];height=max(z)-min(z)
world=[]
for obj in visible:
    if obj.type!='MESH' or obj.get('category')=='spike':continue
    matrix=Matrix.LocRotScale(obj.location,obj.rotation_euler.to_quaternion(),obj.scale)
    world.extend(matrix@v.co for v in obj.data.vertices)
center=Vector((0,(min(p.y for p in world)+max(p.y for p in world))/2,(min(z)+max(z))/2))
scale=c['body_height']/height
transform=Matrix.Translation(Vector(c['view_target']))@Matrix.Scale(scale,4)@Matrix.Translation(-center)
s=bpy.data.scenes.new('Phase4_ComparisonOnly_Old');bpy.context.window.scene=s
for obj in visible:
    clone=obj.copy();s.collection.objects.link(clone)
    original=Matrix.LocRotScale(obj.location,obj.rotation_euler.to_quaternion(),obj.scale)
    clone.matrix_world=transform@original
s.render.engine='CYCLES';s.cycles.samples=24;s.cycles.use_denoising=False;s.cycles.device='CPU';s.render.resolution_x=s.render.resolution_y=960;s.render.resolution_percentage=100
s.render.film_transparent=True;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA';s.view_settings.view_transform='Standard';s.view_settings.look='None';s.view_settings.exposure=0
world=bpy.data.worlds.new('Phase4OldReviewWorld');world.use_nodes=True;world.node_tree.nodes['Background'].inputs['Color'].default_value=(.18,.18,.18,1);world.node_tree.nodes['Background'].inputs['Strength'].default_value=.5;s.world=world
for name,location,power,size in [('key',(4,-5,6),950,5),('fill',(-4,-2,3),700,4),('rear',(1,4,4),900,3)]:
    data=bpy.data.lights.new('OldReview_'+name,'AREA');obj=bpy.data.objects.new(data.name,data);s.collection.objects.link(obj);obj.location=location;obj.rotation_euler=(Vector(c['view_target'])-obj.location).to_track_quat('-Z','Y').to_euler();data.energy=power;data.shape='DISK';data.size=size
views=[{'id':'front','yaw':0,'elevation':0}]+[dict(v,id='reference-'+v['id']) for v in c['reference_views']]
images={}
for view in views:
    path=out/('old-'+view['id']+'.png')
    if path.exists():raise ValueError('Preserve existing comparison images')
    s.camera=camera(s,'OldCompare_'+view['id'],view['yaw'],view['elevation'],c['view_target'],c['body_height'])
    s.render.filepath=str(path);bpy.ops.render.render(write_still=True);images[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
assert hashlib.sha256(oldfile.read_bytes()).hexdigest()==sha
(out/'old-comparison-proof.json').write_text(json.dumps({'baseline':baseline,'old_blend_sha256_before_and_after':sha,'use':'Comparison only; no old coordinates used by concept builder','display_only_uniform_scale':scale,'old_display_center':list(center),'target':c['view_target'],'camera_and_lighting':'Same normalized concept review cameras and lights. Existing old materials retained. Not physical dimensional alignment.','images':images},indent=2)+'\n')
print('PASS: old-model comparison only; input blend bytes unchanged')

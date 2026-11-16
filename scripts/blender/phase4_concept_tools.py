"""Review-only tools: independent Concept A parameters, cameras and geometry signature."""
import hashlib
import json
import math
from pathlib import Path
import bpy
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[2]


def config():return json.loads((ROOT/'design/phase4-concept-a.json').read_text())


def signature(scene):
    rows=[]
    for obj in sorted(scene.objects,key=lambda o:o.name):
        if obj.type not in ('MESH','CURVE') or obj.hide_render:continue
        data={'name':obj.name,'type':obj.type,'matrix':[list(r) for r in obj.matrix_world]}
        if obj.type=='MESH':data.update(vertices=[list(v.co) for v in obj.data.vertices],faces=[list(p.vertices) for p in obj.data.polygons])
        else:data.update(bevel=obj.data.bevel_depth,splines=[[list(p.co) for p in s.points] for s in obj.data.splines])
        rows.append(data)
    return hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest()


def camera(scene,name,yaw,elevation,target,height,ortho=True):
    c=config();target=Vector(target);d=height*3.0
    a=math.radians(yaw);e=math.radians(elevation)
    data=bpy.data.cameras.new(name);obj=bpy.data.objects.new(name,data);scene.collection.objects.link(obj)
    obj.location=target+Vector((d*math.cos(e)*math.sin(a),-d*math.cos(e)*math.cos(a),d*math.sin(e)))
    obj.rotation_euler=(target-obj.location).to_track_quat('-Z','Y').to_euler()
    if ortho:data.type='ORTHO';data.ortho_scale=height*c['orthographic_scale']/c['body_height']
    else:data.type='PERSP';data.lens=65;data.sensor_width=36;data.sensor_fit='HORIZONTAL'
    return obj

STANDARD={'front':(0,0),'oblique':(45,15),'oblique-left':(-45,15),'right':(90,0),'left':(-90,0),'rear':(180,0),'top':(0,89.9)}

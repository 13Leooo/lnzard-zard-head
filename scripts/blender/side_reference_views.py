"""Shared, explicitly uncertain reference-view camera hypotheses."""
import json
import math
from mathutils import Vector
from front_geometry import ROOT


def config():return json.loads((ROOT/'design/side-oblique-references.json').read_text())


def camera(scene,name,view):
    import bpy
    c=config();yaw=math.radians(view['yaw_degrees']);elev=math.radians(view['elevation_degrees'])
    target=Vector(c['target']);distance=c['distance_units']
    data=bpy.data.cameras.new(name);obj=bpy.data.objects.new(name,data);scene.collection.objects.link(obj)
    obj.location=target+Vector((distance*math.cos(elev)*math.sin(yaw),-distance*math.cos(elev)*math.cos(yaw),distance*math.sin(elev)))
    obj.rotation_euler=(target-obj.location).to_track_quat('-Z','Y').to_euler()
    obj.rotation_euler.rotate_axis('Z',math.radians(view['roll_degrees']))
    data.type='PERSP';data.lens=c['lens_mm'];data.sensor_width=c['sensor_width_mm'];data.sensor_fit='HORIZONTAL'
    return obj

"""Produce spatial study diagrams and a manifest; never modify source references."""
import argparse
import hashlib
import json
import math
import subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from front_geometry import ROOT,load,xyz
from full_head_geometry import config,exterior,meters_per_unit,head_ellipse_circumference_mm

parser=argparse.ArgumentParser()
parser.add_argument('--output-dir',type=Path,required=True)
args=parser.parse_args()
out=args.output_dir.resolve()
if not out.is_relative_to(ROOT/'outputs'):
    raise ValueError('Use outputs/')
for name in ('space-study.png','views.png','source-video-contact.png','artifact-hashes.json'):
    if (out/name).exists():raise ValueError('Preserve previous outputs')
cfg=config()
verts,faces=exterior()
unit=meters_per_unit()*1000
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',17)
small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)
canvas=Image.new('RGB',(1500,1050),'white')
draw=ImageDraw.Draw(canvas)
draw.text((20,15),'PHASE 3 - hypothetical space study / zero-thickness surface / NOT a fit check',font=font,fill='black')
draw.text((20,46),'Blue: new exterior cuts. Orange: unmeasured 180 x 200 x 220 mm study ellipsoid. Grey: retained face centerline.',font=small,fill='black')

def cut_segments(axis,value):
    result=[]
    for face in faces:
        for i in range(1,len(face)-1):
            tri=[verts[k] for k in (face[0],face[i],face[i+1])]
            points=[]
            for a,b in zip(tri,tri[1:]+tri[:1]):
                da,db=a[axis]-value,b[axis]-value
                if abs(da)<1e-10:points.append(a)
                if da*db<0:
                    t=da/(da-db)
                    points.append(tuple(x+t*(y-x) for x,y in zip(a,b)))
            unique=list(dict.fromkeys(tuple(round(x,9) for x in p) for p in points))
            if len(unique)==2:result.append(unique)
    return result

for index,(axis,value,axes,title) in enumerate([
        (0,0,(1,2),'Sagittal cut X=0 (front at left)'),
        (2,cfg['head_study']['center_units'][2],(1,0),'Horizontal cut through study head center')]):
    ox=65+index*750
    oy=520
    def project(p):
        return (ox+(p[axes[0]]+.18)*unit*1.8,oy-p[axes[1]]*unit*1.8)
    draw.text((ox,90),title,font=font,fill='black')
    for a,b in cut_segments(axis,value):
        draw.line([project(a),project(b)],fill='#1763b5',width=3)
    center=cfg['head_study']['center_units']
    radius=[cfg['head_study'][k]/unit/2 for k in ('width_mm','length_mm','height_mm')]
    points=[]
    for i in range(129):
        p=list(center)
        t=2*math.pi*i/128
        p[axes[0]]+=radius[axes[0]]*math.cos(t)
        p[axes[1]]+=radius[axes[1]]*math.sin(t)
        points.append(project(p))
    draw.line(points,fill='#d47900',width=3)
    if index==0:
        data=load()
        line=[]
        for name,depth in [('top_center',.065),('brow_center',.065),('cheek_center',.065),('nose',.115),('mouth_center',.065),('v_tip',.09)]:
            line.append(project(xyz(data['coordinates'][name],depth)))
        draw.line(line,fill='#666666',width=3)
    a=(ox,850); b=(ox+180,850)
    draw.line([a,b],fill='black',width=3)
    draw.text((ox,865),'100 mm at provisional scale',font=small,fill='black')
draw.text((20,950),'Head circumference target: 600 mm. Study ellipse: %.1f mm; dimensions were chosen independently, not measured.'%head_ellipse_circumference_mm(),font=small,fill='black')
draw.text((20,985),'Open underside and unjoined front surfaces; no wall thickness, pads, neck path, sightline, ventilation or donning validation.',font=small,fill='black')
canvas.save(out/'space-study.png')

views=Image.new('RGB',(1600,1700),(25,25,29))
draw=ImageDraw.Draw(views)
for i,name in enumerate(('front','side','oblique','rear')):
    with Image.open(out/(name+'.png')) as im:
        layer=Image.new('RGBA',im.size,(25,25,29,255))
        layer=Image.alpha_composite(layer,im.convert('RGBA')).convert('RGB')
        layer.thumbnail((780,780))
    x=(i%2)*800+(800-layer.width)//2
    y=(i//2)*850+45
    views.paste(layer,(x,y))
    draw.text(((i%2)*800+20,(i//2)*850+12),name.upper()+' - provisional exterior',font=font,fill='white')
views.save(out/'views.png')
subprocess.run(['ffmpeg','-v','error','-i',str(ROOT/'references/zard-reference-motion.mp4'),
                '-vf','fps=2,scale=480:-1,tile=4x4','-frames:v','1',str(out/'source-video-contact.png')],check=True)
files={}
for name in ('zard-full-head-initial.blend','front.png','side.png','oblique.png','rear.png','parameters.json','validation.json','space-study.png','views.png','source-video-contact.png'):
    files[name]=hashlib.sha256((out/name).read_bytes()).hexdigest()
sources=json.loads((ROOT/'references/manifest.json').read_text())
(out/'artifact-hashes.json').write_text(json.dumps({
    'phase2_commit':cfg['phase2_commit'],
    'phase2_blend_sha256':hashlib.sha256((ROOT/cfg['source_blend']).read_bytes()).hexdigest(),
    'files':files,
    'source_references':sources,
},indent=2)+'\n')
print('PASS: spatial study, four-view sheet and artifact hashes')

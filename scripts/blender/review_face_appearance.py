"""Matched comparisons and closeups; source evidence is never modified."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from front_geometry import ROOT,load,xyz,eye_points

p=argparse.ArgumentParser()
p.add_argument('--output-dir',type=Path,required=True)
args=p.parse_args()
out=args.output_dir.resolve()
if not out.is_relative_to(ROOT/'outputs'):raise ValueError('Use outputs/')
names=['before-after-front.png','before-after-views.png','after-views.png',
       'eye-closeup.png','mouth-closeup.png','spike-closeup.png','artifact-hashes.json']
if any((out/n).exists() for n in names):raise ValueError('Existing reviews are preserved')
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',17)
small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)
meta=json.loads((out/'build-report.json').read_text())

def opened(path):
    with Image.open(path) as im:return im.convert('RGBA')

def cell(canvas,im,xy,size,label):
    im=im.copy()
    scale=min((size[0]-16)/im.width,(size[1]-46)/im.height)
    im=im.resize((max(1,round(im.width*scale)),max(1,round(im.height*scale))),Image.Resampling.LANCZOS)
    back=Image.new('RGBA',im.size,(24,24,28,255))
    composite=Image.alpha_composite(back,im).convert('RGB')
    canvas.paste(composite,(xy[0]+(size[0]-im.width)//2,xy[1]+40+(size[1]-46-im.height)//2))
    ImageDraw.Draw(canvas).text((xy[0]+8,xy[1]+8),label,font=font,fill='white')

before=opened(out/'before-front.png')
after=opened(out/'after-front.png')
w,h=before.size
native=Image.new('RGB',(2*w,h+48),(24,24,28))
for x,im,label in [(0,before,'BEFORE - preserved Phase3'),(w,after,'AFTER - face appearance prototype')]:
    bg=Image.new('RGBA',im.size,(24,24,28,255))
    native.paste(Image.alpha_composite(bg,im).convert('RGB'),(x,48))
    ImageDraw.Draw(native).text((x+12,12),label,font=font,fill='white')
native.save(out/'before-after-front.png')
views=('front','left','right','oblique','rear')
overview=Image.new('RGB',(1400,2200),(24,24,28))
afterviews=Image.new('RGB',(1500,1100),(24,24,28))
for i,view in enumerate(views):
    for j,role in enumerate(('before','after')):
        cell(overview,opened(out/(role+'-'+view+'.png')),(j*700,i*440),(700,440),role.upper()+' / '+view)
    cell(afterviews,opened(out/('after-'+view+'.png')),((i%3)*500,(i//3)*550),(500,550),view.upper()+' / AFTER')
overview.save(out/'before-after-views.png')
afterviews.save(out/'after-views.png')

reference=opened(ROOT/'references/zard-front-red.jpg')
supplement=opened(ROOT/'references/derived/additional-703x/7030-mask-only.png')
provenance=json.loads((ROOT/'references/derived/additional-703x/provenance.json').read_text())
origin=next(r['crop_box_source_pixels'] for r in provenance['images'] if r['source_id']=='ai-red-7030')
reference_boxes={'eye':(280,585,490,810),'mouth':(275,830,925,1080),'spike':(225,470,370,730)}
supp_boxes={'eye':(262,638,418,779),'mouth':(128,788,479,894),'spike':(400,568,557,734)}
for category in ('eye','mouth','spike'):
    panel=Image.new('RGB',(1500,1050),(24,24,28))
    crop=reference_boxes[category]
    for j,(im,label) in enumerate([(reference,'RED FRONT / priority 1'),(before,'BEFORE / matched front'),(after,'AFTER / matched front')]):
        cell(panel,im.crop(crop),(j*500,0),(500,500),label)
    box=supp_boxes[category]
    local=(box[0]-origin[0],box[1]-origin[1],box[2]-origin[0],box[3]-origin[1])
    cell(panel,supplement.crop(local),(0,500),(500,500),'7030 MASK ONLY / uncalibrated')
    roi=list(meta['views']['oblique']['left_part_bounds'][category])
    # Union with old projected guides: depth changes move their oblique projection.
    data=load()
    if category=='eye':
        old=[xyz(p,.13) for p in eye_points(data['eyes'][0])]
    elif category=='spike':
        old=[xyz(p,.13) for s in data['spikes'][:3] for p in s['polygon']]
    else:
        old=[xyz(data['coordinates'][n],d) for n,d in [('mouth_left',0),('mouth_center',.065),('jaw_left',.02),('v_tip',.09)]]
    matrix=meta['views']['oblique']['camera_matrix']
    rw,rh=meta['views']['oblique']['resolution']
    old_pixels=[]
    for point in old:
        delta=[point[i]-matrix[i][3] for i in range(3)]
        horizontal=sum(delta[i]*matrix[i][0] for i in range(3))
        vertical=sum(delta[i]*matrix[i][1] for i in range(3))
        # Existing oblique camera is fixed orthographic, scale 1.05.
        old_pixels.append(((.5+horizontal/1.05)*rw,(.5-vertical/1.05)*rh))
    roi=[max(0,min(roi[0],int(min(p[0] for p in old_pixels))-12)),
         max(0,min(roi[1],int(min(p[1] for p in old_pixels))-12)),
         min(rw,max(roi[2],int(max(p[0] for p in old_pixels))+13)),
         min(rh,max(roi[3],int(max(p[1] for p in old_pixels))+13))]
    for j,role in enumerate(('before','after'),1):
        im=opened(out/(role+'-oblique.png'))
        cell(panel,im.crop(roi),(j*500,500),(500,500),role.upper()+' / same oblique ROI')
    ImageDraw.Draw(panel).text((12,1015),'Display crops resized for review; reference cameras differ. No shape-match score or measured dimensions.',font=small,fill='white')
    panel.save(out/(category+'-closeup.png'))

files={}
for name in ['zard-face-appearance.blend','parameters.json','build-report.json','validation.json']+names[:-1]+[
        role+'-'+view+'.png' for role in ('before','after') for view in views]:
    files[name]=hashlib.sha256((out/name).read_bytes()).hexdigest()
(out/'artifact-hashes.json').write_text(json.dumps({'files':files,'references_manifest_sha256':hashlib.sha256(
    (ROOT/'references/manifest.json').read_bytes()).hexdigest(),'source_model_sha256':meta['source_sha256']},indent=2)+'\n')
print('PASS: five matched comparisons, three component closeups, overview and hashes')

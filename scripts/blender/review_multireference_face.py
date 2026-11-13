"""Matched depth-reconstruction review and reference evidence, no geometric photo fitting."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageChops
from front_geometry import ROOT

p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,required=True)
a=p.parse_args();out=a.output_dir.resolve()
if not out.is_relative_to(ROOT/'outputs'):raise ValueError('Use outputs/')
derived=['after-overview.png','before-after-overview.png','before-after-front.png','before-after-oblique.png','before-after-side.png']+[r+'-closeup.png' for r in ('eye','nose','cheek','jaw','spike')]+['reference-evidence.png','review-layout.json','render-validation.json','artifact-hashes.json']
if any((out/n).exists() for n in derived):raise ValueError('Preserve existing reviews')
meta=json.loads((out/'build-report.json').read_text());bounds=json.loads((out/'detail-bounds.json').read_text())
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18)
small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)


def read(path):
    with Image.open(path) as im:return im.convert('RGBA')


def flatten(im):return Image.alpha_composite(Image.new('RGBA',im.size,(24,24,28,255)),im).convert('RGB')


def place(canvas,im,xy,size,label):
    factor=min((size[0]-24)/im.width,(size[1]-60)/im.height)
    im=im.resize((max(1,round(im.width*factor)),max(1,round(im.height*factor))),Image.Resampling.LANCZOS)
    canvas.paste(flatten(im),(xy[0]+(size[0]-im.width)//2,xy[1]+48+(size[1]-60-im.height)//2))
    ImageDraw.Draw(canvas).text((xy[0]+12,xy[1]+12),label,font=font,fill='white')


def union(a,b):return (min(a[0],b[0]),min(a[1],b[1]),max(a[2],b[2]),max(a[3],b[3]))

views=('front','left','right','oblique','oblique-left','rear','top')
overview=Image.new('RGB',(1600,1190),(24,24,28));comparison=Image.new('RGB',(1400,7*470+40),(24,24,28))
metrics={}
for i,view in enumerate(views):
    before,after=[read(out/(role+'-'+view+'.png')) for role in ('before','after')]
    assert before.size==after.size==tuple(meta['views'][view]['resolution'])
    box=union(before.getchannel('A').getbbox(),after.getchannel('A').getbbox())
    place(overview,after.crop(box),((i%4)*400,(i//4)*570),(400,570),view.upper())
    for j,(im,role) in enumerate(((before,'BEFORE / 3dd6ab2'),(after,'AFTER / depth trial'))):
        place(comparison,im.crop(box),(j*700,i*470),(700,470),view.upper()+' / '+role)
    if view in ('front','oblique','right'):
        sheet=Image.new('RGB',(before.width*2,before.height+48),(24,24,28))
        for j,(im,label) in enumerate(((before,'BEFORE / 3dd6ab2'),(after,'AFTER / depth hypothesis'))):
            sheet.paste(flatten(im),(j*before.width,48));ImageDraw.Draw(sheet).text((j*before.width+12,12),label,font=font,fill='white')
        sheet.save(out/('before-after-'+('side' if view=='right' else view)+'.png'))
    ma=before.getchannel('A').point(lambda x:255 if x>=128 else 0)
    mb=after.getchannel('A').point(lambda x:255 if x>=128 else 0)
    changed=ImageChops.difference(ma,mb).histogram()[255];area=ImageChops.lighter(ma,mb).histogram()[255]
    diff=ImageChops.difference(flatten(before),flatten(after))
    hist=diff.convert('L').histogram();different=sum(hist[2:])
    metrics[view]={'silhouette_changed_pixels':changed,'silhouette_changed_fraction_of_union':changed/area,'pixels_with_luminance_difference_above_1':different,'same_camera_light_scale':True}
ImageDraw.Draw(overview).text((12,1158),'Depth hypothesis only. Fixed rounded shell and front layout. No measured dimensions or manufacturing approval.',font=small,fill='white')
ImageDraw.Draw(comparison).text((12,7*470+12),'Each pair uses one crop and scale. Same camera, lights, exposure and sample count. Source images retained.',font=small,fill='white')
overview.save(out/'after-overview.png');comparison.save(out/'before-after-overview.png')
layout={}
for region in ('eye','nose','cheek','jaw','spike'):
    sheet=Image.new('RGB',(1400,3*470+40),(24,24,28))
    for i,view in enumerate(('front','oblique','right')):
        box=union(bounds['before'][view][region],bounds['after'][view][region]);layout[region+'-'+view]=box
        for j,role in enumerate(('before','after')):
            place(sheet,read(out/(role+'-'+view+'.png')).crop(box),(j*700,i*470),(700,470),role.upper()+' / '+view+' / '+region)
    ImageDraw.Draw(sheet).text((12,3*470+12),'Identical union crop for each pair; right-side feature. Enlarged for visual review, not dimensional measurement.',font=small,fill='white')
    sheet.save(out/(region+'-closeup.png'))
# Evidence sheet uses registered images only. Conservative silver support excludes rear bellows.
references={x['id']:x for x in meta['references']}
source=read(ROOT/'references'/references['silver-side']['path'])
polygon=[(234,951),(335,610),(370,500),(575,462),(890,472),(1117,436),(1070,544),(1210,547),(1160,700),(1302,697),(1240,780),(1275,867),(1120,1003),(750,1265),(389,1219),(278,1000)]
mask=Image.new('L',source.size,0);ImageDraw.Draw(mask).polygon(polygon,fill=255);source.putalpha(mask)
silver=source.crop(mask.getbbox())
red=read(ROOT/'references'/references['red-front']['path']).crop((235,475,975,1085))
evidence=Image.new('RGB',(1800,1000),(24,24,28))
place(evidence,red,(0,0),(600,470),'red-front / design anchors')
place(evidence,silver,(600,0),(600,470),'silver-side / oblique, NOT side projection')
for i,number in enumerate(('7030','7032','7034')):
    image=read(ROOT/'references/derived/additional-703x'/(number+'-mask-only.png'))
    place(evidence,image,(i*600,480),(600,470),number+' / AI supplementary, uncalibrated')
ImageDraw.Draw(evidence).text((1212,80),'Reference evidence',font=font,fill='white')
ImageDraw.Draw(evidence).text((1212,120),'No camera fitting or depth measurement.',font=small,fill='white')
ImageDraw.Draw(evidence).text((1212,150),'People, UI and bellows are excluded.',font=small,fill='white')
ImageDraw.Draw(evidence).text((12,970),'Source pixels are cropped/masked and resized for this sheet only. Originals and prior derived images are unchanged.',font=small,fill='white')
evidence.save(out/'reference-evidence.png')
layout.update({'reference_silver_polygon_source_pixels':polygon,'reference_red_crop_source_pixels':[235,475,975,1085],'note':'Reference layout is qualitative, not calibrated or registered against model views.'})
(out/'review-layout.json').write_text(json.dumps(layout,indent=2)+'\n')
(out/'render-validation.json').write_text(json.dumps({'views':metrics,'alpha_threshold':128,'note':'Silhouette difference is compared to old model, not reference accuracy. Depth changes should affect oblique/side imagery; posterior shell remains exact.'},indent=2)+'\n')
files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.iterdir()) if p.is_file() and p.name!='artifact-hashes.json'}
(out/'artifact-hashes.json').write_text(json.dumps({'source_sha256':meta['source_sha256'],'files':files},indent=2)+'\n')
print('PASS: matched front/oblique/side comparisons, seven views, five detail sheets and reference evidence')

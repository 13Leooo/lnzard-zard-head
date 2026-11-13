"""Matched camera review sheets. Crops are presentation aids, not measurements."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageChops
from front_geometry import ROOT

p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,required=True)
a=p.parse_args();out=a.output_dir.resolve()
if not out.is_relative_to(ROOT/'outputs'):raise ValueError('Use outputs/')
names=['after-overview.png','before-after-overview.png','before-after-front.png','spike-closeup.png','cheek-closeup.png','boundary-closeup.png','artifact-hashes.json']
if any((out/n).exists() for n in names):raise ValueError('Preserve reviews')
meta=json.loads((out/'build-report.json').read_text())
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18)
small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)
views=('front','left','right','oblique','oblique-left','rear','top')


def read(name):
    with Image.open(out/name) as im:return im.convert('RGBA')


def flatten(im):return Image.alpha_composite(Image.new('RGBA',im.size,(24,24,28,255)),im).convert('RGB')


def place(canvas,im,xy,size,label):
    scale=min((size[0]-24)/im.width,(size[1]-60)/im.height)
    im=im.resize((max(1,round(im.width*scale)),max(1,round(im.height*scale))),Image.Resampling.LANCZOS)
    canvas.paste(flatten(im),(xy[0]+(size[0]-im.width)//2,xy[1]+48+(size[1]-60-im.height)//2))
    ImageDraw.Draw(canvas).text((xy[0]+12,xy[1]+12),label,font=font,fill='white')


def union_box(a,b):
    x=a.getchannel('A').getbbox();y=b.getchannel('A').getbbox()
    return (max(0,min(x[0],y[0])-12),max(0,min(x[1],y[1])-12),min(a.width,max(x[2],y[2])+12),min(a.height,max(x[3],y[3])+12))

overview=Image.new('RGB',(1600,1190),(24,24,28))
comparison=Image.new('RGB',(1400,7*470+40),(24,24,28))
silhouettes={}
for i,view in enumerate(views):
    before,after=[read(role+'-'+view+'.png') for role in ('before','after')]
    assert before.size==after.size==tuple(meta['views'][view]['resolution'])
    mask_a=before.getchannel('A').point(lambda p:255 if p>=128 else 0)
    mask_b=after.getchannel('A').point(lambda p:255 if p>=128 else 0)
    area_a=mask_a.histogram()[255];area_b=mask_b.histogram()[255]
    changed=ImageChops.difference(mask_a,mask_b).histogram()[255]
    union=ImageChops.lighter(mask_a,mask_b).histogram()[255]
    intersection=ImageChops.darker(mask_a,mask_b).histogram()[255]
    silhouettes[view]={'before_foreground_pixels':area_a,'after_foreground_pixels':area_b,
                       'changed_pixels':changed,'changed_fraction_of_union':changed/union,
                       'intersection_over_union':intersection/union}
    box=union_box(before,after)
    place(overview,after.crop(box),((i%4)*400,(i//4)*570),(400,570),view.upper())
    for j,(image,label) in enumerate(((before,'BEFORE / rounded baseline'),(after,'AFTER / surface review'))):
        place(comparison,image.crop(box),(j*700,i*470),(700,470),view.upper()+' / '+label)
    if view=='front':
        sheet=Image.new('RGB',(before.width*2,before.height+48),(24,24,28))
        for j,(im,label) in enumerate(((before,'BEFORE / bd19b64'),(after,'AFTER / front polygons retained'))):
            sheet.paste(flatten(im),(j*before.width,48));ImageDraw.Draw(sheet).text((j*before.width+12,12),label,font=font,fill='white')
        sheet.save(out/'before-after-front.png')
ImageDraw.Draw(overview).text((12,1158),'Appearance review only. Same cameras, materials and lights. Cropped/scaled presentation. No manufacturing dimensions.',font=small,fill='white')
ImageDraw.Draw(comparison).text((12,7*470+12),'Each pair uses an identical crop and scale. Source renders retained at full resolution.',font=small,fill='white')
overview.save(out/'after-overview.png');comparison.save(out/'before-after-overview.png')
crops={}
for region in ('spike','cheek','boundary'):
    sheet=Image.new('RGB',(1400,1000),(24,24,28))
    for i,view in enumerate(('oblique','right')):
        box=meta['views'][view]['detail_boxes']['spike' if region=='spike' else 'cheek']
        if region=='boundary':box=(240,120,850,840) if view=='oblique' else (100,150,680,830)
        crops[region+'-'+view]=box
        for j,role in enumerate(('before','after')):
            place(sheet,read(role+'-'+view+'.png').crop(box),(j*700,i*480),(700,480),role.upper()+' / '+view+' / '+region)
    ImageDraw.Draw(sheet).text((12,972),'Same source-pixel crop for each pair; enlarged for review. Open appearance surfaces; local seam contacts remain.',font=small,fill='white')
    sheet.save(out/(region+'-closeup.png'))
(out/'render-validation.json').write_text(json.dumps({'views':silhouettes,'alpha_threshold':128,'note':'Silhouette masks from matched orthographic renders. Changes include removal of old prism sidewalls; not a photographic agreement or dimensional metric.'},indent=2)+'\n')
(out/'review-layout.json').write_text(json.dumps({'crops':crops,'note':'Matched before/after source-pixel crops, rescaled only on review sheets.'},indent=2)+'\n')
files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.iterdir()) if p.is_file() and p.name!='artifact-hashes.json'}
(out/'artifact-hashes.json').write_text(json.dumps({'source_sha256':meta['source_sha256'],'files':files},indent=2)+'\n')
print('PASS: seven views, matched comparisons, three detail sheets, hashes')

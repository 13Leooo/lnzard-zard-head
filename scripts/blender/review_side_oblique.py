"""Seven matched comparisons and uncertain reference/old/new camera triptychs."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageChops
from front_geometry import ROOT

p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,required=True)
a=p.parse_args();out=a.output_dir.resolve()
if not out.is_relative_to(ROOT/'outputs'):raise ValueError('Use outputs/')
new=['after-overview.png','before-after-overview.png','before-after-front.png','before-after-side.png','before-after-oblique.png','reference-comparisons.png','reference-red-front.png']+['reference-'+s+'.png' for s in ('silver-side','ai-red-7030','ai-red-7032','ai-red-7034')]+[s+'-detail.png' for s in ('forehead-temple','eye-temple','jaw-return','spike-roots')]+['review-layout.json','render-validation.json','artifact-hashes.json']
if any((out/n).exists() for n in new):raise ValueError('Preserve existing review sheets')
meta=json.loads((out/'build-report.json').read_text());bounds=json.loads((out/'detail-bounds.json').read_text())
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18);small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)


def read(path):
    with Image.open(path) as im:return im.convert('RGBA')


def flatten(im):return Image.alpha_composite(Image.new('RGBA',im.size,(24,24,28,255)),im).convert('RGB')


def place(canvas,im,xy,size,label):
    factor=min((size[0]-24)/im.width,(size[1]-64)/im.height)
    im=im.resize((max(1,round(im.width*factor)),max(1,round(im.height*factor))),Image.Resampling.LANCZOS)
    canvas.paste(flatten(im),(xy[0]+(size[0]-im.width)//2,xy[1]+48+(size[1]-64-im.height)//2))
    ImageDraw.Draw(canvas).text((xy[0]+12,xy[1]+12),label,font=font,fill='white')


def union(a,b):return (min(a[0],b[0]),min(a[1],b[1]),max(a[2],b[2]),max(a[3],b[3]))

refs={r['id']:r for r in meta['references']};provenance=json.loads((ROOT/'references/derived/additional-703x/provenance.json').read_text());ref_hashes={}
red=read(ROOT/'references'/refs['red-front']['path']).crop((235,475,975,1085))
silver=read(ROOT/'references'/refs['silver-side']['path'])
polygon=[(234,951),(335,610),(370,500),(575,462),(890,472),(1117,436),(1070,544),(1210,547),(1160,700),(1302,697),(1240,780),(1275,867),(1120,1003),(750,1265),(389,1219),(278,1000)]
mask=Image.new('L',silver.size,0);ImageDraw.Draw(mask).polygon(polygon,fill=255);silver.putalpha(mask);silver=silver.crop(mask.getbbox())
ref_images={'red-front':red,'silver-side':silver}
for record in provenance['images']:
    path=ROOT/'references/derived/additional-703x'/record['output']
    sha=hashlib.sha256(path.read_bytes()).hexdigest();assert sha==record['output_sha256']
    ref_images[record['source_id']]=read(path);ref_hashes[record['source_id']]=sha

views=('front','left','right','oblique','oblique-left','rear','top');metrics={};layout={}
overview=Image.new('RGB',(1600,1190),(24,24,28));comparison=Image.new('RGB',(1400,7*470+40),(24,24,28))
for i,view in enumerate(views):
    before,after=[read(out/(role+'-'+view+'.png')) for role in ('before','after')]
    assert before.size==after.size==tuple(meta['views'][view]['resolution'])
    box=union(before.getchannel('A').getbbox(),after.getchannel('A').getbbox());layout['view-'+view]=box
    place(overview,after.crop(box),((i%4)*400,(i//4)*570),(400,570),view.upper())
    for j,(im,label) in enumerate(((before,'BEFORE / 4a3b21f'),(after,'AFTER / side reconstruction'))):place(comparison,im.crop(box),(j*700,i*470),(700,470),view.upper()+' / '+label)
    if view in ('front','right','oblique'):
        sheet=Image.new('RGB',(2*before.width,before.height+48),(24,24,28))
        for j,(im,label) in enumerate(((before,'BEFORE / 4a3b21f'),(after,'AFTER / swept front shell'))):
            sheet.paste(flatten(im),(j*before.width,48));ImageDraw.Draw(sheet).text((j*before.width+12,12),label,font=font,fill='white')
        sheet.save(out/('before-after-'+('side' if view=='right' else view)+'.png'))
    masks=[im.getchannel('A').point(lambda x:255 if x>=128 else 0) for im in (before,after)]
    changed=ImageChops.difference(*masks).histogram()[255];area=ImageChops.lighter(*masks).histogram()[255]
    metrics[view]={'silhouette_changed_pixels':changed,'changed_fraction_of_union':changed/area,'note':'Full model silhouette, including the intentionally rebuilt anterior exterior; not photographic agreement.'}
ImageDraw.Draw(overview).text((12,1158),'Front shell topology rebuilt; rear vertices retained. Uncalibrated appearance hypothesis, no manufacturing approval.',font=small,fill='white')
ImageDraw.Draw(comparison).text((12,7*470+12),'Each model pair uses identical cameras, lights, crop and scale. Original full-resolution renders retained.',font=small,fill='white')
overview.save(out/'after-overview.png');comparison.save(out/'before-after-overview.png')
for region in ('forehead-temple','eye-temple','jaw-return','spike-roots'):
    sheet=Image.new('RGB',(1400,3*470+40),(24,24,28))
    for i,view in enumerate(('front','oblique','right')):
        box=union(bounds['before'][view][region],bounds['after'][view][region]);layout[region+'-'+view]=box
        for j,role in enumerate(('before','after')):place(sheet,read(out/(role+'-'+view+'.png')).crop(box),(j*700,i*470),(700,470),role.upper()+' / '+view+' / '+region)
    ImageDraw.Draw(sheet).text((12,3*470+12),'Model pairs share a union crop and enlargement. Sharp surface changes are geometry/shading, not added decorative lines.',font=small,fill='white')
    sheet.save(out/(region+'-detail.png'))

allrefs=Image.new('RGB',(2100,5*720+48),(24,24,28))
settings={r['id']:r for r in meta['reference_cameras']['views']}
for i,id in enumerate(('red-front','silver-side','ai-red-7030','ai-red-7032','ai-red-7034')):
    names=[role+'-front.png' if id=='red-front' else role+'-reference-'+id+'.png' for role in ('before','after')]
    before,after=[read(out/n) for n in names];box=union(before.getchannel('A').getbbox(),after.getchannel('A').getbbox())
    layout['reference-models-'+id]=box
    sheet=Image.new('RGB',(2100,768),(24,24,28))
    label='front design guard' if id=='red-front' else 'yaw '+str(settings[id]['yaw_degrees'])+' / elev '+str(settings[id]['elevation_degrees'])+' / nominal 65mm'
    for j,(image,title) in enumerate(((ref_images[id],'REFERENCE / '+id),(before.crop(box),'BEFORE / '+label),(after.crop(box),'AFTER / same hypothesis'))):
        place(sheet,image,(j*700,0),(700,720),title)
        place(allrefs,image,(j*700,i*720),(700,720),title)
    ImageDraw.Draw(sheet).text((12,736),'Uncalibrated camera hypothesis. Reference is independently cropped/scaled; model pair uses one common crop and scale. No fitted dimensions.',font=small,fill='white')
    sheet.save(out/('reference-'+id+'.png'))
ImageDraw.Draw(allrefs).text((12,5*720+12),'Camera uncertainty and disagreements are documented. Reference sources are immutable; models are not warped to match the images.',font=small,fill='white')
allrefs.save(out/'reference-comparisons.png')
layout.update({'silver_support_polygon_source_pixels':polygon,'red_crop_source_pixels':[235,475,975,1085],'verified_existing_derived_sha256':ref_hashes,'reference_scaling':'Independent fit into each reference cell; old/new model cells share identical source-pixel crop and scale.','camera_uncertainty':'See camera-validation.json and side-oblique-references.json; no calibrated or numeric shape-accuracy claim.'})
(out/'review-layout.json').write_text(json.dumps(layout,indent=2)+'\n')
(out/'render-validation.json').write_text(json.dumps({'alpha_threshold':128,'views':metrics},indent=2)+'\n')
files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.iterdir()) if p.is_file() and p.name!='artifact-hashes.json'}
(out/'artifact-hashes.json').write_text(json.dumps({'source_sha256':meta['source_sha256'],'files':files},indent=2)+'\n')
print('PASS: seven matched views, five reference/old/new triptychs, four detail sheets, artifact hashes')

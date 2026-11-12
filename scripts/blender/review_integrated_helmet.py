"""Review sheets with matched before/trial framing and immutable source artifacts."""
import argparse
import json
import hashlib
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from front_geometry import ROOT

p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,required=True)
args=p.parse_args();out=args.output_dir.resolve()
if not out.is_relative_to(ROOT/'outputs'):raise ValueError('Use outputs/')
derived=['trial-overview.png','before-trial-overview.png','before-trial-front.png',
         'before-trial-side.png','before-trial-oblique.png','boundary-detail.png','artifact-hashes.json']
if any((out/n).exists() for n in derived):raise ValueError('Preserve existing reviews')
views=('front','left','right','oblique','oblique-left','rear','top')
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18)
small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)

def read(name):
    with Image.open(out/name) as im:return im.convert('RGBA')

def flatten(im):
    return Image.alpha_composite(Image.new('RGBA',im.size,(24,24,28,255)),im).convert('RGB')

def place(canvas,im,xy,size,label):
    factor=min((size[0]-24)/im.width,(size[1]-52)/im.height)
    im=im.resize((max(1,round(im.width*factor)),max(1,round(im.height*factor))),Image.Resampling.LANCZOS)
    canvas.paste(flatten(im),(xy[0]+(size[0]-im.width)//2,xy[1]+44+(size[1]-52-im.height)//2))
    ImageDraw.Draw(canvas).text((xy[0]+10,xy[1]+10),label,font=font,fill='white')

overview=Image.new('RGB',(1600,1180),(24,24,28))
comparison=Image.new('RGB',(1400,7*470+40),(24,24,28))
for i,view in enumerate(views):
    before,trial=read('before-'+view+'.png'),read('trial-'+view+'.png')
    a,b=before.getchannel('A').getbbox(),trial.getchannel('A').getbbox()
    union=(max(0,min(a[0],b[0])-12),max(0,min(a[1],b[1])-12),
           min(before.width,max(a[2],b[2])+12),min(before.height,max(a[3],b[3])+12))
    place(overview,trial.crop(b),((i%4)*400,(i//4)*570),(400,570),view.upper())
    for j,(im,role) in enumerate([(before,'BEFORE / box trial'),(trial,'TRIAL / integrated')]):
        place(comparison,im.crop(union),(j*700,i*470),(700,470),view.upper()+' / '+role)
    if view in ('front','right','oblique'):
        canvas=Image.new('RGB',(before.width*2,before.height+48),(24,24,28))
        for j,(im,label) in enumerate([(before,'BEFORE - preserved facial trial'),(trial,'INTEGRATED HELMET - exploratory')]):
            canvas.paste(flatten(im),(j*before.width,48))
            ImageDraw.Draw(canvas).text((j*before.width+12,12),label,font=font,fill='white')
        suffix={'front':'front','right':'side','oblique':'oblique'}[view]
        canvas.save(out/('before-trial-'+suffix+'.png'))
ImageDraw.Draw(overview).text((12,1148),'Exploratory shape. Cropped/scaled overview; original render cameras retained. No fit or manufacturing approval.',font=small,fill='white')
ImageDraw.Draw(comparison).text((12,7*470+12),'Each pair uses one union crop and scale. Lighting/camera transforms match; previous artifacts unchanged.',font=small,fill='white')
overview.save(out/'trial-overview.png');comparison.save(out/'before-trial-overview.png')
detail=Image.new('RGB',(1400,900),(24,24,28))
for i,view in enumerate(('oblique','right')):
    # Same fixed source-pixel crop for before/trial; exposes temple and crown joins.
    box=(260,140,850,800) if view=='oblique' else (130,180,650,780)
    for j,role in enumerate(('before','trial')):
        place(detail,read(role+'-'+view+'.png').crop(box),(j*700,i*440),(700,440),role.upper()+' / '+view+' boundary')
detail.save(out/'boundary-detail.png')
names=['zard-integrated-helmet-trial.blend','parameters.json','build-report.json','validation.json']+derived[:-1]+[
    role+'-'+view+'.png' for role in ('before','trial') for view in views]
files={name:hashlib.sha256((out/name).read_bytes()).hexdigest() for name in names}
(out/'artifact-hashes.json').write_text(json.dumps({'source_model_sha256':json.loads((out/'parameters.json').read_text())['source_sha256'],
                                                  'files':files},indent=2)+'\n')
print('PASS: seven-direction review, paired comparisons, boundary details and hashes')

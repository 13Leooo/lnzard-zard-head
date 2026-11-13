"""Concept-only review sheets: one 3D proposal, immutable references and comparison baseline."""
import argparse,hashlib,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,required=True)
a=p.parse_args();out=a.output_dir.resolve()
if not out.is_relative_to(ROOT/'outputs'):raise ValueError('Use outputs/')
derived=['concept-overview.png','reference-comparisons.png','review-layout.json','artifact-hashes.json']+['compare-'+x+'.png' for x in ('red-front','silver-side','ai-red-7030','ai-red-7032','ai-red-7034')]
if any((out/n).exists() for n in derived):raise ValueError('Preserve existing review sheets')
proof=json.loads((out/'render-proof.json').read_text());old=json.loads((out/'old-comparison-proof.json').read_text());c=json.loads((out/'parameters.json').read_text())
assert hashlib.sha256((out/'zard-phase4-concept-a.blend').read_bytes()).hexdigest()==proof['concept_blend_sha256']
assert len({v['geometry_signature'] for v in proof['views'].values()})==1
for view,data in proof['views'].items():assert hashlib.sha256((out/('concept-'+view+'.png')).read_bytes()).hexdigest()==data['image_sha256']
for name,sha in old['images'].items():assert hashlib.sha256((out/name).read_bytes()).hexdigest()==sha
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

refs=json.loads((ROOT/'references/manifest.json').read_text())['references'];index={r['id']:r for r in refs}
for r in refs:assert hashlib.sha256((ROOT/'references'/r['path']).read_bytes()).hexdigest()==r['sha256']
reference={'red-front':read(ROOT/'references'/index['red-front']['path']).crop((235,475,975,1085))}
silver=read(ROOT/'references'/index['silver-side']['path']);polygon=[(234,951),(335,610),(370,500),(575,462),(890,472),(1117,436),(1070,544),(1210,547),(1160,700),(1302,697),(1240,780),(1275,867),(1120,1003),(750,1265),(389,1219),(278,1000)]
mask=Image.new('L',silver.size,0);ImageDraw.Draw(mask).polygon(polygon,fill=255);silver.putalpha(mask);reference['silver-side']=silver.crop(mask.getbbox())
provenance=json.loads((ROOT/'references/derived/additional-703x/provenance.json').read_text())
for r in provenance['images']:
    path=ROOT/'references/derived/additional-703x'/r['output'];assert hashlib.sha256(path.read_bytes()).hexdigest()==r['output_sha256'];reference[r['source_id']]=read(path)
views=('front','oblique','oblique-left','left','right','top','rear');overview=Image.new('RGB',(1600,1190),(24,24,28))
# All concept cells use the same crop covering the seven true renders.
box=None
for view in views:
    image=read(out/('concept-'+view+'.png'));b=image.getchannel('A').getbbox();box=b if box is None else union(box,b)
for i,view in enumerate(views):place(overview,read(out/('concept-'+view+'.png')).crop(box),((i%4)*400,(i//4)*570),(400,570),'CONCEPT A / '+view)
ImageDraw.Draw(overview).text((12,1158),'ONE saved 3D blockout, seven camera views. Independent redesign; not a final mesh or manufacturing approval.',font=small,fill='white')
overview.save(out/'concept-overview.png')
layout={'concept_overview_common_crop':box,'silver_support_polygon_source_pixels':polygon,'red_crop_source_pixels':[235,475,975,1085],'reference_scaling':'Independently cropped/resized, not calibrated or photo-registered.','model_scaling':'Old body display height normalized uniformly to new concept body height. Same camera/light settings, old materials retained; no physical scale correspondence.'}
allrefs=Image.new('RGB',(2100,5*720+48),(24,24,28));view_index={r['id']:r for r in c['reference_views']}
for i,id in enumerate(('red-front','silver-side','ai-red-7030','ai-red-7032','ai-red-7034')):
    view='front' if id=='red-front' else 'reference-'+id
    before=read(out/('old-'+view+'.png'));after=read(out/('concept-'+view+'.png'))
    bbox=union(before.getchannel('A').getbbox(),after.getchannel('A').getbbox());layout[id]=bbox
    sheet=Image.new('RGB',(2100,768),(24,24,28))
    note='front identity, NOT locked trace' if id=='red-front' else 'approx yaw '+str(view_index[id]['yaw'])+' / elev '+str(view_index[id]['elevation'])
    for j,(im,label) in enumerate(((reference[id],'REFERENCE / '+id),(before.crop(bbox),'OLD / b35c628 / '+note),(after.crop(bbox),'NEW / independent Concept A'))):
        place(sheet,im,(j*700,0),(700,720),label);place(allrefs,im,(j*700,i*720),(700,720),label)
    ImageDraw.Draw(sheet).text((12,736),'Rough design review only. Model columns share normalized body height/camera/light/crop. Reference independently scaled; no metric match claim.',font=small,fill='white')
    sheet.save(out/('compare-'+id+'.png'))
ImageDraw.Draw(allrefs).text((12,5*720+12),'7034 drives the side proposal; red-front protects identity only. Contradictions and hidden rear assumptions are explicit in the report.',font=small,fill='white')
allrefs.save(out/'reference-comparisons.png')
(out/'review-layout.json').write_text(json.dumps(layout,indent=2)+'\n')
files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.iterdir()) if p.is_file() and p.name!='artifact-hashes.json'}
(out/'artifact-hashes.json').write_text(json.dumps({'concept_geometry_signature':proof['single_saved_geometry'],'files':files},indent=2)+'\n')
print('PASS: single-concept seven views and five reference/old/new comparisons')

"""Draw authored-surface sections and the local dome grid."""
import gzip
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
DATA = json.loads((OUT/'summary.json').read_text())
BG, TEXT, MUTED = '#101821','#f0f4f8','#b0c1cc'
COLORS = {'dome_outer':'#69c9fd','dome_inner':'#6589df','dome_rim':'#e9a954',
          'dome_cut_edge':'#fa795d','CentralArmor':'#d9b7e8','LeftWedgeArmor':'#d9b7e8',
          'RightWedgeArmor':'#d9b7e8','MouthFrame02':'#fa4f66','MouthMesh02':'#a0dcad',
          'ChinArmor04':'#f8aa7a','HeadRetentionRing02':'#fbd27b'}
OPTIONS = ('baseline','A','B','C')


def text(draw, point, value, size=16, color=TEXT, bold=False):
    font = '/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf'
    draw.text(point,value,font=ImageFont.truetype(font,size),fill=color)


def book(title,subtitle,width,height):
    im = Image.new('RGB',(width,height),BG)
    draw = ImageDraw.Draw(im)
    text(draw,(24,15),title,30,bold=True)
    text(draw,(24,56),subtitle,16,MUTED)
    return im,draw


def sections():
    with gzip.open(OUT/'sections.json.gz','rt') as f:
        data = json.load(f)
    im,d = book('STEP 2.11  |  Mask and dome sections',
        'YZ sections, BU. Front is left. Gray curves in A/B/C are the former dome surfaces.',1515,1355)
    w,h = 342,366
    names = ('Baseline','A  Mouth shadow','B  Mask shadow','C  With ligaments')
    for row,(level,group) in enumerate(data.items()):
        y = 117+row*397
        text(d,(14,y+4),f'X = {float(level):+.2f}',14,MUTED,bold=True)
        for col,(key,title) in enumerate(zip(OPTIONS,names)):
            x = 103+col*349
            if row==0:
                text(d,(x,91),title,17,bold=True)
            crop = Image.new('RGB',(w,h),'#1b2835')
            c = ImageDraw.Draw(crop)
            def point(v):
                return (20+(v[1]+1.61)*129,13+(1.02-v[2])*105)
            for bu in (-1.5,-1,-.5,0,.5):
                px = point((0,bu,0))[0]
                c.line((px,0,px,h),fill='#273848')
            for z in (-2,-1,0,1):
                py = point((0,0,z))[1]
                c.line((0,py,w,py),fill='#273848')
            if key!='baseline':
                # The pre-cut dome trace is drawn below the remaining curves.
                for n in ('dome_outer','dome_inner','dome_rim'):
                    for a,b in group['baseline'][n]:
                        c.line((*point(a),*point(b)),fill='#526171',width=1)
            for n,segments in group[key].items():
                for a,b in segments:
                    c.line((*point(a),*point(b)),fill=COLORS[n],width=1 if n=='MouthMesh02' else 2)
            im.paste(crop,(x,y))
    keys = [('dome_outer','Outer dome'),('dome_inner','Inner dome'),('dome_cut_edge','Opening reveal'),
            ('CentralArmor','Face plates'),('MouthFrame02','Mouth frame'),('MouthMesh02','Woven insert'),
            ('ChinArmor04','Chin'),('HeadRetentionRing02','Retention ring')]
    for i,(k,label) in enumerate(keys):
        x=24+i*184
        d.rectangle((x,1312,x+17,1327),fill=COLORS[k])
        text(d,(x+23,1309),label,15)
    im.save(OUT/'01-sections.png')


def grid():
    im,d = book('STEP 2.11  |  Dome opening ranges',
        'Grid of paired inner/outer cells. Row 0 is the lower rim. Data are unfolded by mesh indices.',1430,580)
    eligible = set(map(tuple,DATA['coverage']['union']))
    keep = {tuple(v['cell']) for v in DATA['keepouts']}
    for k,x in zip('ABC',(34,492,950)):
        selected = set(map(tuple,DATA['cuts'][k]['cells']))
        text(d,(x,100),k,22,bold=True)
        for j,i in [(j,i) for j in range(20) for i in range(17,47)]:
            xy = (x+13*(i-17),141+15*(19-j))
            p=(j,i)
            fill = '#fa785a' if p in selected else '#79b9a0' if p in keep else '#56768e' if p in eligible else '#233241'
            d.rectangle((*xy,xy[0]+11,xy[1]+13),fill=fill)
        for j in (0,5,10,15):
            text(d,(x+395,140+15*(19-j)),str(j),13,MUTED)
        m = DATA['cuts'][k]
        text(d,(x,455),f"{m['paired_cells']} cells  |  {m['fraction_of_outer_area']:.1%} of outer dome",16,bold=True)
        text(d,(x,480),f"{m['connected_openings']} connected opening(s)",15,MUTED)
    for x,color,label in ((35,'#fa785a','Cut cell'),(220,'#79b9a0','Interface keepout retained'),
                          (540,'#56768e','Surveyed mask coverage'),(850,'#233241','Outside accepted coverage')):
        d.rectangle((x,537,x+16,553),fill=color)
        text(d,(x+22,535),label,15,MUTED)
    im.save(OUT/'02-cutout-map.png')


def passing():
    im,d = book('STEP 2.11  |  590 mm direct rays',
                'Left and right virtual pupils. Mixer values are woven-mouth passes out of 442 per control group.',
                1280,461)
    titles = ('Condition','Stage','Level ±45°','Level ±90°','Faders','Knobs','Display')
    px=(25,295,415,565,728,888,1050)
    data = DATA['counts']
    for i,lab in enumerate(titles):
        text(d,(px[i],113),lab,19,bold=True)
    for row,k in enumerate(OPTIONS):
        y=153+55*row
        d.rectangle((22,y,1249,y+44),fill='#1c2b39' if row%2==0 else '#243444')
        mode = data[k]['590']['neutral']['woven']
        cross = lambda f: sum(mode[f].get(v,0) for v in ('mouth','elsewhere'))
        words = (k,f"{cross('front')}/18",f"{cross('level_left45')+cross('level_right45')}/4",
                 f"{cross('level_left90')+cross('level_right90')}/4",
                 *(f"{mode[f].get('mouth',0)}/442" for f in ('faders','knobs','display')))
        for i,word in enumerate(words):
            text(d,(px[i],y+10),word,18,bold=i==0)
    text(d,(25,403),'For all test poses and the mouth-insert-omitted control, see summary.json.',17,MUTED)
    im.save(OUT/'03-visibility.png')


sections()
grid()
passing()

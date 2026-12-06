"""Draw a numbered exploded overview and parts plates from the shipped STLs."""
import json
import math
from pathlib import Path
import struct

from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
HERE=Path(__file__).resolve().parent
AUDIT=json.loads((ROOT/'VALIDATION_REPORT/mesh-audit.json').read_text())
C=[r for r in AUDIT['parts'] if r['scheme']=='C' and r['source']!='coupon']
BG='#14202b'
PALETTE={'DOME':(105,143,172),'FACE':(201,111,107),'EYES':(115,180,218),
         'MOUTH':(185,109,87),'SPIKES':(223,177,101),'TAIL':(145,153,172),'JOINTS':(108,190,160)}


def text(d,p,t,size=18,color='#eff6fb',bold=False):
    font='/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf'
    d.text(p,t,font=ImageFont.truetype(font,size),fill=color)


def geometry(row,installed=False):
    delta=row['assembly_origin_mm'] if installed else [0]*3
    b=(ROOT/row['stl']).read_bytes()
    return [[tuple(x+a for x,a in zip(v,delta)) for v in (r[3:6],r[6:9],r[9:12])]
            for r in (struct.unpack_from('<12fH',b,84+50*i) for i in range(struct.unpack_from('<I',b,80)[0]))]


def proj(p):
    x,y,z=p
    return (.81*x-.58*y,.20*x+.28*y-.94*z,.54*x+.76*y+.34*z)


def raster(d,rows,box,explode=False):
    tris=[]
    for r in rows:
        rgb=PALETTE[r['group']]
        for tri in geometry(r,explode):
            if explode:
                x,y,z=offset(r)
                tri=[(a+x,b+y,c+z) for a,b,c in tri]
            t=[proj(v) for v in tri]
            area=(t[1][0]-t[0][0])*(t[2][1]-t[0][1])-(t[2][0]-t[0][0])*(t[1][1]-t[0][1])
            if abs(area)>1e-6:
                tris.append((t,rgb,area))
    if not tris:
        return
    minx,maxx,miny,maxy=(f(a[i] for t,_,_ in tris for a in t)
                         for i in (0,1) for f in (min,max))
    x,y,w,h=box
    scale=min(w/(maxx-minx),h/(maxy-miny))
    x+=(w-(maxx-minx)*scale)/2
    y+=(h-(maxy-miny)*scale)/2
    for t,rgb,a in sorted(tris,key=lambda x:sum(v[2] for v in x[0])):
        factor=.91 if a>0 else .70
        rgb=tuple(round(c*factor) for c in rgb)
        d.polygon([(x+(p[0]-minx)*scale,y+(p[1]-miny)*scale) for p in t],fill=rgb)


def offset(r):
    k=r['id']
    if k.startswith('D'):
        return ((-1 if 'L' in k else 1)*45,(-1 if k.endswith('F') else 1)*38,50)
    if k.startswith('F'):
        return ((1 if k.startswith('F02') else -1 if k.startswith('F03') else 0)*70,-100,20)
    if k.startswith('E'):
        return ((1 if k in ('E01','E02') else -1)*125,-130,20)
    if k.startswith('M'):
        return ((-1 if k.endswith('a') else 1)*29,-80,-37)
    if k.startswith('S'):
        return ((1 if int(k[1:])%2 else -1)*125,0,68)
    if k.startswith('T'):
        return (0,120,-75)
    return (45,0,20)


def plate(rows,filename,title,sub):
    cellw,cellh=250,198
    im=Image.new('RGB',(1550,116+math.ceil(len(rows)/6)*cellh+32),BG)
    d=ImageDraw.Draw(im)
    text(d,(26,17),title,30,bold=True)
    text(d,(27,59),sub,17)
    for i,r in enumerate(rows):
        j,k=divmod(i,6)
        x,y=25+k*cellw,106+j*cellh
        d.rounded_rectangle((x,y,x+238,y+186),radius=8,fill='#202f3f')
        text(d,(x+11,y+8),r['id'],21,bold=True)
        txt=r['source'].replace('Tail02_','').replace('Armor04','').replace('FittedDome02','Dome')
        text(d,(x+11,y+38),txt,14,'#b7c8d7')
        raster(d,[r],(x+8,y+63,222,91))
        text(d,(x+11,y+162),' × '.join(f'{n:.1f}' for n in r['dimension_mm'])+' mm',15)
    im.save(HERE/filename)


im=Image.new('RGB',(1320,1000),BG)
d=ImageDraw.Draw(im)
text(d,(28,18),'ZARD HEAD  |  C repairable prototype layout',32,bold=True)
text(d,(29,61),'Exploded part groups at illustrative offsets. Part numbers correspond to the plates and the dimension CSV.',17)
raster(d,C,(25,115,890,830),True)
for idx,(group,label) in enumerate((
    ('DOME','D01-LF/LB/RF/RB   dome'),('FACE','F01–F03   face plates'),
    ('EYES','E01–E04   eye modules'),('MOUTH','M01/M02   mouth and chin'),
    ('SPIKES','S01–S06   six spikes'),('TAIL','T01–T15   tail modules'),
    ('JOINTS','J01/J81/J82   ring / seam bridges'))):
    yy=165+88*idx
    d.rectangle((916,yy,938,yy+22),fill=PALETTE[group])
    text(d,(949,yy),label,18,bold=True)
text(d,(916,816),'Black woven insert is a\nseparate commercial component.',17)
text(d,(916,878),'Colors here identify groups.',16,'#b7c8d7')
im.save(HERE/'01-exploded-overview.png')
plate([r for r in C if r['group']!='TAIL'],'02-head-parts.png','C  |  Numbered helmet components','Mesh silhouettes at individual scales. Bounding dimensions are provisional X × Y × Z in mm.')
plate([r for r in C if r['group']=='TAIL'],'03-tail-parts.png','C  |  Numbered tail components','Frame 1 static meshes. Articulation and retention require a separate mechanical prototype.')

"""Numbered exploded head projection and part plate from the actual binary STLs."""
from pathlib import Path
import json
import math
import struct
from PIL import Image, ImageDraw, ImageFont

OUT=Path(__file__).resolve().parent
ROOT=OUT.parent
DATA=json.loads((ROOT/'VALIDATION_REPORT/mesh-audit.json').read_text())
PARTS=[r for r in DATA['parts'] if not r['id'].startswith(('T','J90','J91'))]
GROUPS={'D':(111,156,190),'F':(211,102,110),'E':(129,186,224),'M':(218,128,94),'S':(241,187,101),'J':(110,187,165)}
BG='#121e29'


def label(d,p,s,size=17,bold=False):
    path='/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf'
    d.text(p,s,fill='#eaf1f5',font=ImageFont.truetype(path,size))


def triangles(r):
    buf=(ROOT/r['STL']).read_bytes()
    return [[v[3:6],v[6:9],v[9:12]] for v in
            (struct.unpack_from('<12fH',buf,84+i*50) for i in range(struct.unpack_from('<I',buf,80)[0]))]


def offset(key):
    if key.startswith('D'):
        return ((-1 if 'L' in key else 1)*85,(-1 if key.endswith('F') else 1)*65,110)
    if key.startswith('F'):
        return (-120 if key.startswith('F03') else 120 if key.startswith('F02') else 0,-100,12)
    if key.startswith('E'):
        return (-144 if key in ('E03','E04') else 144,-132,9)
    if key.startswith('M'):
        return (-36 if key.endswith('a') else 36,-76,-111 if key.startswith('M15') else -66)
    if key.startswith('S'):
        return (-160 if int(key[1:])%2==0 else 160,20,38)
    return (15,40,-20)


def project(v):
    x,y,z=v
    return (.87*x-.49*y,.19*x+.33*y-.92*z,-.47*x-.82*y-.38*z)


def paint(d,rows,box,explode=False):
    tris=[]
    for r in rows:
        key=r['id']
        base=r['assy_origin_mm'] if explode else [0]*3
        off=offset(key) if explode else [0]*3
        for tri in triangles(r):
            tr=[project(tuple(a+b+c for a,b,c in zip(v,base,off))) for v in tri]
            depth=sum(v[2] for v in tr)
            tris.append((depth,tr,GROUPS[key[0]]))
    bounds=[(min(p[j] for _,t,_ in tris for p in t),max(p[j] for _,t,_ in tris for p in t)) for j in (0,1)]
    x,y,w,h=box
    lo,hi=bounds[0]; floor,top=bounds[1]
    scale=min(w/(hi-lo),h/(top-floor))
    x+=(w-(hi-lo)*scale)/2
    y+=(h-(top-floor)*scale)/2
    for _,t,color in sorted(tris,key=lambda x:x[0]):
        coords=[(x+(a-lo)*scale,y+(b-floor)*scale) for a,b,_ in t]
        a,b,c=coords
        area=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        d.polygon(coords,fill=tuple(int(i*(.94 if area>0 else .72)) for i in color))


im=Image.new('RGB',(1320,1020),BG)
d=ImageDraw.Draw(im)
label(d,(24,20),'ZARD HEAD  |  STEP 2.15 exploded head',32,True)
label(d,(25,65),'C head-first installed drafts at illustrative offsets. Repair groups use catalog IDs.',17)
paint(d,PARTS,(24,125,900,865),True)
for i,(group,text) in enumerate((('D','D01-LF/LB/RF/RB / shell'),('F','F01–F03 / face plates'),
 ('E','E01–E04 / eye modules'),('M','M01 / frame, M15 / chin'),('S','S01–S06 / spikes'),
 ('J','J01 / ring, J15-X/Y / bridges'))):
    yy=206+i*87
    d.rectangle((941,yy,960,yy+17),fill=GROUPS[group])
    label(d,(969,yy-3),text,17,True)
label(d,(940,792),'Weave and screw envelopes\nare separate from the STL lot.')
im.save(OUT/'01-exploded-head.png')

im=Image.new('RGB',(1410,109+math.ceil(len(PARTS)/6)*180),BG)
d=ImageDraw.Draw(im)
label(d,(24,19),'C head-first  |  Part IDs and provisional mm bounds',30,True)
for i,r in enumerate(sorted(PARTS,key=lambda v:v['id'])):
    j,k=divmod(i,6)
    x=20+k*231;y=89+j*180
    d.rounded_rectangle((x,y,x+219,y+168),radius=8,fill='#223343')
    label(d,(x+10,y+6),r['id'],19,True)
    paint(d,[r],(x+9,y+36,200,90))
    label(d,(x+10,y+128),' × '.join(f'{v:.1f}' for v in r['dimension_mm'])+' mm',14)
    label(d,(x+10,y+147),'TRIAL' if not r['issues'] else 'REVIEW',13)
im.save(OUT/'02-numbered-head-parts.png')

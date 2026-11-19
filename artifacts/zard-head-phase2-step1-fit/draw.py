"""Draw the ten fit-review plates from measure.py outputs."""
import json
import math
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Ellipse
import numpy as np

OUT = Path(__file__).resolve().parent
DATA = json.loads((OUT/'measurements.json').read_text())
DRAW = json.loads((Path(sys.argv[1])/'drawing.json').read_text())
PERSON = DRAW['human']
MESHES = {name:(np.array(m['v']), np.array(m['t'])) for name,m in DRAW['mesh'].items()}
DOME, RING = 'FittedDome02', 'HeadRetentionRing02'
INK, BLUE, TEAL, RED, GOLD = '#203247', '#006783', '#1a8d8e', '#b32245', '#a55309'
plt.rcParams.update({'font.size':10, 'axes.spines.top':False,'axes.spines.right':False,
                     'axes.labelcolor':INK, 'text.color':INK, 'axes.titlecolor':INK})


def color(name):
    if name.startswith('Tail02_'):
        return GOLD
    if name.startswith('Panel'):
        return '#746092'
    if name == RING:
        return TEAL
    if name == DOME:
        return '#476b92'
    return INK


def save(fig, filename, title, detail):
    fig.text(.06,.968,title, ha='left', va='top', fontsize=19, weight='bold')
    fig.text(.06,.917,detail,ha='left',va='top',fontsize=9,color='#506479')
    fig.text(.06,.025,'ZARD HEAD / PHASE 2 / STEP 1     •     600 mm hypothetical wearer     •     uncalibrated model',
             ha='left',fontsize=9,color='#506479')
    fig.savefig(OUT/f'{filename}.png',dpi=145,facecolor='#fbfcfe')
    plt.close(fig)


def setup(ax, x, y, xlim, ylim):
    ax.set(xlabel=x, ylabel=y, xlim=xlim, ylim=ylim, aspect='equal')
    ax.grid(True,color='#dfe6ee',linewidth=.55)
    ax.set_axisbelow(True)


def silhouette(ax, key, projector, view, alpha=.7):
    vertices, triangles = MESHES[key]
    p = vertices[triangles]
    facing = np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]) @ view >= 0
    edges = {}
    for triangle, face in zip(triangles,facing):
        for a,b in zip(triangle,np.roll(triangle,1)):
            edge = tuple(sorted((a,b)))
            edges.setdefault(edge,[]).append(face)
    outline = [edge for edge,faces in edges.items() if len(faces) == 1 or any(faces) != all(faces)]
    if outline:
        ax.add_collection(LineCollection(projector(vertices[np.array(outline)]),colors=color(key),alpha=alpha,linewidths=.68))


def mesh_overlay(ax, project, view, names=None, alpha=.7):
    for key in (MESHES if names is None else names):
        silhouette(ax,key,project,np.array(view),alpha)


def ellipses(ax, axes, names=None, pose=None, highlight=(), signs=(1,1)):
    for name in (PERSON if names is None else names):
        center,radii = map(np.array,PERSON[name])
        c = center
        matrix = np.diag(radii)
        if pose:
            dy,dz,pitch = pose
            pivot = np.array(DATA['neck_pivot_BU'])
            a = math.radians(pitch)
            rotation = np.array(((1,0,0),(0,math.cos(a),-math.sin(a)),(0,math.sin(a),math.cos(a))))
            c = pivot+rotation@(center-pivot)+(0,dy,dz)
            matrix = rotation @ matrix
        transform = np.diag(signs)
        matrix = transform @ matrix[list(axes)]
        vectors, singular, _ = np.linalg.svd(matrix)
        angle = math.degrees(math.atan2(vectors[1,0],vectors[0,0]))
        fill = RED if name in highlight else BLUE
        ax.add_patch(Ellipse(transform @ c[list(axes)],*(2*singular),angle=angle,
                             facecolor=fill+'14',edgecolor=fill,linewidth=1.0))


def cut(ax, key, axes, alpha=.9, names=None):
    for name,segments in DATA['slices'][key].items():
        if segments and (names is None or name in names):
            ax.add_collection(LineCollection(np.array(segments)[:,:,list(axes)], colors=color(name),alpha=alpha,linewidths=1.2))


def witnesses(ax, rows, axes, signs=(1,1)):
    if rows:
        p = np.array([v['helmet_point'] for v in rows])[:,list(axes)]*np.array(signs)
        ax.scatter(*p.T,marker='x',color=RED,s=24,zorder=6,linewidths=1.3)


def static_rows():
    return [(h,n,row) for h,objects in DATA['static'].items()
            for n,row in objects.items() if row['rho'] < 1-1e-5]


def main():
    for label,axes,signs,view,size in (
        ('front',(0,2),(1,1),(0,-1,0),(-2.5,2.5)),
        ('right',(1,2),(1,1),(1,0,0),(-1.55,3.75)),
        ('left',(1,2),(-1,1),(-1,0,0),(-3.75,1.55)),
        ('rear',(0,2),(-1,1),(0,1,0),(-2.5,2.5))):
        fig,ax=plt.subplots(figsize=(7.8,8.0))
        fig.subplots_adjust(top=.88,bottom=.11,left=.15,right=.92)
        setup(ax,'X · BU' if axes[0] == 0 else 'Y · BU','Z · BU',size,(-4.5,1.65))
        project=lambda p: p[...,list(axes)]*np.array(signs)
        ellipses(ax,axes,signs=signs)
        mesh_overlay(ax,project,view)
        ax.legend(handles=[Line2D([0],[0],color=INK,label='Helmet'),Line2D([0],[0],color=BLUE,label='Wearer'),
                           Line2D([0],[0],color=GOLD,label='Tail 02')],ncols=3,loc='lower center')
        save(fig, f'0{("front","right","left","rear").index(label)+1}-{label}',f'{label.capitalize()} / seated wearer',
             'Orthographic mesh silhouettes with the hypothetical anatomy. Overlapping projections are normal.')

    fig,ax=plt.subplots(figsize=(8.0,7.0))
    fig.subplots_adjust(top=.86,bottom=.13,left=.14,right=.96)
    setup(ax,'Y · BU  (+ rear)','Z · BU',(-1.4,3.0),(-2.9,1.45))
    mesh_overlay(ax,lambda p:p[...,[1,2]],(1,0,0),alpha=.19)
    cut(ax,'center',(1,2))
    ellipses(ax,(1,2),('cranium','jaw','nose','mouth','neck'))
    for name in ('crown','forehead','occiput'):
        row=DATA['dome_axis_rays'][name]
        if row['dome']:
            p=np.array(row['from'])+np.array(row['direction'])*row['head_surface_BU']
            q=np.array(row['dome']['point'])
            ax.plot([p[1],q[1]],[p[2],q[2]],marker='.',color=GOLD)
    save(fig,'05-interior','Interior / median cut','Solid lines are the X = 0 section. Faded lines show the side-view contours.')

    fig,(a,b)=plt.subplots(1,2,figsize=(10.3,5.8))
    fig.subplots_adjust(top=.84,bottom=.18,left=.08,right=.97,wspace=.31)
    for ax in (a,b):
        setup(ax,'X · BU','Y · BU',(-1.8,1.8),(-1.18,2.65))
    a.set_title('Lower opening / dome rim + section')
    b.set_title('Retention ring / measured profile')
    cut(a,'opening',(0,1),.85)
    cut(b,'ring',(0,1),.7)
    for ax,name in ((a,'dome_lip'),(b,'ring_top')):
        v=np.array(DATA[name])
        ax.plot(*np.vstack([v,v[0]])[:,:2].T,color=TEAL,linewidth=2)
        lo,hi=v[:,:2].min(axis=0),v[:,:2].max(axis=0)
        ax.annotate('',(hi[0],2.36),(lo[0],2.36),arrowprops={'arrowstyle':'<->','color':INK})
        ax.text(0,2.39,f'{hi[0]-lo[0]:.3f} BU',ha='center',fontsize=9)
        ax.annotate('',(1.44,hi[1]),(1.44,lo[1]),arrowprops={'arrowstyle':'<->','color':INK})
        ax.text(1.49,(lo[1]+hi[1])/2,f'{hi[1]-lo[1]:.3f} BU',rotation=90,va='center',fontsize=9)
    save(fig,'06-opening','Lower entry / ring dimensions','Left: projected dome lip and Z = −0.50 assembly section. Right: ring top bore and Z = 0.27 section.')

    fig,axes=plt.subplots(1,2,figsize=(10.4,6.4))
    fig.subplots_adjust(top=.82,bottom=.14,left=.08,right=.96,wspace=.31)
    rows=static_rows()
    for ax,ij,view,xlim in zip(axes,((1,2),(0,2)),((1,0,0),(0,-1,0)),((-1.2,2.5),(-1.8,1.8))):
        setup(ax,('Y' if ij[0]==1 else 'X')+' · BU','Z · BU',xlim,(-2.2,1.3))
        mesh_overlay(ax,lambda p:p[...,list(ij)],view,(DOME,RING,'ChinArmor04','MouthMesh02','CentralArmor',
                     'LeftWedgeArmor','RightWedgeArmor','EyeR_AnnularSupport','EyeL_AnnularSupport'),.55)
        ellipses(ax,ij,('cranium','jaw','nose','mouth','ear_R','ear_L','neck'),highlight={h for h,_,_ in rows})
        witnesses(ax,[row for _,_,row in rows],ij)
    save(fig,'07-face-contact','Face / seated fit checks','Red crosses mark tested solid intrusions. A projected overlap by itself does not indicate contact.')

    fig,axes=plt.subplots(2,4,figsize=(13.0,8.7))
    fig.subplots_adjust(top=.82,bottom=.09,left=.07,right=.98,hspace=.52,wspace=.37)
    obstacles=(DOME,RING,'ChinArmor04','MouthMesh02','CentralArmor')
    for row,(style,samples) in zip(axes,DATA['paths'].items()):
        peak=min(range(len(samples)),key=lambda i:samples[i]['rho_min'])
        indices=sorted({0,40 if abs(peak-40)>5 else 78,peak,120})
        for ax,i in zip(row,indices):
            data=samples[i]
            setup(ax,'Y · BU','Z · BU',(-1.35,2.37),(-6.05,1.35))
            mesh_overlay(ax,lambda p:p[...,[1,2]],(1,0,0),obstacles,alpha=.6)
            ellipses(ax,(1,2),('cranium','jaw','nose','mouth','ear_R','ear_L','neck'),
                     pose=tuple(data[k] for k in ('dy_BU','dz_BU','pitch_deg')),
                     highlight={k.split('/')[0] for k in data['collisions']})
            witnesses(ax,list(data['collisions'].values()),(1,2))
            ax.set_title(f'{style.replace("_"," ")} / {data["t"]:.0%}\n{len(data["collisions"])} head/neck hits',fontsize=9)
    save(fig,'08-entry-path','Entry and exit / staged sweep','Helmet fixed in the diagrams. Read right to left for removal along the same rigid path.')

    fig,axes=plt.subplots(1,2,figsize=(11.1,5.0))
    fig.subplots_adjust(top=.82,bottom=.18,left=.08,right=.96,wspace=.31)
    for ax,(eye,record) in zip(axes,DATA['vision'].items()):
        blocked=[r for r in record['rays'] if r['hit']]
        clear=[r for r in record['rays'] if not r['hit']]
        for rays,col,label in ((blocked,RED,'Mesh hit'),(clear,TEAL,'No hit within 5 BU')):
            ax.scatter([r['yaw'] for r in rays],[r['pitch'] for r in rays],s=11,c=col,marker='s',label=label)
        ax.scatter([0],[-45],marker='*',s=110,color=GOLD,edgecolor='white',label='Mixer target (approx.)')
        ax.set(xlabel='Yaw · degrees',ylabel='Elevation · degrees',title=f'Eye {eye}',xlim=(-97,97),ylim=(-67,37))
        ax.legend(loc='upper left',fontsize=8)
    save(fig,'09-visibility','Vision / assumed eye positions','5° angular sampling, opaque helmet triangles. Forward is (0°, 0°).')

    fig,axes=plt.subplots(1,2,figsize=(10.7,6.2))
    fig.subplots_adjust(top=.84,bottom=.14,left=.07,right=.97,wspace=.28)
    for ax,ij,view,xlim in zip(axes,((1,2),(0,2)),((1,0,0),(0,-1,0)),((-1,3.75),(-2.55,2.55))):
        setup(ax,('Y' if ij[0]==1 else 'X')+' · BU','Z · BU',xlim,(-4.6,1.6))
        ellipses(ax,ij,('neck','shoulders','upper_back'))
        mesh_overlay(ax,lambda p:p[...,list(ij)],view,alpha=.62)
        neutral=DATA['dj_poses']['neutral']['reading']
        ax.scatter(*np.array([neutral[f'tail/{h}'][1]['helmet_point'] for h in ('neck','shoulders','upper_back')])[:,list(ij)].T,
                   color=GOLD,marker='+',s=45)
        witnesses(ax,[r for h,n,r in static_rows() if h=='upper_back' and n.startswith('Tail02_')],ij)
    save(fig,'10-tail-shoulder','Tail / neck, shoulders and back','Neutral frame 1. Gold marks identify the tail witnesses used for the three distance bounds.')


if __name__ == '__main__':
    main()

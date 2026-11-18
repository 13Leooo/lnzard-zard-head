"""Make matched-scale rear boards and document shortest landmark distances."""
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import review_three_layer_helmet_02 as prior_review

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'artifacts/three-layer-helmet-03'
BG = '#e6ebed'
INK = '#172d39'
FONT = ImageFont.load_default(size=22)


def composite(name):
    with Image.open(OUT/(name+'.png')) as loaded:
        assert loaded.size == (720,720)
        rgba = loaded.convert('RGBA')
    back = Image.new('RGB', rgba.size, BG)
    back.paste(rgba, mask=rgba.getchannel('A'))
    return back


def views():
    board = Image.new('RGB',(1440,1010),BG)
    draw = ImageDraw.Draw(board)
    shots = [('front','Front'),('right','True right'),('oblique-right','45-degree oblique'),
             ('rear','True rear'),('top','Top'),('dome-only','Isolated dome')]
    for i,(view,label) in enumerate(shots):
        x,y = i%3*480,i//3*505
        draw.text((x+12,y+7),label,fill=INK,font=FONT)
        board.paste(composite(view).resize((455,455),Image.Resampling.LANCZOS),(x+12,y+35))
    board.save(OUT/'review-views.png')


def rear_comparison():
    board = Image.new('RGB',(1440,790),BG)
    draw = ImageDraw.Draw(board)
    draw.text((18,12),'TRUE REAR  /  MATCHED ORTHOGRAPHIC CAMERA AND SCALE',fill=INK,font=FONT)
    for i,(name,title) in enumerate([('rear-02','02 / Baseline'),('rear','03 / Fitted dome')]):
        x=i*720
        draw.text((x+18,46),title,fill=INK,font=FONT)
        board.paste(composite(name),(x,68))
    board.save(OUT/'rear-comparison.png')


def gap_zoom(report):
    # Use the rear camera's 4.8-unit orthographic field at 720 px.
    crop=(87,93,633,444)
    scale=1.4
    shot=composite('rear').crop(crop).resize((764,491),Image.Resampling.LANCZOS)
    board=Image.new('RGB',(1200,600),BG)
    board.paste(shot,(15,53))
    draw=ImageDraw.Draw(board)
    draw.text((15,13),'03 REAR CLOSE-UP / ARMOR TO DOME',fill=INK,font=FONT)
    draw.text((795,63),'Shortest 3D gap / scene units',fill=INK,font=FONT)
    font=ImageFont.load_default(size=17)

    def pixel(v):
        x,y,z=v
        return (15+(360-150*x-crop[0])*scale,53+(360-150*(z+.5)-crop[1])*scale)

    landmarks={row['control']:row for row in report['armor_gap_landmarks']}
    for i,key in enumerate(('F01','F02R','F02L','BandR','BandL','TempleJ_R','TempleJ_L')):
        row=landmarks[key]
        a,b=pixel(row['armor_xyz']),pixel(row['nearest_dome_xyz'])
        draw.line((a,b),fill='#ff984d',width=3)
        for x,y in (a,b):
            draw.ellipse((x-3,y-3,x+3,y+3),fill='#ff984d')
        x,y=b
        draw.text((x+5,y+4),str(i+1),fill='white',stroke_width=2,stroke_fill='#18232b',font=font)
        draw.text((795,102+47*i),f'{i+1}  {key:<11}  {row["02"]:.3f}  →  {row["03"]:.3f}',
                  fill=INK,font=font)
    draw.text((795,450),'02 baseline → 03 fitted dome',fill=INK,font=font)
    draw.text((795,481),'Projected lines are foreshortened.',fill=INK,font=font)
    draw.text((795,512),'No armor/dome intersection.',fill=INK,font=font)
    board.save(OUT/'gap-zoom.png')


if __name__ == '__main__':
    report=json.loads((OUT/'validation.json').read_text())
    meshes=json.loads((ROOT/'outputs/three-layer-helmet-03-geometry.json').read_text())
    meshes.pop('Dome02_original')
    prior_review.OUT=OUT
    prior_review.sections({k:np.array(v) for k,v in meshes.items()})
    views()
    rear_comparison()
    gap_zoom(report)
    with (OUT/'gap-distances.csv').open('w',newline='') as csvfile:
        rows=csv.writer(csvfile,lineterminator=chr(10))
        rows.writerow(['armor_part','control_point','02_scene_units','03_scene_units'])
        for row in report['armor_gap_landmarks']:
            rows.writerow([row['part'],row['control'],f'{row["02"]:.6f}',f'{row["03"]:.6f}'])

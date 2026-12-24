"""Dimensioned 3 mm panel proposal and drill schedule for the 3U layout.

Panel features are a mechanical draft; jack nut counterbores, button travel,
knob clearance and the display window require confirmation before machining.
"""
from pathlib import Path
import csv
import json
from html import escape
import oled
from geometry import (HP, PANEL_WIDTH as W, PANEL_HEIGHT as H, LEFT, TOP,
                      WIDTH, HEIGHT, MARGIN_X, MARGIN_Y, COLUMN)

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'review/2026-12-13/3U-layout'
centres=json.loads((OUT/'front-control-centres.json').read_text())
PX,PY=LEFT-MARGIN_X,TOP-MARGIN_Y
# J8's four mounting holes are in the carrier only. The faceplate is cut
# over the active pixels, not the centre of the OLED daughterboard.
x,y=centres.pop('J8')
cx,cy=round(x-PX,3),round(y-PY+oled.ACTIVE_Y,3)
ww,wh=oled.WINDOW
left,top=cx-ww/2,cy-wh/2
right,bottom=cx+ww/2,cy+wh/2
(OUT/'oled-fit.svg').write_text(oled.fit_template())
holes=[]
for ref,(x,y) in centres.items():
    if ref=='ENC1':
        d,pocket,label=8.2,0,'ENC / PUSH'
    elif ref.startswith('VR'):
        d,pocket,label=7.2,0,'CTRL '+ref[2:]
    elif ref.startswith('J_'):
        d,pocket=6.2,12
        label=ref[2:].replace('_',' ').replace('AUDIO ','')
        label=label.replace('L1','L').replace('R1','R')
    elif ref=='SW1':
        d,pocket,label=6.2,0,'FUNCTION'
    else:
        raise ValueError('Unexpected front control: '+ref)
    holes.append((ref,round(x-PX,3),round(y-PY,3),d,pocket,label))
rail_right=round(7.5+(HP-3)*5.08,3)
for i,(x,y) in enumerate([(7.5,3),(rail_right,3),(7.5,H-3),(rail_right,H-3)]):
    holes.append(('RAIL%d'%(i+1),x,y,3.2,0,''))

with (OUT/'faceplate-hole-schedule.csv').open('w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['reference','x_from_left_mm','y_from_top_mm','through_diameter_mm',
                'front_counterbore_diameter_mm','front_counterbore_depth_mm','label',
                'through_width_mm','through_height_mm'])
    for ref,x,y,d,cb,label in holes:
        assert max(abs(x-cx)-ww/2,abs(y-cy)-wh/2) > max(d,cb)/2
        w.writerow([ref,round(x,3),round(y,3),d,cb,1 if cb else 0,label,'',''])
    w.writerow(['J8',cx,cy,'',0,0,'OLED',ww,wh])

head=f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}">'
parts=[head,f'<rect x="0.1" y="0.1" width="{W-.2:g}" height="{H-.2:g}" rx=".7" fill="#20262c" stroke="#9ca7af" stroke-width=".2"/>',
       '<g font-family="Arial,sans-serif" text-anchor="middle" fill="#f3f5f6">',
       f'<text x="{sum(COLUMN)/len(COLUMN)-PX:g}" y="14" font-size="4">MesoShatter</text>',
       f'<rect x="{left:g}" y="{top:g}" width="{ww}" height="{wh}" fill="#0b171f" stroke="#dce4e8" stroke-width=".2"/>']
for ref,x,y,d,cb,label in holes:
    if cb:
        parts.append(f'<circle cx="{x}" cy="{y}" r="{cb/2}" fill="#67727c" stroke="#a1adb7" stroke-width=".2"/>')
    parts.append(f'<circle cx="{x}" cy="{y}" r="{d/2}" fill="#111519" stroke="#dce4e8" stroke-width=".2"/>')
    if label:
        tx,ty = x,y-(9 if ref.startswith('VR') or ref=='ENC1' else 7.2)
        parts.append(f'<text x="{tx}" y="{ty}" font-size="1.6">{escape(label)}</text>')
parts.extend(['</g>','</svg>'])
(OUT/'faceplate-front.svg').write_text('\n'.join(parts))

# DXF with separate through-cut and front counterbore layers, in millimetres.
dxf=['0','SECTION','2','HEADER','9','$INSUNITS','70','4','0','ENDSEC','0','SECTION','2','ENTITIES']
def line(x1,y1,x2,y2,layer):
    dxf.extend(['0','LINE','8',layer,'10',str(x1),'20',str(y1),'11',str(x2),'21',str(y2)])
for a,b in [((0,0),(W,0)),((W,0),(W,H)),((W,H),(0,H)),((0,H),(0,0))]:
    line(*a,*b,'OUTLINE')
corners=[(left,top),(right,top),(right,bottom),(left,bottom)]
for (x1,y1),(x2,y2) in zip(corners,corners[1:]+corners[:1]):
    line(round(x1,3),round(H-y1,3),round(x2,3),round(H-y2,3),'THROUGH')
for ref,x,y,d,cb,label in holes:
    for dia,layer in [(d,'THROUGH'),(cb,'FRONT_POCKET_1MM')]:
        if dia:
            dxf.extend(['0','CIRCLE','8',layer,'10',str(x),'20',str(H-y),'40',str(dia/2)])
dxf.extend(['0','ENDSEC','0','EOF'])
(OUT/'faceplate-draft.dxf').write_text('\n'.join(dxf)+'\n')

# Separate readable engineering sheet; z dimensions use the carrier's front as 0.
panel='\n'.join(parts[1:-1])
sheet=f'''<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="940" viewBox="0 0 220 188">
<style>text {{font-family:Arial,sans-serif;fill:#162333}} .panel text{{fill:#f3f5f6}} .small{{font-size:2.7px}} .note{{font-size:3px}}</style>
<rect width="220" height="188" fill="#f5f7fa"/>
<text x="10" y="12" font-size="6">MesoShatter · 3U mechanical placement</text>
<text x="10" y="19" class="note">{HP} HP · 3 mm faceplate · {WIDTH} × {HEIGHT} mm carrier PCB · dimensions in mm</text>
<g class="panel" transform="translate(10 27)">{panel}</g>
<rect x="{10+MARGIN_X}" y="{27+MARGIN_Y}" width="{WIDTH}" height="{HEIGHT}" fill="none" stroke="#28b8cc" stroke-width=".4" stroke-dasharray="2 1"/>
<text x="10" y="163" class="note">{W} × {H} panel; cyan dashed line = PCB behind panel.</text>
<text x="10" y="169" class="note">Grey rings: Ø12 × 1 deep FRONT jack nut pockets; Ø6.2 through.</text>
<text x="10" y="175" class="note">Ø7.2 pots. Ø8.2 encoder clearance; no encoder nut. Omit jack washers.</text>
<text x="10" y="181" class="note">OLED {ww} × {wh} through, centre ({cx}, {cy}) from panel top left. Verify fit before machining.</text>
<g transform="translate(134 27)">
<text x="0" y="0" font-size="4">Jack section</text>
<text x="0" y="6" class="small">PCB front z = 0</text>
<rect x="4" y="50" width="60" height="3.2" fill="#b18c40"/>
<text x="4" y="59" class="small">1.6 PCB</text>
<rect x="23" y="30" width="22" height="20" fill="#222b34"/>
<rect x="28" y="21" width="12" height="9" fill="#abb5bd"/>
<path d="M4 24 H24 V26 H44 V24 H64 V30 H4 Z" fill="#4b5965"/>
<rect x="25" y="21" width="18" height="5" fill="#d3ac55"/>
<rect x="30.5" y="20.9" width="7" height="10" fill="#111"/>
<text x="0" y="68" class="note">Panel rear z = 10</text>
<text x="0" y="74" class="note">Panel front z = 13</text>
<text x="0" y="80" class="note">Nut pocket floor z = 12</text>
<text x="0" y="86" class="note">Jack thread end z ≈ 14.5</text>
<text x="0" y="92" class="note">Nominal engagement: 2.5</text>
<text x="0" y="105" font-size="4">Rear arrangement</text>
<text x="0" y="113" class="note">Seed sockets straddle first jack column.</text>
<text x="0" y="119" class="note">Trim jack leads; verify Seed clearance.</text>
<text x="0" y="125" class="note">16 × 18 pitch. Use Ø12 or smaller knobs.</text>
<text x="0" y="135" class="small">Control models are simplified envelopes.</text>
<text x="0" y="141" class="small">Routing incomplete. Check oled-fit.svg.</text>
</g></svg>'''
(OUT/'mechanical-drawing.svg').write_text(sheet)
print('Created faceplate SVG, dimensioned drawing, DXF, and hole schedule.')

"""Dimensioned 3 mm panel proposal and drill schedule for the 3U layout.

Panel features are a mechanical draft; jack nut counterbores, button travel,
and LED mounting heights require physical confirmation before machining.
"""
from pathlib import Path
import csv
import json
from html import escape

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'review/2026-12-13/3U-layout'
centres=json.loads((OUT/'front-control-centres.json').read_text())
W,H=172.38,128.5
PX,PY=37.81,9.75
holes=[]
for ref,(x,y) in centres.items():
    if ref.startswith('VR'):
        d,pocket,label=7.2,0,'CTRL '+ref[2:]
    elif ref.startswith('J_'):
        d,pocket=6.2,12
        label=ref[2:].replace('_',' ').replace('AUDIO ','')
        label=label.replace('L1','L').replace('R1','R').replace('IN1','IN').replace('OUT1','OUT').replace('THRU1','THRU')
    elif ref.startswith('LED'):
        d,pocket,label=5.2,0,'RGB' if ref=='LED1' else 'STATUS'
    else:
        d,pocket,label=6.2,0,('BUTTON '+ref[2:]) if ref in ('SW1','SW2') else ('SWITCH '+ref[2:])
    holes.append((ref,x-PX,y-PY,d,pocket,label))
for i,(x,y) in enumerate([(7.5,3),(7.5+31*5.08,3),(7.5,125.5),(7.5+31*5.08,125.5)]):
    holes.append(('RAIL%d'%(i+1),x,y,3.2,0,''))

with (OUT/'faceplate-hole-schedule.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow(['reference','x_from_left_mm','y_from_top_mm','through_diameter_mm',
                'front_counterbore_diameter_mm','front_counterbore_depth_mm','label'])
    for ref,x,y,d,cb,label in holes:
        w.writerow([ref,round(x,3),round(y,3),d,cb,1 if cb else 0,label])

head=f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}">'
parts=[head,'<rect x="0.1" y="0.1" width="172.18" height="128.3" rx=".7" fill="#20262c" stroke="#9ca7af" stroke-width=".2"/>',
       '<g font-family="Arial,sans-serif" text-anchor="middle" fill="#f3f5f6">',
       '<text x="110" y="11" font-size="4">MesoShatter</text>']
for ref,x,y,d,cb,label in holes:
    if cb:
        parts.append(f'<circle cx="{x}" cy="{y}" r="{cb/2}" fill="#67727c" stroke="#a1adb7" stroke-width=".2"/>')
    parts.append(f'<circle cx="{x}" cy="{y}" r="{d/2}" fill="#111519" stroke="#dce4e8" stroke-width=".2"/>')
    if label:
        parts.append(f'<text x="{x}" y="{y-7.2}" font-size="1.6">{escape(label)}</text>')
parts.extend(['</g>','</svg>'])
(OUT/'faceplate-front.svg').write_text('\n'.join(parts))

# DXF with separate through-cut and front counterbore layers, in millimetres.
dxf=['0','SECTION','2','HEADER','9','$INSUNITS','70','4','0','ENDSEC','0','SECTION','2','ENTITIES']
def line(x1,y1,x2,y2,layer):
    dxf.extend(['0','LINE','8',layer,'10',str(x1),'20',str(y1),'11',str(x2),'21',str(y2)])
for a,b in [((0,0),(W,0)),((W,0),(W,H)),((W,H),(0,H)),((0,H),(0,0))]:
    line(*a,*b,'OUTLINE')
for ref,x,y,d,cb,label in holes:
    for dia,layer in [(d,'THROUGH'),(cb,'FRONT_POCKET_1MM')]:
        if dia:
            dxf.extend(['0','CIRCLE','8',layer,'10',str(x),'20',str(H-y),'40',str(dia/2)])
dxf.extend(['0','ENDSEC','0','EOF'])
(OUT/'faceplate-draft.dxf').write_text('\n'.join(dxf)+'\n')

# Separate readable engineering sheet; z dimensions use the carrier's front as 0.
panel='\n'.join(parts[1:-1])
sheet=f'''<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="940" viewBox="0 0 280 188">
<style>text {{font-family:Arial,sans-serif;fill:#162333}} .panel text{{fill:#f3f5f6}} .small{{font-size:2.7px}} .note{{font-size:3px}}</style>
<rect width="280" height="188" fill="#f5f7fa"/>
<text x="10" y="12" font-size="6">MesoShatter · 3U mechanical placement</text>
<text x="10" y="19" class="note">34 HP · 3 mm faceplate · 168 × 108 mm carrier PCB · dimensions in mm</text>
<g class="panel" transform="translate(10 27)">{panel}</g>
<rect x="12.19" y="37.25" width="168" height="108" fill="none" stroke="#28b8cc" stroke-width=".4" stroke-dasharray="2 1"/>
<text x="10" y="163" class="note">172.38 × 128.5 panel; cyan dashed line = PCB behind panel.</text>
<text x="10" y="169" class="note">Grey rings: Ø12 × 1 deep FRONT jack nut pockets; Ø6.2 through.</text>
<text x="10" y="175" class="note">Ø7.2 pot holes. Retain hex nuts; fit without extra jack washers.</text>
<text x="10" y="181" class="note">Mechanical draft — verify nut sizes, switch travel and LED heights before machining.</text>
<g transform="translate(192 31)">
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
<text x="0" y="113" class="note">Seed on rear sockets.</text>
<text x="0" y="119" class="note">All support electronics rear.</text>
<text x="0" y="125" class="note">Allow access to USB / SD.</text>
<text x="0" y="135" class="small">Control models are simplified envelopes.</text>
<text x="0" y="141" class="small">New electrical routing still required.</text>
</g></svg>'''
(OUT/'mechanical-drawing.svg').write_text(sheet)
print('Created faceplate SVG, dimensioned drawing, DXF, and hole schedule.')

"""Check the saved MesoSphere carrier and draw the 24 HP faceplate. KiCad 10 Python.

Does not place or route the board. The KiCad project in the parent directory is the source.
Panel coordinates are mm from upper left as seen by the player, +Y down.
"""
import csv
import math
from pathlib import Path
import subprocess

import pcbnew as p

OUT = Path(__file__).resolve().parents[1]
BOARD = 'MesoSphere.kicad_pcb'
def mm(v):
    return (p.ToMM(v.x),p.ToMM(v.y))


def bounds(item):
    r = item.GetBoundingBox(False,False) if isinstance(item,p.FOOTPRINT) else item.GetBoundingBox()
    return tuple(p.ToMM(i) for i in (r.GetX(),r.GetY(),r.GetRight(),r.GetBottom()))


def overlap(a,b,gap=0):
    return a[0]<b[2]+gap and a[2]>b[0]-gap and a[1]<b[3]+gap and a[3]>b[1]-gap


def front_bodies(fps):
    # Keep solder pads out from under flush housings. The elevated display
    # has a separate screw/head clearance check and is installed last.
    for ref,f in fps.items():
        if f.GetLayer()!=p.F_Cu or ref=='J8':
            continue
        x,y = mm(f.GetPosition())
        if ref.startswith('VR'):
            x,y = x+2.5,y-7.5
            w,h = 6.4,5.1
        elif ref.startswith('J_'):
            w,h = 4.75,5.45
        elif ref=='SW1':
            w,h = 3.3,3.3
        else:
            assert ref=='ENC1'
            w,h = 6.5,6.9
        yield (x-w,y-h,x+w,y+h)


SEED = (79.88,70,100.12,128)
POWER = (48.5,38.6,59.5,58.3)


W, H = 121.58, 128.5
LEFT, TOP = 30, 20
BW, BH = 118, 108
X0, Y0 = LEFT - (W - BW) / 2, TOP - (H - BH) / 2
HEX = (27.29, 94.25)
# Overall limits from the Rev C3 PCB, slightly conservative sharp corners.
HX, HY = 23.243, 26.447
JACKS = ['CV IN 1', 'CV IN 2', 'CV IN 3', 'CV IN 4',
         'CV OUT 1', 'CV OUT 2', 'AUDIO IN L', 'AUDIO OUT L',
         'GATE 1', 'GATE 2', 'AUDIO IN R', 'AUDIO OUT R']


def position(f):
    x, y = mm(f.GetPosition())
    if f.GetReference().startswith('VR'):
        assert f.GetOrientationDegrees() == 90
        x, y = x + 2.5, y - 7.5
    return round(x-X0, 4), round(y-Y0, 4)


def check(board, fps):
    assert board.GetCopperLayerCount() == 4 and len(fps) == 105
    assert {z.GetLayer() for z in board.Zones() if z.IsFilled()
            and z.GetNetname() == 'GND'} == {p.In1_Cu, p.In2_Cu}
    board.BuildConnectivity()
    conn = board.GetConnectivity()
    nets = {}
    for f in fps.values():
        for pad in f.Pads():
            assert pad.GetAttribute() != p.PAD_ATTRIB_SMD
            n = pad.GetNetname()
            if n and not n.startswith('unconnected-'):
                nets.setdefault(n, []).append(pad)
    for n, pads in nets.items():
        connected = {i.m_Uuid.AsString() for i in conn.GetConnectedItems(pads[0])}
        assert len(pads) > 1 and all(a.m_Uuid.AsString() in connected for a in pads[1:]), n
    print(len(nets), 'continuous nets;', len(nets['GND']), 'GND pads')
    for name, pins in {
        'TFT_SCK': ['A1.3','J9.4'], 'TFT_MOSI': ['A1.7','J9.6'],
        'TFT_CS': ['A1.4','J9.7'], 'TFT_DC': ['A1.5','J9.9'],
        'HEX_SCL': ['A1.12','J8.4','R82.2'], 'HEX_SDA': ['A1.13','J8.3','R81.2'],
        '+3.3V': ['A1.38','J8.2','J9.1','R81.1','R82.1'],
        'GND': ['J8.1','J9.3']}.items():
        for key in pins:
            ref, pin = key.split('.')
            assert fps[ref].FindPadByNumber(pin).GetNetname() == name, key
            assert not fps[ref].IsDNP()
    assert fps['J9'].GetOrientationDegrees() == 0
    assert fps['J8'].GetOrientationDegrees() == -90 and position(fps['J8']) == (11.91,113.25)
    # Check component clearance, plus right-angle socket and 15 mm
    # straight plug approach, and 3.07 mm rear radius at the four TFT screws.
    controls = {r:f for r,f in fps.items() if r not in ('J8','J9')}
    bodies = list(front_bodies(controls)) + [(31.23,98,41.39,123)]
    back = [POWER, SEED]
    for r,f in fps.items():
        if r in ('A1','P1'):
            back.append(bounds(f))
        elif f.GetLayer() == p.F_Cu:
            for pad in f.Pads():
                x,y,u,v = bounds(pad)
                g = 1.72 if r == 'J9' and not pad.GetNumber() else .55
                back.append((x-g,y-g,u+g,v+g))
    for r,f in fps.items():
        if f.GetLayer() == p.B_Cu and r not in ('A1','P1'):
            box = bounds(f)
            assert not any(overlap(box, o, .04) for o in back), r
            back.append(box)
            for pad in f.Pads():
                assert not any(overlap(bounds(pad), o, .25) for o in bodies), r
    x,y = mm(fps['J9'].GetPosition())
    assert not any(overlap((x-19.05,y-17.78,x+19.05,y+17.78), o, .5) for o in bodies)


def geometry(fps):
    holes = []
    jacks = sorted((position(f)[::-1], r) for r,f in fps.items() if r.startswith('J_'))
    assert len(jacks) == len(JACKS)
    for ((y,x),r),name in zip(jacks, JACKS):
        holes.append((r,x,y,6.2,12,name))
    for i in range(1,9):
        r = 'VR'+str(i)
        holes.append((r,*position(fps[r]),7.2,0,'CTRL '+str(i)))
    holes.append(('ENC1',*position(fps['ENC1']),8.2,0,'ENC / PUSH'))
    holes.append(('SW1',*position(fps['SW1']),6.2,0,'FUNCTION'))
    for i,(x,y) in enumerate([(7.5,3),(114.18,3),(7.5,125.5),(114.18,125.5)],1):
        holes.append(('RAIL'+str(i),x,y,3.2,0,''))
    # Transform EAGLE display-side active rectangle to JP1-up front view:
    # (x,y) = (eagle_y - 13.97, 17.78 - eagle_x). Glass is not centred.
    x,y = position(fps['J9'])
    windows = [('J9',round(x-.0615,4),round(y+.8515,4),26,26),
               ('HEX_RELIEF',HEX[0]+2.25,HEX[1],37.5,18)]
    # Knob, nut and jack-counterbore envelopes; include space for a finger at SW1.
    circles = []
    for r,x,y,d,c,_ in holes:
        rad = 8 if r == 'ENC1' else 6 if r.startswith('VR') or r == 'SW1' else max(c,d)/2
        assert min(x,W-x,y,H-y) > rad
        for a,b,q in circles:
            assert math.hypot(a-x,b-y) > q+rad+1, r
        for _,a,b,w,h in windows:
            assert math.hypot(max(0,abs(a-x)-w/2),max(0,abs(b-y)-h/2)) > rad+1, r
        # Conservative separation using the six extended edge lines.
        dx,dy = abs(x-HEX[0]), abs(y-HEX[1])
        assert max(dx-HX, .5*dx+math.sqrt(.75)*dy-HX) > rad+1, r
        circles.append((x,y,rad))
    return holes, windows


def cuts(holes, windows):
    with (OUT/'panel-cuts.csv').open('w') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(['ref','x_mm','y_mm','drill_dia','front_bore_dia','front_bore_depth','cut_width','cut_height','label'])
        for r,x,y,d,c,name in holes:
            w.writerow([r,x,y,d,c,1 if c else 0,'','',name])
        for r,x,y,a,b in windows:
            w.writerow([r,round(x,4),y,'',0,0,a,b,'THROUGH'])
    dxf = ['0','SECTION','2','HEADER','9','$INSUNITS','70','4','0','ENDSEC','0','SECTION','2','ENTITIES']
    def box(layer,x,y,w,h):
        a,b = x-w/2,H-y+h/2
        corners = [(a,b),(a+w,b),(a+w,b-h),(a,b-h)]
        for (x1,y1),(x2,y2) in zip(corners,corners[1:]+corners[:1]):
            dxf.extend(['0','LINE','8',layer,'10',f'{x1:.4f}','20',f'{y1:.4f}','11',f'{x2:.4f}','21',f'{y2:.4f}'])
    box('OUTLINE',W/2,H/2,W,H)
    for _,x,y,w,h in windows:
        box('THROUGH',x,y,w,h)
    for _,x,y,d,c,_ in holes:
        for size,layer in [(d,'THROUGH'),(c,'FRONT_DEPTH_1MM')]:
            if size:
                dxf.extend(['0','CIRCLE','8',layer,'10',str(x),'20',f'{H-y:.4f}','40',str(size/2)])
    (OUT/'faceplate.dxf').write_text('\n'.join(dxf+['0','ENDSEC','0','EOF','']))


def draw(fps, holes, windows, fit):
    ink = '#152c40' if fit else '#faf7ee'
    accent = '#006f78' if fit else '#70efd2'
    dark = '#101922'
    lines = []
    add = lines.append
    def label(x,y,s,size=1.9,color=ink,anchor='middle'):
        add(f'<text x="{x}" y="{y}" fill="{color}" text-anchor="{anchor}" font-size="{size}">{s}</text>')
    def rect(x,y,w,h,fill,stroke='none',rx=0):
        add(f'<rect x="{x-w/2}" y="{y-h/2}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}"/>')
    def circle(x,y,r,fill,stroke='none'):
        add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}"/>')
    def cross(x,y):
        add(f'<path d="M{x-1},{y}h2 M{x},{y-1}v2" stroke="{ink}"/>')
    pw,ph = (210,160) if fit else (W,H)
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{pw}mm" height="{ph}mm" viewBox="0 0 {pw} {ph}">')
    add('<g font-family="Helvetica,Arial,sans-serif" font-weight="bold" stroke-width=".16">')
    if fit:
        label(9,10,'MesoSphere   /   Rev A     •     24 HP     /     FRONT FIT CHECK',4.1,ink,'start')
        add('<g transform="translate(9 16)">')
    rect(W/2,H/2,W,H,'white' if fit else '#202834',ink if fit else 'none')
    if fit:
        add('<g stroke-dasharray="1 .7">')
        rect(W/2,H/2,BW,BH,'none','#8295a7')
        x,y = position(fps['J9'])
        rect(x,y,38.1,35.56,'none',accent)
        for pad in fps['J9'].Pads():
            a,b = mm(pad.GetPosition())
            circle(a-X0,b-Y0,.5 if pad.GetNumber() else 1.35,'none',accent)
        add('</g>')
    else:
        label(85.79,10.8,'M E S O S H A T T E R',3.45)
        label(85.79,119.5,'H E X    /    A',1.9,accent)
        label(27.29,13.4,'D U A L    C H A O S',1.9,accent)
    for r,x,y,d,c,name in holes:
        if c:
            circle(x,y,c/2,'none' if fit else '#475363',ink)
        circle(x,y,d/2,'none' if fit else dark,ink)
        if fit:
            cross(x,y)
            if name:
                label(x,y-(7.5 if c else 5.9),r if not c else name,1.6)
        elif r.startswith('VR') or r == 'ENC1':
            rad = 5 if r.startswith('VR') else 8
            circle(x,y,rad,dark,'#96a6b2')
            circle(x,y,rad-.8,'#2e3a49','#536578')
            if rad == 5:
                add(f'<path stroke="{accent}" stroke-width=".65" d="M{x} {y-4.8}v3.2"/>')
            label(x,y-rad-1.8,name,1.7)
        elif name:
            label(x,y-(7.2 if c else 6.6),name,1.66)
            circle(x,y,2.1,dark if c else '#ee8565','#90969f')
    for r,x,y,w,h in windows:
        if fit:
            rect(x,y,w,h,'none',ink)
            label(x,y-2,r+'   '+str(w)+' × '+str(h),1.9)
            cross(x,y)
        elif r == 'J9':
            rect(x,y,w,h,'#091219','#8195a1',.65)
            label(x,y-8,'L     /     VOICE     /     R',1.68,accent)
            for k,color in enumerate((accent,'#fc9678')):
                pts = [(x-10+i/5,y-1+3*math.sin(i*.18+k)*math.cos(i*.068+k)) for i in range(101)]
                add('<polyline fill="none" stroke="'+color+'" stroke-width=".3" points="'+' '.join(f'{u:.3f},{v:.3f}' for u,v in pts)+'"/>')
            for i,h in enumerate([4,2,3,1,4,5,2,3]):
                rect(x-8.75+i*2.5,y+10-h/2,1.6,h,accent if i<4 else '#fc9678')
    x,y = HEX
    add(f'<g transform="translate({x} {y})">')
    points = f'0,-{HY} {HX},-13.42 {HX},13.42 0,{HY} -{HX},13.42 -{HX},-13.42'
    if fit:
        add(f'<polygon points="{points}" fill="none" stroke="{accent}" stroke-dasharray="1 .6"/>')
        label(0,-13,'HEX   /   ADHESIVE',2,accent)
        label(0,5,'Qwiic exit →',2,accent)
        add('<g stroke-dasharray=".55 .5">')
        rect(36.31-X0-x,117.985-Y0-y,10.16,10.03,'none',accent)
        add('</g>')
        label(36.31-X0-x,117.985-Y0-y,'J8',1.9,accent)
    else:
        add(f'<polygon points="{points}" stroke="#080d14" stroke-width=".55" stroke-linejoin="round" fill="#0e141c"/>')
        for j in range(-10,11):
            for i in range(-10,11):
                a,b = i*2.15,j*2.15
                if abs(a)/2+abs(b)*.866 < 21:
                    circle(a,b,.145,'#536578')
        label(0,1,'⌁',4,accent)
    add('</g>')
    if fit:
        add('</g>')
        for i,s in enumerate(['Rev A   /   1:1','Print at 100%, no scaling.','Panel 121.58 × 128.5 × 3 mm.','Solid: front machining.','Dashed: projection only.','','TFT  /  Adafruit 4313','JP1 at top; VIN at right.','Check glass and mounting holes.','Do not drill TFT holes in panel.','','TRILL  /  HEX REV C','Adhesive on panel surface.','Relief is for chip, plug and bend.','J8 socket opens upward.','','JACKS','Ø6.2 through; Ø12 × 1 deep','counterbore on FRONT only.','','Draft — check physical parts.']):
            label(138,23+i*5,s,2.9 if i in (0,6,11,16) else 2.48,accent if i in (0,6,11,16) else ink,'start')
        add(f'<path d="M138 139v4m0 -2h50m0 -2v4" stroke="{ink}" stroke-width=".35"/>')
        label(163,138,'50 mm',2.6)
    add('</g></svg>')
    name = 'panel-fit' if fit else 'panel-preview'
    (OUT/(name+'.svg')).write_text('\n'.join(lines)+'\n')
    if fit:
        subprocess.run(['rsvg-convert','-f','pdf','-o',OUT/'panel-fit.pdf',OUT/'panel-fit.svg'],check=True)


if __name__ == '__main__':
    board = p.LoadBoard(str(OUT / BOARD))
    fps = {f.GetReference():f for f in board.GetFootprints()}
    check(board, fps)
    holes,windows = geometry(fps)
    cuts(holes, windows)
    for fit in (True,False):
        draw(fps, holes, windows, fit)

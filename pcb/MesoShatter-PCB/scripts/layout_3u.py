"""Rebuild the 3U mechanical placement from the preserved pre-3U board.

Run with KiCad's bundled Python from the project directory. This deliberately
removes obsolete routing; it is a placement study, not a fabrication release.
"""
from pathlib import Path
import csv
import json
import math
import pcbnew as p

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'review/2026-12-13/pre-3U'
OUT = ROOT / 'review/2026-12-13/3U-layout'
OUT.mkdir(parents=True, exist_ok=True)
LIB = ROOT / 'libs/3dmodels'
LIB.mkdir(exist_ok=True)

def v(x, y):
    return p.VECTOR2I(p.FromMM(x), p.FromMM(y))

def mesh(points, faces, color):
    points = ', '.join('%.7g %.7g %.7g' % tuple(c/2.54 for c in xyz) for xyz in points)
    faces = ', '.join(', '.join(str(i) for i in f) + ', -1' for f in faces)
    return ('Shape { appearance Appearance { material Material { diffuseColor %s } } '
            'geometry IndexedFaceSet { coord Coordinate { point [ %s ] } '
            'coordIndex [ %s ] solid TRUE } }\n' % (color, points, faces))

def box(x, y, z, sx, sy, sz, color):
    points = [(x+dx*sx/2,y+dy*sy/2,z+dz*sz/2)
              for dz in (-1,1) for dx,dy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    return mesh(points,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),
                        (2,3,7,6),(3,0,4,7)],color)

def cylinder(x, y, z, radius, height, color):
    n=40
    points=[(x+radius*math.cos(i*2*math.pi/n),y+radius*math.sin(i*2*math.pi/n),z+dz*height/2)
            for dz in (-1,1) for i in range(n)]
    faces=[tuple(reversed(range(n))),tuple(range(n,n*2))]
    faces += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return mesh(points,faces,color)

def model_file(name, content):
    # KiCad interprets VRML dimensions in 0.1 inch units; mesh() converts mm.
    (LIB / name).write_text('#VRML V2.0 utf8\n# Simplified mechanical envelope, not a vendor model.\n'
                           + content)

metal = '0.68 0.70 0.73'
black = '0.035 0.04 0.045'
model_file('QingPu-jack-envelope.wrl',
           box(0, 0, 4.5, 9, 10.6, 9, black)
           + box(0, 0, 9.5, 7, 7, 1, black)
           + cylinder(0, 0, 12.25, 3, 4.5, metal)
           + cylinder(0, 0, 14.51, 1.75, .04, '0.005 0.005 0.005'))
model_file('Alpha-RD901F-envelope.wrl',
           box(0, 0, 5, 9.5, 12, 10, metal)
           + cylinder(0, 0, 12.5, 3.5, 5, metal)
           + cylinder(0, 0, 19, 3, 8, '0.48 0.50 0.52'))
seed = box(7.62, -24.13, 9.3, 18, 51, 1.6, '0.12 0.32 0.17')
for x in (0, 15.24):
    seed += box(x, -24.13, 4.25, 2.54, 50.8, 8.5, black)
    for n in range(20):
        seed += box(x, -n*2.54, 9.4, .65, .65, 2, '0.78 0.62 0.20')
seed += box(7.62, -23, 10.8, 10, 10, 1.4, black)
seed += box(7.62, -38, 10.8, 7, 10, 1.4, black)
seed += box(7.62, -.5, 11.6, 8, 6, 3, metal)
model_file('Daisy-Seed-socketed-envelope.wrl', seed)
model_file('Daisy-Seed-sockets.wrl',
           box(0,-24.13,4.25,2.54,50.8,8.5,black)
           + box(15.24,-24.13,4.25,2.54,50.8,8.5,black))
model_file('Pushbutton-envelope.wrl', box(0,0,1.8,6,6,3.6,black)
           + cylinder(0,0,8.55,1.75,9.9,'0.65 0.06 0.04'))
model_file('Toggle-envelope.wrl', box(0,0,4,8,5,8,metal)
           + cylinder(0,0,10,3,4,metal)
           + cylinder(0,0,15,1.2,6,metal))
power=box(0,0,1.25,12.7,5.1,2.5,black)
for x in (-5.08,-2.54,0,2.54,5.08):
    for y in (-1.27,1.27):
        power += box(x,y,5.55,.65,.65,6.1,metal)
model_file('Eurorack-power-envelope.wrl',power)

b = p.LoadBoard(str(BASE / 'MesoShatter.kicad_pcb'))
before = {f.GetReference(): {x.GetNumber(): x.GetNetname() for x in f.Pads() if x.GetNetname()}
          for f in b.GetFootprints()}
# Keep SWIG wrappers alive until the board is saved (KiCad 10 ownership).
removed_items = list(b.GetTracks()) + list(b.Zones()) + list(b.GetDrawings())
for item in removed_items:
    b.Remove(item)
fps = {f.GetReference(): f for f in b.GetFootprints()}
original_footprints = list(fps.values())
model_wrappers = []

def attach(f, name, ox=0, oy=0):
    f.Models().clear()
    m = p.FP_3DMODEL()
    model_wrappers.append(m)
    m.m_Filename = '${KIPRJMOD}/libs/3dmodels/' + name
    m.m_Offset.x = ox
    m.m_Offset.y = oy
    f.Models().push_back(m)

# Replace the unthreaded pots with the threaded 10 mm shoulder-height family.
pot_name = 'Potentiometer_Alpha_RD901F-40-00D_Single_Vertical'
pot_lib = '/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints/Potentiometer_THT.pretty'
for i in range(1,9):
    old = fps['VR%d' % i]
    new = p.FootprintLoad(pot_lib, pot_name)
    new.SetReference(old.GetReference())
    new.SetValue('RD901F-40-15F-B10K-00D')
    new.GetField(p.FIELD_T_DESCRIPTION).SetText('Threaded 10k linear pot, Alpha RD901F, 10 mm panel shoulder')
    new.SetPath(old.GetPath())
    new.SetUuid(old.m_Uuid)
    new.SetFPID(p.LIB_ID('Potentiometer_THT', pot_name))
    nets = {x.GetNumber(): x.GetNet() for x in old.Pads()}
    for pad in new.Pads():
        if pad.GetNumber() in nets:
            pad.SetNet(nets[pad.GetNumber()])
    b.Remove(old)
    b.Add(new)
    fps[new.GetReference()] = new
    # Library footprint has its shaft at (7.5,2.5); rotate terminals below it.
    new.SetOrientationDegrees(90)
    attach(new, 'Alpha-RD901F-envelope.wrl', 7.5, -2.5)

front = {}
for i in range(1,9):
    front['VR%d'%i] = (114+24*((i-1)%4), 36+20*((i-1)//4))
for i in range(1,5):
    front['J_CV_IN_%d'%i] = (114+24*(i-1),78)
front.update({
    'J_CV_OUT_1':(114,98), 'J_CV_OUT_2':(138,98),
    'J_AUDIO_IN_L1':(162,98), 'J_AUDIO_OUT_L1':(186,98),
    'J_GATE_IN_1':(114,118), 'J_GATE_IN_2':(138,118),
    'J_AUDIO_IN_R1':(162,118), 'J_AUDIO_OUT_R1':(186,118),
    'J_MIDI_IN1':(58,36), 'J_MIDI_THRU1':(58,58), 'J_MIDI_OUT1':(58,80),
    'LED1':(82,36), 'LED2':(82,58),
    'SW1':(82,80), 'SW2':(82,100), 'SW3':(58,118), 'SW4':(82,118)})
for ref,(x,y) in front.items():
    f = fps[ref]
    if ref.startswith('VR'):
        # At 90 degrees, shaft offset is (+2.5,-7.5).
        f.SetPosition(v(x-2.5,y+7.5))
    else:
        f.SetPosition(v(x,y))
    if ref=='LED1':
        f.SetPosition(v(x,y-3.2385))
    elif ref=='LED2':
        f.SetPosition(v(x,y-1.27))
    if ref.startswith('LED'):
        # Nominal elevated lead assembly; set actual lens tips flush to panel.
        led_models=list(f.Models())
        f.Models().clear()
        for m in led_models:
            m.m_Offset.z=2.2 if ref=='LED1' else 1.4
            model_wrappers.append(m)
            f.Models().push_back(m)
    if ref.startswith('J_'):
        attach(f, 'QingPu-jack-envelope.wrl')
    elif ref.startswith('SW'):
        attach(f, 'Pushbutton-envelope.wrl' if ref in ('SW1','SW2') else 'Toggle-envelope.wrl')
        if ref in ('SW1','SW2'):
            f.SetValue('TL1105KF250Q')

# All non-control components go behind the carrier, including the socketed Seed.
rear = set(fps) - set(front)
for ref in rear:
    f = fps[ref]
    if f.GetLayer() == p.F_Cu:
        f.Flip(f.GetPosition(), p.FLIP_DIRECTION_LEFT_RIGHT)

fixed = {'A1':(90.5,82), 'H1':(46,25), 'H2':(46,123),
         'H3':(202,25), 'H4':(202,123), 'FD1':(44,118),
         'FD2':(44,33), 'FD3':(202,116),
         'J7':(44,91), 'U7':(50.5,106), 'P1':(62,48),
         'QR1':(70,31), 'LOGO1':(71,69)}
fps['A1'].SetOrientationDegrees(0)
attach(fps['A1'], 'Daisy-Seed-sockets.wrl')
# Vendor Seed3 STEP: board at X=0..18, Y=0..51.15; row centres 1.43/16.67.
# Rotate to align the USB end with footprint pin 1, preserving all 40 pad nets.
seed_model=p.FP_3DMODEL()
seed_model.m_Filename='${KIPRJMOD}/libs/3dmodels/ES_Daisy_Seed3_Rev5.step'
seed_model.m_Rotation.z=180
seed_model.m_Offset.x=16.67
seed_model.m_Offset.y=1.43
seed_model.m_Offset.z=8.5
model_wrappers.append(seed_model)
fps['A1'].Models().push_back(seed_model)
attach(fps['P1'], 'Eurorack-power-envelope.wrl')
for ref,(x,y) in fixed.items():
    fps[ref].SetPosition(v(x,y))

def rect(f, margin=.4):
    r = f.GetBoundingBox(False,False)
    return (p.ToMM(r.GetX())-margin,p.ToMM(r.GetY())-margin,
            p.ToMM(r.GetRight())+margin,p.ToMM(r.GetBottom())+margin)

def overlap(a,c):
    return a[0]<c[2] and a[2]>c[0] and a[1]<c[3] and a[3]>c[1]

# Rear parts may lie beneath front housings, but never beneath their solder pads.
obstacles = []
for ref in front:
    for pad in fps[ref].Pads():
        r = pad.GetBoundingBox()
        obstacles.append((p.ToMM(r.GetX())-.6,p.ToMM(r.GetY())-.6,
                          p.ToMM(r.GetRight())+.6,p.ToMM(r.GetBottom())+.6))
for ref in fixed:
    obstacles.append(rect(fps[ref],.65))
# Full daughterboard/socket envelope, not only the footprint's pad extents.
obstacles.append((88,30,108.5,85))

moving = [fps[r] for r in rear if r not in fixed]
moving.sort(key=lambda f: (-(rect(f)[2]-rect(f)[0])*(rect(f)[3]-rect(f)[1]),f.GetReference()))
grid = [(x/2,y/2) for x in range(86,411) for y in range(46,251)]
for f in moving:
    old = f.GetPosition()
    tx = 43+(p.ToMM(old.x)-50)*1.12
    ty = 23+(p.ToMM(old.y)-26.5)*.78
    candidates = sorted(grid, key=lambda a:(a[0]-tx)**2+(a[1]-ty)**2)
    for x,y in candidates:
        f.SetPosition(v(x,y))
        r = rect(f)
        if r[0]<42 or r[2]>206 or r[1]<22 or r[3]>126:
            continue
        if any(overlap(r,o) for o in obstacles):
            continue
        obstacles.append(r)
        break
    else:
        raise RuntimeError('Could not place '+f.GetReference())

def line(a,c,layer=p.Edge_Cuts,width=.05):
    s = p.PCB_SHAPE()
    s.SetShape(p.SHAPE_T_SEGMENT)
    s.SetStart(v(*a));s.SetEnd(v(*c));s.SetLayer(layer);s.SetWidth(p.FromMM(width))
    b.Add(s)

for a,c in [((40,20),(208,20)),((208,20),(208,128)),
            ((208,128),(40,128)),((40,128),(40,20))]:
    line(a,c)

def text(label,x,y,size=1,layer=p.F_SilkS):
    t=p.PCB_TEXT(b);t.SetText(label);t.SetPosition(v(x,y))
    t.SetTextSize(v(size,size));t.SetTextThickness(p.FromMM(.15))
    t.SetLayer(layer)
    if layer==p.B_SilkS:t.SetMirrored(True)
    b.Add(t)

for f in fps.values():
    f.Value().SetVisible(False)
    f.Reference().SetTextSize(v(.8,.8))
    f.Reference().SetTextThickness(p.FromMM(.12))
    # Front controls get functional labels instead of dense ref-des text.
    if f.GetReference() in front:
        f.Reference().SetVisible(False)

text('MesoShatter',143,24,2.2)
for i in range(1,9):
    x,y=front['VR%d'%i];text('CTRL %d'%i,x,y-8,.95)
labels = {'J_CV_IN_1':'CV IN 1','J_CV_IN_2':'CV IN 2','J_CV_IN_3':'CV IN 3','J_CV_IN_4':'CV IN 4',
          'J_CV_OUT_1':'CV OUT 1','J_CV_OUT_2':'CV OUT 2','J_AUDIO_IN_L1':'AUDIO IN L',
          'J_AUDIO_OUT_L1':'AUDIO OUT L','J_AUDIO_IN_R1':'AUDIO IN R','J_AUDIO_OUT_R1':'AUDIO OUT R',
          'J_GATE_IN_1':'GATE IN 1','J_GATE_IN_2':'GATE IN 2',
          'J_MIDI_IN1':'MIDI IN','J_MIDI_THRU1':'MIDI THRU','J_MIDI_OUT1':'MIDI OUT',
          'LED1':'RGB','LED2':'STATUS','SW1':'BUTTON 1','SW2':'BUTTON 2','SW3':'SWITCH 3','SW4':'SWITCH 4'}
for ref,label in labels.items():
    x,y=front[ref];text(label,x,y-8,.8)
text('3U MECHANICAL DRAFT - ROUTING REQUIRED',146,124,.85,p.B_SilkS)
text('SEED - REAR SOCKETS',94,89,1,p.B_SilkS)
text('168 x 108 mm / 34 HP panel',144,23,1,p.B_SilkS)

after = {f.GetReference(): {x.GetNumber(): x.GetNetname() for x in f.Pads() if x.GetNetname()}
         for f in b.GetFootprints()}
assert before == after, 'Pad-to-net mapping changed'
assert len(list(b.GetTracks())) == 0 and len(list(b.Zones())) == 0
assert fps['A1'].GetLayer() == p.B_Cu
assert all(fps[r].GetLayer()==p.F_Cu for r in front)
assert all(fps[r].GetLayer()==p.B_Cu for r in rear)
p.SaveBoard(str(ROOT/'MesoShatter.kicad_pcb'), b)

with (OUT/'placement.csv').open('w') as fh:
    w=csv.writer(fh);w.writerow(['reference','value','side','x_mm','y_mm','angle_deg'])
    for ref,f in sorted(fps.items()):
        pos=f.GetPosition()
        w.writerow([ref,f.GetValue(),f.GetLayerName(),p.ToMM(pos.x),p.ToMM(pos.y),f.GetOrientationDegrees()])
(OUT/'front-control-centres.json').write_text(json.dumps(front,indent=2))
print('Placed %d footprints: %d front controls, %d rear components.'%(len(fps),len(front),len(rear)))
print('Board 168 x 108 mm. All connected pad nets preserved. Obsolete routing removed.')

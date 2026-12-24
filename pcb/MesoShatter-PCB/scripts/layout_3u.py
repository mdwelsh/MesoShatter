"""Rebuild the 3U mechanical placement from the preserved pre-3U board.

Run with KiCad's bundled Python from the project directory. This deliberately
removes obsolete routing; it is a placement study, not a fabrication release.
"""
from pathlib import Path
import csv
import json
import math
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import pcbnew as p
import oled
from geometry import (WIDTH, HEIGHT, LEFT, TOP, RIGHT, BOTTOM, COLUMN,
                      POT_ROW, JACK_ROW, UI_X)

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
power=box(0,0,1.25,12.7,5.1,2.5,black)
for x in (-5.08,-2.54,0,2.54,5.08):
    for y in (-1.27,1.27):
        power += box(x,y,5.55,.65,.65,6.1,metal)
model_file('Eurorack-power-envelope.wrl',power)
model_file('SH1106-envelope.wrl', oled.envelope(box, cylinder))
# PEC11R-4220F-S0024: board mounted, no nut bridging the 3.5 mm gap to panel.
model_file('PEC11R-envelope.wrl', box(0,0,3.25,12.5,13.4,6.5,metal)
           + cylinder(0,0,10,3.5,7,black) + cylinder(0,0,20,3,13,metal)
           + box(0,2.25,26.52,3.8,.45,.04,black))
local_lib = ROOT / 'libs/MesoShatter.pretty'
oled.write_footprint(local_lib)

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

# Drop the carrier USB and microSD circuits, artwork and unused Dev Kit controls.
# The Seed3's own programming port is part of A1, not J7.
for ref in ('H1','H2','H3','H4','FD1','FD2','FD3',
            'J7', 'U14', 'R1', 'R2', 'U7', 'R50', 'R51', 'R52', 'R53', 'R54',
            'QR1', 'LOGO1', 'SW2', 'SW3', 'SW4', 'LED1', 'R25', 'R40', 'R44',
            'LED2', 'R43', 'J_MIDI_IN1', 'J_MIDI_THRU1', 'J_MIDI_OUT1',
            'U11', 'D3', 'C1', 'C47', 'R3', 'R4', 'R6', 'R10', 'R29', 'R59'):
    b.Remove(fps.pop(ref))
    del before[ref]

# Import new parts, including pin metadata, sheet UUIDs and assembly options,
# directly from the live schematic instead of maintaining a second netlist.
kicad = Path('/Applications/KiCad/KiCad.app/Contents')
with tempfile.TemporaryDirectory() as tmp:
    xml = Path(tmp)/'panel.xml'
    subprocess.run([str(kicad/'MacOS/kicad-cli'), 'sch', 'export', 'netlist',
                    '--format', 'kicadxml', '-o', str(xml), str(ROOT/'MesoShatter.kicad_sch')], check=True)
    schematic = ET.parse(xml)
connections = {(node.get('ref'), node.get('pin')): (net.get('name'),node)
               for net in schematic.findall('nets/net') for node in net.findall('node')}

def connect(ref, pad):
    pin = pad.GetNumber()
    name,node = connections[ref,pin]
    if not b.FindNet(name):
        b.Add(p.NETINFO_ITEM(b,name))
    pad.SetNet(b.FindNet(name))
    pad.SetPinType(node.get('pintype',''))
    pad.SetPinFunction(node.get('pinfunction',''))
    before[ref][pin] = name

# Include explicit no-connects from the schematic so former carrier signals
# cannot survive on the Seed header when rebuilding from the original board.
for pad in fps['A1'].Pads():
    if pad.GetNumber():
        connect('A1', pad)
for pad in fps['SW1'].Pads():
    connect('SW1',pad)
for ref in ('J8','R81','R82','ENC1','R83','R84'):
    part = schematic.find(f'components/comp[@ref="{ref}"]')
    library,name = part.findtext('footprint').split(':')
    folder = ROOT/'libs'/(library+'.pretty')
    if not folder.exists():
        folder = kicad/'SharedSupport/footprints'/(library+'.pretty')
    f = p.FootprintLoad(str(folder),name)
    f.SetReference(ref)
    f.SetValue(part.findtext('value'))
    f.GetField(p.FIELD_T_DATASHEET).SetText(part.findtext('datasheet',''))
    f.SetFPID(p.LIB_ID(library,name))
    sheet = part.find('sheetpath')
    f.SetPath(p.KIID_PATH(sheet.get('tstamps')+part.findtext('tstamps')))
    f.SetSheetname(sheet.get('names'))
    f.SetSheetfile('Peripherals.kicad_sch')
    f.SetDNP(part.find('property[@name="dnp"]') is not None)
    b.Add(f)
    fps[ref] = f
    before[ref] = {}
    for pad in f.Pads():
        if pad.GetNumber():
            connect(ref,pad)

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

front = {'J8':(UI_X,31.5), 'ENC1':(UI_X,81), 'SW1':(UI_X,106)}
for i in range(8):
    front['VR%d'%(i+1)] = (COLUMN[i%4], POT_ROW[i//4])
jack_rows = [('J_CV_IN_1','J_CV_IN_2','J_CV_IN_3','J_CV_IN_4'),
             ('J_CV_OUT_1','J_CV_OUT_2','J_AUDIO_IN_L1','J_AUDIO_OUT_L1'),
             ('J_GATE_IN_1','J_GATE_IN_2','J_AUDIO_IN_R1','J_AUDIO_OUT_R1')]
for y,refs in zip(JACK_ROW,jack_rows):
    for x,ref in zip(COLUMN,refs):
        front[ref] = (x,y)
for ref,(x,y) in front.items():
    f = fps[ref]
    if ref.startswith('VR'):
        # At 90 degrees, shaft offset is (+2.5,-7.5).
        f.SetPosition(v(x-2.5,y+7.5))
    else:
        f.SetPosition(v(x,y))
    if ref.startswith('J_'):
        # Keep the barrel and ground-lug detail off exposed through holes.
        for g in f.GraphicalItems():
            if g.GetLayer()==p.F_SilkS and (g.GetShape()==p.SHAPE_T_CIRCLE or
                    min(g.GetStart().y,g.GetEnd().y)>=p.FromMM(y+4.49) and
                    max(g.GetStart().y,g.GetEnd().y)>p.FromMM(y+4.51)):
                g.SetLayer(p.F_Fab)
        attach(f, 'QingPu-jack-envelope.wrl')
    elif ref=='SW1':
        attach(f, 'Pushbutton-envelope.wrl')
        f.SetValue('TL1105KF250Q')

# All non-control components go behind the carrier, including the socketed Seed.
rear = set(fps) - set(front)
for ref in rear:
    f = fps[ref]
    if f.GetLayer() == p.F_Cu:
        f.Flip(f.GetPosition(), p.FLIP_DIRECTION_LEFT_RIGHT)

# Centre the rear Seed behind the first jack column. The two socket rows
# straddle the jack tails; the raised daughterboard clears the trimmed leads.
seed_x,seed_y = COLUMN[0]-7.62,121.5
fixed = {'A1':(seed_x,seed_y), 'P1':(54,48),
         'R81':(65.27,29.5), 'R82':(67.81,29.5),
         'R83':(77.38,88.48), 'R84':(77.38,85.94)}
for ref in ('R83','R84'):
    fps[ref].SetOrientationDegrees(180)
for ref in ('R81','R82'):
    fps[ref].SetOrientationDegrees(-90)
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
        margin = 1.6 if ref == 'J8' and not pad.GetNumber() else .6
        obstacles.append((p.ToMM(r.GetX())-margin,p.ToMM(r.GetY())-margin,
                          p.ToMM(r.GetRight())+margin,p.ToMM(r.GetBottom())+margin))
for ref in fixed:
    obstacles.append(rect(fps[ref],.65))
# Reserve the Seed body and USB approach for the rear placement pass.
# Only the three central jack tails are allowed under the socketed module.
seed_keepout = (seed_x-2.5,seed_y-51.5,seed_x+17.74,BOTTOM)
obstacles.append(seed_keepout)
# Allow the mating IDC plug and leave the negative-rail legend unobstructed.
power_keepout = (48.5,38.6,59.5,58.3)
obstacles.append(power_keepout)
for ref in front:
    for pad in fps[ref].Pads():
        box_pad = pad.GetBoundingBox()
        x,y = p.ToMM(box_pad.GetX()),p.ToMM(box_pad.GetY())
        u,w = p.ToMM(box_pad.GetRight()),p.ToMM(box_pad.GetBottom())
        if overlap((x,y,u,w),seed_keepout):
            assert ref in {row[0] for row in jack_rows}, ref
            assert x > seed_x+2 and u < seed_x+15.24-2, ref

moving = [fps[r] for r in rear if r not in fixed]
moving.sort(key=lambda f: (-(rect(f)[2]-rect(f)[0])*(rect(f)[3]-rect(f)[1]),f.GetReference()))
grid = [(x/2,y/2) for x in range(2*(LEFT+3),2*(RIGHT-3)+1) for y in range(46,251)]
for f in moving:
    old = f.GetPosition()
    tx = LEFT+3+(p.ToMM(old.x)-50)*(WIDTH-6)/145
    ty = 23+(p.ToMM(old.y)-26.5)*.78
    candidates = sorted(grid, key=lambda a:(a[0]-tx)**2+(a[1]-ty)**2)
    for x,y in candidates:
        f.SetPosition(v(x,y))
        r = rect(f)
        if r[0]<LEFT+2 or r[2]>RIGHT-2 or r[1]<TOP+2 or r[3]>BOTTOM-2:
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

corners = [(LEFT,TOP),(RIGHT,TOP),(RIGHT,BOTTOM),(LEFT,BOTTOM)]
for a,c in zip(corners,corners[1:]+corners[:1]):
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

text('MesoShatter',114,24,2.2)
for i in range(1,9):
    x,y=front['VR%d'%i];text('CTRL %d'%i,x,y-8,.95)
labels = {'J_CV_IN_1':'CV IN 1','J_CV_IN_2':'CV IN 2','J_CV_IN_3':'CV IN 3','J_CV_IN_4':'CV IN 4',
          'J_CV_OUT_1':'CV OUT 1','J_CV_OUT_2':'CV OUT 2','J_AUDIO_IN_L1':'AUDIO IN L',
          'J_AUDIO_OUT_L1':'AUDIO OUT L','J_AUDIO_IN_R1':'AUDIO IN R','J_AUDIO_OUT_R1':'AUDIO OUT R',
          'J_GATE_IN_1':'GATE IN 1','J_GATE_IN_2':'GATE IN 2',
          'SW1':'FUNCTION'}
for ref,label in labels.items():
    x,y=front[ref];text(label,x,y-8,.8)
text('ENC / PUSH',UI_X,70,.8)
text('J8  SH1106  I2C',UI_X,26,.9)
text('SEED - REAR SOCKETS',COLUMN[0],65,.9,p.B_SilkS)

# Keep the denser rear legend off component bodies and exposed terminals.
# Use fabrication-only designators where no nearby silk space remains.
def bounds(item):
    r = item.GetBoundingBox()
    return tuple(p.ToMM(i) for i in (r.GetX(),r.GetY(),r.GetRight(),r.GetBottom()))

occupied = [rect(fps[r],.08) for r in rear] + [power_keepout]
occupied += [bounds(pad) for r in front for pad in fps[r].Pads()]
occupied += [bounds(item) for item in b.GetDrawings() if item.GetLayer()==p.B_SilkS]
for ref in sorted(rear, key=lambda r:(r.startswith(('R','C')),r)):
    f = fps[ref]
    t = f.Reference()
    if not t.IsVisible() or t.GetLayer()!=p.B_SilkS:
        continue
    x1,y1,x2,y2 = rect(f,.2)
    x,y = (x1+x2)/2,(y1+y2)/2
    original = t.GetPosition()
    angle = t.GetTextAngle()
    for deg in (0,90):
        t.SetTextAngle(p.EDA_ANGLE(deg,p.DEGREES_T))
        a,c,d,e = bounds(t)
        dx,dy = (d-a)/2,(e-c)/2
        positions = [(x,y1-dy),(x,y2+dy),(x1-dx,y),(x2+dx,y)]
        for px,py in positions:
            t.SetPosition(v(px,py))
            r = bounds(t)
            if r[0]>LEFT+.3 and r[1]>TOP+.3 and r[2]<RIGHT-.3 and r[3]<BOTTOM-.3 and not any(overlap(r,o) for o in occupied):
                occupied.append(r)
                break
        else:
            continue
        break
    else:
        t.SetLayer(p.B_Fab)
        t.SetPosition(original)
        t.SetTextAngle(angle)

after = {f.GetReference(): {x.GetNumber(): x.GetNetname() for x in f.Pads() if x.GetNetname()}
         for f in b.GetFootprints()}
assert before == after, 'Unexpected pad-to-net mapping change'
assert len(list(b.GetTracks())) == 0 and len(list(b.Zones())) == 0

# Front controls. Display power and return run together through
# the Seed pin-row gaps. Recheck these waypoints if the placement changes.
def pad_at(ref, number):
    pt = fps[ref].FindPadByNumber(str(number)).GetPosition()
    return (p.ToMM(pt.x), p.ToMM(pt.y))

def route(net, points, layer=p.F_Cu, width=.2):
    for a,c in zip(points,points[1:]):
        t = p.PCB_TRACK(b)
        t.SetStart(v(*a)); t.SetEnd(v(*c)); t.SetLayer(layer)
        t.SetWidth(p.FromMM(width)); t.SetNet(b.FindNet(net))
        b.Add(t)

route('OLED_SCL',[pad_at('J8',3),(65.27,43),(74,51.73),(74,85.18),pad_at('A1',12)])
route('OLED_SDA',[pad_at('J8',4),(67.81,43),(75,50.19),(75,83.64),pad_at('A1',13)])
route('+3.3V',[pad_at('J8',2),(62.73,47),(73,57.27),(73,102.07),
               (81,110.07),(85,110.07),(86.27,108.8),(91.8,108.8),
               (95.6,112.6),(95.6,114.4),pad_at('A1',38)],width=.3)
route('GND',[pad_at('J8',1),(60.19,55),(66.5,61.31),pad_at('ENC1','S2'),
             (70.6,78.1),(70.6,81),(70.6,102.21),(81,112.61),(85.5,112.61),
             (88.01,110.1),(91.5,110.1),(94,112.6),(94,117.88),pad_at('A1',40)],width=.3)
for pin,ref,net in [(3,'R81','OLED_SCL'),(4,'R82','OLED_SDA')]:
    assert pad_at(ref,1)[1] < pad_at(ref,2)[1]
    route(net, [pad_at('J8',pin), pad_at(ref,2)], p.B_Cu)
route('+3.3V', [pad_at('J8',2), (62.73, pad_at('R81',1)[1]+2.54),
                pad_at('R81',1), pad_at('R82',1)], p.B_Cu)
route('ENC_A',[pad_at('A1',14),pad_at('R83',1)],p.B_Cu)
route('ENC_B',[pad_at('A1',15),pad_at('R84',1)],p.B_Cu)

# Encoder phases and two direct, active-low switch inputs.
route(before['ENC1']['A'],[pad_at('ENC1','A'),(61.5,90),(63,91.5),
                           (73.535,91.5),pad_at('R83',2)],p.B_Cu)
route(before['ENC1']['B'],[pad_at('ENC1','B'),(69.06,85.94),pad_at('R84',2)],p.B_Cu)
transition = (54.65,84.1)
route('ENC_PUSH',[pad_at('ENC1','S1'),(58,74),(54.65,77.35),transition])
via = p.PCB_VIA(b)
via.SetPosition(v(*transition)); via.SetWidth(p.FromMM(.7)); via.SetDrill(p.FromMM(.3))
via.SetLayerPair(p.F_Cu,p.B_Cu); via.SetNet(b.FindNet('ENC_PUSH')); b.Add(via)
route('ENC_PUSH',[transition,(70.05,99.5),(74.27,103.72),pad_at('A1',8)],p.B_Cu)
route('FUNCTION',[pad_at('SW1',1),pad_at('SW1',2),(69.5,105.9882),
                  (69.5,108.62),pad_at('A1',1)])
route('GND',[(57.4,81),(61.5,81),(64,83.5),pad_at('ENC1','C')])
route('GND',[(70.6,81),(64,87.6),pad_at('ENC1','C')])
route('GND',[pad_at('ENC1','C'),(64,92.2),(58,98.2),(58,105.5118),
             pad_at('SW1',3),pad_at('SW1',4)])
assert fps['A1'].GetLayer() == p.B_Cu
assert all(fps[r].GetLayer()==p.F_Cu for r in front)
assert all(fps[r].GetLayer()==p.B_Cu for r in rear)
# Do not overwrite the active project's settings with the pre-3U net classes.
if not p.SaveBoard(str(ROOT/'MesoShatter.kicad_pcb'), b, True):  # aSkipSettings
    raise RuntimeError('Failed to save the compact board')

with (OUT/'placement.csv').open('w') as fh:
    w=csv.writer(fh,lineterminator='\n');w.writerow(['reference','value','side','x_mm','y_mm','angle_deg','dnp'])
    for ref,f in sorted(fps.items()):
        pos=f.GetPosition()
        w.writerow([ref,f.GetValue(),f.GetLayerName(),p.ToMM(pos.x),p.ToMM(pos.y),f.GetOrientationDegrees(),f.IsDNP()])
(OUT/'front-control-centres.json').write_text(json.dumps(front,indent=2))
print('Placed %d footprints: %d front controls, %d rear components.'%(len(fps),len(front),len(rear)))
print(f'Board {WIDTH} x {HEIGHT} mm. Only the display and navigation section are routed.')

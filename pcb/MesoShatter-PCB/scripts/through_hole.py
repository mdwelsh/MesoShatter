"""Derive the 22 HP through-hole prototype from the compact 3U SMD project.

Run with KiCad 10's Python. This overwrites through-hole/, never the source
project. Do not regenerate over manual placement or routing work.
"""
from pathlib import Path
import csv
import json
import argparse
import carrier_routes
from html import escape
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import pcbnew as p

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'through-hole'
OUT.mkdir(exist_ok=True)
KICAD = Path('/Applications/KiCad/KiCad.app/Contents')
LIB = KICAD / 'SharedSupport'
CLI = KICAD / 'MacOS/kicad-cli'
PROJECT = 'MesoShatter'
BOARD = PROJECT + '.kicad_pcb'
SCH = PROJECT + '.kicad_sch'

# Substitutions are mechanical candidates, not a released sourcing list.
AXIAL = 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal'
TO92 = 'Package_TO_SOT_THT:TO-92_Inline_Wide'
TYPES = {
    'R': (AXIAL, None),
    'C': ('Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm', None),
    'FB': ('Inductor_THT:L_Axial_L6.6mm_D2.7mm_P10.16mm_Horizontal_Vishay_IM-2', 'Ferrite bead'),
    'D': ('Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal', '1N5819'),
    'Q': (TO92, '2N3904'),
    'U3': (TO92, 'LM4040DIZ-10.0'),
    'U2': ('Package_DIP:DIP-14_W7.62mm_Socket', 'MCP6004-I/P'),
    'U12': ('Package_DIP:DIP-16_W7.62mm_Socket', 'CD4051BE'),
    'U': ('Package_DIP:DIP-8_W7.62mm_Socket', 'TL072CP'),
}
for ref in ('C39','C44','C46','C49'):
    TYPES[ref] = ('Capacitor_THT:CP_Radial_D6.3mm_P2.50mm', None)
for ref in ('C50','C51'):
    TYPES[ref] = ('Capacitor_THT:C_Rect_L7.2mm_W3.5mm_P5.00mm', None)

# Old -> new pin numbers. TO-92 2N3904 is E/B/C. LM4040-N LP has an unused
# lead 1 (absent from the library symbol), cathode 2 and anode 3.
PIN = {'Q1': {'1':'2','2':'1'}, 'Q2': {'1':'2','2':'1'},
       'U3': {'1':'2','2':'3','3':None}}
SYMBOLS = {
    'Transistor_BJT:MMBT3904': 'Transistor_BJT:2N3904',
    'Diode:1N4148WS': 'Diode:1N5819',
    'Reference_Voltage:LM4040DBZ-10': 'Reference_Voltage:LM4040LP-10',
}

def library_symbol(lib_id):
    # KiCad caches flattened versions of derived library symbols in sheets.
    lib, name = lib_id.split(':')
    source = (LIB/'symbols'/(lib+'.kicad_sym')).read_text()
    props = {}
    base = name
    while True:
        block = re.search(r'^\t\(symbol "'+re.escape(base)+r'"\n.*?^\t\)\n',source,re.M|re.S)[0]
        for prop in re.finditer(r'^\t\t\(property "([^"]+)" .*?^\t\t\)\n',block,re.M|re.S):
            props.setdefault(prop[1],prop[0])
        parent = re.search(r'\(extends "([^"]+)"',block)
        if not parent:
            break
        base = parent[1]
    head = block[:block.index('\t\t(property')].replace('"'+base+'"','"'+lib_id+'"')
    body = block[block.index('\t\t(symbol '):].replace('"'+base+'_','"'+name+'_')
    flat = head+''.join(props.values())+body
    return re.sub('^','\t',flat.rstrip(),flags=re.M)+'\n'


def netlist(folder):
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp)/'board.xml'
        subprocess.run([CLI,'sch','export','netlist','--format','kicadxml','-o',xml,folder/SCH],check=True)
        return ET.parse(xml)


def nodes(xml):
    return {(pin.get('ref'),pin.get('pin')):(net.get('name'),pin)
            for net in xml.findall('nets/net') for pin in net.findall('node')}


def sheets(parts):
    for file in (PROJECT+'.kicad_pro',SCH,'fp-lib-table','sym-lib-table'):
        data = (ROOT/file).read_text().replace('${KIPRJMOD}/libs/', '${KIPRJMOD}/../libs/')
        (OUT/file).write_text(data)
    for name in ('Daisy','Power','Peripherals'):
        path = name+'.kicad_sch'
        data = (ROOT/path).read_text()
        for old,new in SYMBOLS.items():
            if '(lib_id "'+old+'")' not in data:
                continue
            cache = library_symbol(new)
            data,n = re.subn(r'^\t\t\(symbol "'+re.escape(old)+r'"\n.*?^\t\t\)\n',lambda _:cache,data,flags=re.M|re.S)
            assert n == 1
        def update(m):
            text = m[0]
            ref = re.search(r'\(property "Reference" "([^"]+)"',text)[1]
            if ref=='P1':
                return text.replace('PartsFromEagle:EURO_PWR_HEADER_LOCK','MesoShatter:EURO_PWR_HEADER_2x05')
            if ref not in parts:
                return text
            fp,value = parts[ref]
            fields = {'Footprint':fp,'Value':value}
            old = re.search(r'\(lib_id "([^"]+)"',text)[1]
            if old in SYMBOLS:
                new = SYMBOLS[old]
                text = text.replace('"'+old+'"','"'+new+'"')
                for key in ('Description','Datasheet'):
                    fields[key] = re.search(r'\(property "'+key+r'" "([^"]*)"',library_symbol(new))[1]
            if ref in PIN:
                def number(m):
                    new = PIN[ref].get(m[1],m[1])
                    return m[0].replace('"'+m[1]+'"','"'+new+'"') if new else ''
                text = re.sub(r'^\t\t\(pin "(\d+)".*?^\t\t\)\n',number,text,flags=re.M|re.S)
                text = text.replace('1=B 2=E 3=C','1=E 2=B 3=C')
            for key,val in fields.items():
                text,n = re.subn(r'\(property "'+key+r'" "[^"]*"','(property "'+key+'" "'+val+'"',text)
                assert n == 1, (ref,key)
            return text
        data = re.sub(r'^\t\(symbol\b.*?^\t\)\n',update,data,flags=re.M|re.S)
        (OUT/path).write_text(data)
    new = netlist(OUT)
    # Compare every signal, not just parity between two newly generated files.
    expected = {}
    for (ref,pin),(net,_) in nodes(netlist(ROOT)).items():
        pin = PIN.get(ref,{}).get(pin,pin)
        if pin is not None:
            expected[ref,pin] = net
    actual = {key:net for key,(net,_) in nodes(new).items()}
    assert expected == actual, (expected.items() ^ actual.items())
    print('Matched',len(actual),'schematic pin connections to source by function.')
    return new


def mm(v):
    return (p.ToMM(v.x),p.ToMM(v.y))


def point(x,y):
    return p.VECTOR2I(round(x*1000000),round(y*1000000))


def convert():
    board = p.LoadBoard(str(ROOT/BOARD))
    fps = {f.GetReference():f for f in board.GetFootprints()}
    parts = {}
    for ref,f in fps.items():
        if ref.startswith('FD') or not any(pad.GetAttribute()==p.PAD_ATTRIB_SMD for pad in f.Pads()):
            continue
        key = ref if ref in TYPES else ref.rstrip('0123456789')
        fp,val = TYPES[key]
        parts[ref] = (fp,val or f.GetValue())
    assert len(parts)==79
    xml = sheets(parts)
    # Keep P1 polarity and centre, but remove the inherited alternating press-fit
    # offset and allow ordinary 0.64 mm square posts in 1.1 mm finished holes.
    header = fps['P1']
    header.SetFPID(p.LIB_ID('MesoShatter','EURO_PWR_HEADER_2x05'))
    for pad in header.Pads():
        x,y = mm(pad.GetPosition())
        pad.SetPosition(point(54 + (1.27 if x>54 else -1.27),y))
        pad.SetDrillSize(point(1.1,1.1))
    header.SetLibDescription('Eurorack Modular Synth 5 x 2 power header, straight 2.54 mm grid, unshrouded 0.64 mm square pins')
    board.GetTitleBlock().SetRevision('THT-A')
    nets = nodes(xml)
    removed = []
    for ref,(fp,value) in sorted(parts.items()):
        old = fps[ref]
        lib,name = fp.split(':')
        f = p.FootprintLoad(str(LIB/'footprints'/(lib+'.pretty')),name)
        assert f, fp
        f.SetFPID(p.LIB_ID(lib,name))
        f.SetReference(ref)
        f.SetValue(value)
        f.SetUuid(old.m_Uuid)
        f.SetPath(old.GetPath())
        f.SetSheetname(old.GetSheetname())
        f.SetSheetfile(old.GetSheetfile())
        f.SetDNP(old.IsDNP())
        part = xml.find(f'components/comp[@ref="{ref}"]')
        assert part.findtext('footprint')==fp and part.findtext('value')==value
        for field in part.findall('fields/field'):
            key = field.get('name')
            if key in ('Description','Datasheet','Sim.Device','Sim.Pins'):
                f.SetField(key,field.text or '')
                f.GetField(key).SetVisible(False)
        removed.append(old)
        board.Remove(old)
        board.Add(f)
        f.Flip(f.GetPosition(),p.FLIP_DIRECTION_LEFT_RIGHT)
        f.Value().SetVisible(False)
        for pad in f.Pads():
            pin = pad.GetNumber()
            if (ref,pin)==('U3','1'):
                assert not pad.GetNetname()
                continue
            net,node = nets[ref,pin]
            assert board.FindNet(net),net
            pad.SetNet(board.FindNet(net))
            pad.SetPinType(node.get('pintype',''))
            pad.SetPinFunction(node.get('pinfunction',''))
        fps[ref] = f
    for f in fps.values():
        models = f.Models()
        for i in range(len(models)):
            model = models[i]
            model.m_Filename = model.m_Filename.replace('${KIPRJMOD}/libs/', '${KIPRJMOD}/../libs/')
            models[i] = model
    return board,fps,parts,removed


def place(f,x,y,angle):
    # Coordinates describe the centre of the pin pattern, viewed from front.
    f.SetOrientationDegrees(angle)
    pos = [mm(pad.GetPosition()) for pad in f.Pads()]
    cx,cy = [(min(axis)+max(axis))/2 for axis in zip(*pos)]
    f.Move(point(x-cx,y-cy))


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


def check_fit(fps,parts):
    # Axial bodies are represented by their actual library courtyards. A front
    # component soldered last needs rear-side space around its exposed pads.
    bodies = list(front_bodies(fps))
    obstacles = [SEED,POWER]
    for ref,f in fps.items():
        if ref in parts:
            continue
        if f.GetLayer()==p.B_Cu:
            obstacles.append(bounds(f))
        else:
            for pad in f.Pads():
                x,y,u,v = bounds(pad)
                extra = 1.65 if ref=='J8' and not pad.GetNumber() else .55
                obstacles.append((x-extra,y-extra,u+extra,v+extra))
    leads = 0
    for ref in parts:
        f = fps[ref]
        box = bounds(f)
        assert f.GetLayer()==p.B_Cu and box[0]>40 and box[1]>20 and box[2]<148 and box[3]<128,ref
        assert not any(overlap(box,o,.04) for o in obstacles),ref
        obstacles.append(box)
        for pad in f.Pads():
            assert pad.GetAttribute()==p.PAD_ATTRIB_PTH,ref
            assert not any(overlap(bounds(pad),o,.25) for o in bodies),ref
            leads += 1
    assert leads == 205
    print('Checked',leads,'through-hole leads, front bodies, solder access and rear keepouts.')


def silk(board,fps,parts):
    # Avoid the new plated holes on the original component side.
    for t in board.GetDrawings():
        if t.GetLayer()!=p.F_SilkS:
            continue
        name = t.GetText()
        x,y = mm(t.GetPosition())
        if name=='MesoShatter':
            t.SetTextSize(point(1.28,1.28))
            y = 24.75
        elif name.startswith('CTRL'):
            if y<30:
                y = 27.1
                if name in ('CTRL 2','CTRL 4'):
                    t.SetTextSize(point(.8,.8))
                    y = 28.5 if name=='CTRL 2' else 27.7
                    x += .8
            else:
                y = 45.75
                if name=='CTRL 5':
                    x -= .75
        elif name.startswith('CV IN'):
            t.SetText(name.replace('CV IN','CV'))
        elif name=='FUNCTION':
            y = 111.9
        elif name=='ENC / PUSH':
            y = 71.25
        elif name.startswith('J8 '):
            y = 25.5
        t.SetPosition(point(x,y))
        assert not any(overlap(bounds(t),bounds(pad),.1) for r in parts for pad in fps[r].Pads()),name
    # Prefer labels readable after population; place a reference inside the
    # component outline when necessary. The separate map is always readable.
    occupied = [bounds(f) for f in fps.values() if f.GetLayer()==p.B_Cu]
    occupied += [bounds(pad) for f in fps.values() if f.GetLayer()==p.F_Cu for pad in f.Pads()]
    occupied += [bounds(t) for f in fps.values() if f.GetLayer()==p.F_Cu
                 for t in f.GraphicalItems() if t.GetLayer()==p.B_SilkS]
    occupied += [bounds(t) for t in board.GetDrawings() if t.GetLayer()==p.B_SilkS]
    occupied += [bounds(f.Reference()) for r,f in fps.items() if r not in parts and f.Reference().IsVisible()]
    occupied.extend([SEED,POWER])
    for ref in sorted(parts,key=lambda r:(r.startswith('R'),r)):
        f = fps[ref]
        t = f.Reference()
        t.SetVisible(True)
        t.SetTextSize(point(.8,.8))
        t.SetTextThickness(p.FromMM(.12))
        x1,y1,x2,y2 = bounds(f)
        x,y = (x1+x2)/2,(y1+y2)/2
        placed = False
        for angle in (0,90):
            t.SetTextAngle(p.EDA_ANGLE(angle,p.DEGREES_T))
            a,c,d,e = bounds(t)
            dx,dy = (d-a)/2+.1,(e-c)/2+.1
            for px,py in [(x,y1-dy),(x,y2+dy),(x1-dx,y),(x2+dx,y)]:
                t.SetPosition(point(px,py))
                box = bounds(t)
                if box[0]<40.35 or box[1]<20.35 or box[2]>147.65 or box[3]>127.65:
                    continue
                if not any(overlap(box,o,.05) for o in occupied):
                    occupied.append(box)
                    placed = True
                    break
            if placed:
                break
        if not placed:
            t.SetTextAngle(p.EDA_ANGLE(0 if x2-x1>y2-y1 else 90,p.DEGREES_T))
            t.SetPosition(point(x,y))
            if any(overlap(bounds(t),bounds(pad),.05) for pad in f.Pads()):
                t.SetLayer(p.B_Fab)


def assembly(fps,parts):
    # Mirror the board, not the text. Output coordinates are millimetres from
    # the upper left of the bare PCB as seen from the soldering bench (rear).
    art = ['<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="144mm" viewBox="0 0 200 144">',
           '<rect width="200" height="144" fill="#f3f6f7"/>',
           '<g font-family="Helvetica,Arial,sans-serif" fill="#173443">',
           '<text x="7" y="9" font-size="5" font-weight="bold">MesoShatter · 22 HP / rear assembly</text>',
           '<text x="7" y="15" font-size="2.9">Viewed from the rear · Seed USB at bottom · pin 1 in gold · THT prototype A</text>',
           '<g transform="translate(7 20)"><rect width="108" height="108" rx=".8" fill="#153d39"/>']
    groups = {}
    with (OUT/'assembly.csv').open('w') as file:
        writer = csv.writer(file,lineterminator='\n')
        writer.writerow(['ref','value','populate','footprint','pin1_from_rear_left_mm','pin1_from_top_mm','pin1_net'])
        for ref,f in sorted(fps.items(),key=lambda item:(item[0] in parts or item[0] in ('P1','A1'),item[0])):
            if ref in parts:
                fp,val = parts[ref]
                pad = f.FindPadByNumber('1')
                px,py = mm(pad.GetPosition())
                writer.writerow([ref,val,'DNP' if f.IsDNP() else 'yes',fp,round(148-px,3),round(py-20,3),pad.GetNetname()])
                groups.setdefault((ref.rstrip('0123456789'),val),[]).append(ref)
            if ref not in parts and ref not in ('A1','P1'):
                for pad in f.Pads():
                    x,y = mm(pad.GetPosition())
                    art.append(f'<circle cx="{148-x}" cy="{y-20}" r=".68" fill="#84aaa2"/>')
                continue
            a,t,c,d = bounds(f)
            w,h = c-a-.22,d-t-.22
            x,y = 148-(a+c)/2,(t+d)/2-20
            fill = {'R':'#f2e2b9','C':'#b8def7','U':'#cdcafa'}.get(ref[0],'#ffc7ac')
            if f.IsDNP():
                fill = '#bac3c6'
            if ref=='A1':
                fill = '#8dbbaa'
            art.append(f'<rect x="{x-w/2}" y="{y-h/2}" width="{w}" height="{h}" rx=".6" fill="{fill}"/>')
            angle = -90 if h>w else 0
            if ref in ('C39','C44','C46','C49','Q1','Q2','U3'):
                angle = -90 if abs(f.GetOrientationDegrees())==90 else 0
            # Offset these labels from the close-spaced rows of leads.
            offset = -1.0 if ref in ('C39','C44','C46','C49') else .65
            if ref in ('Q1','Q2','U3'):
                offset = 1.85 if ref!='U3' else -1.0
            art.append(f'<text text-anchor="middle" font-weight="bold" font-size="1.85" transform="translate({x} {y}) rotate({angle})" y="{offset}">{ref}</text>')
            for pad in f.Pads():
                px,py = mm(pad.GetPosition())
                first = pad.GetNumber()=='1'
                colour = '#ffc23b' if first else '#33575b'
                if ref=='P1':
                    if pad.GetNumber().startswith('NEG'):
                        art.append(f'<circle cx="{148-px}" cy="{py-20}" r=".65" fill="#c23535"/>')
                    continue
                art.append(f'<circle cx="{148-px}" cy="{py-20}" r=".48" fill="{colour}" stroke="#183944" stroke-width=".13"/>')
    art.append('</g><g font-size="2.45">')
    y = 22
    for (prefix,value),refs in sorted(groups.items()):
        refs.sort(key=lambda ref:int(ref[len(prefix):]))
        label = value.replace('Ferrite bead','Ferrite')
        if refs==['R81','R82']:
            label += ' DNP'
        art.append(f'<text x="119" y="{y}" font-weight="bold">{escape(label)}</text>')
        for n in range(0,len(refs),8):
            art.append(f'<text x="144" y="{y}">{"  ".join(refs[n:n+8])}</text>')
            y += 3.6
    assert y<134
    art.extend(['</g>','<text x="7" y="135" font-size="2.65">D1/D2 band = 1. Electrolytic + = 1. Q1/Q2: E B C. U3: 1 floating, 2 K, 3 A. P1 red stripe toward bottom.</text>',
                '<text x="7" y="140" font-size="2.65">Solder rear parts first. Trim leads before fitting controls. Insert chips and Seed last. Check the physical stack before ordering.</text>',
                '</g></svg>'])
    (OUT/'rear-assembly.svg').write_text('\n'.join(art)+'\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--overwrite', action='store_true',help='replace the routed THT project, including any manual edits')
    args = parser.parse_args()
    if (OUT/BOARD).exists() and not args.overwrite:
        parser.error('Use --overwrite only after preserving any manual KiCad changes.')
    board,fps,parts,removed = convert()
    carrier_routes.rules(OUT/(PROJECT+'.kicad_pro'))
    with (ROOT/'scripts/through_hole_positions.csv').open() as file:
        rows = list(csv.reader(file))[1:]
    assert len(rows)==len(parts) and {r[0] for r in rows}==set(parts)
    for ref,x,y,a in rows:
        place(fps[ref],float(x),float(y),int(a))
    check_fit(fps,parts)
    carrier_routes.route(board,removed)
    silk(board,fps,parts)
    assembly(fps,parts)
    if not p.SaveBoard(str(OUT/BOARD),board,True):
        raise RuntimeError('Could not save variant')
    carrier_routes.stackup(OUT/BOARD)
    for kind,cmd,design,extra in [('pcb','drc',BOARD,['--schematic-parity','--all-track-errors','--refill-zones','--save-board']),('sch','erc',SCH,[])]:
        report = OUT/(cmd+'.json')
        subprocess.run([CLI,kind,cmd,*extra,'--format','json','-o',report,OUT/design],check=True)
        data = json.loads(report.read_text())
        issues = [v for sheet in data.get('sheets',[data]) for v in sheet['violations']]
        if issues or data.get('schematic_parity') or data.get('unconnected_items'):
            raise RuntimeError(f'Check failed: {report}')
    carrier_routes.verify(p.LoadBoard(str(OUT/BOARD)))

if __name__=='__main__':
    main()

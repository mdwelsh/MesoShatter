"""Export and cross-check THT-A (default) or HEX-A (--hex) with KiCad CLI 10, gerbonara 1.5, shapely 2.2.

Run with normal Python, not KiCad's. Refuse to package stale/failed checks.
This tests KiCad's specific X2, all-positive copper plots, not arbitrary Gerbers.
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile

import gerbonara as gn
from gerbonara import graphic_primitives as gp
import shapely as sh

BASE = Path(__file__).resolve().parents[1]
K = os.getenv('KICAD_CLI') or shutil.which('kicad-cli') or '/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli'
PCB = 'MesoShatter.kicad_pcb'
SCH = 'MesoShatter.kicad_sch'
LAYERS = 'F.Cu,In1.Cu,In2.Cu,B.Cu,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts'


def geometry(primitive):
    assert primitive.polarity_dark
    if isinstance(primitive,gp.Circle):
        return sh.Point(primitive.x,primitive.y).buffer(primitive.r)
    if isinstance(primitive,gp.Line):
        return sh.LineString([(primitive.x1,primitive.y1),(primitive.x2,primitive.y2)]).buffer(primitive.width/2)
    if isinstance(primitive,gp.Rectangle):
        return geometry(primitive.to_arc_poly())
    assert isinstance(primitive,gp.ArcPoly) and not any(primitive.arc_centers),primitive
    # KiCad represents holes in pours as zero-width cuts in the boundary.
    return sh.Polygon(primitive.outline).buffer(0)


def position(obj):
    # Metric Excellon drill positions are rounded to 1 µm. Only round the
    # lookup keys; test the original plotted geometry with the actual drills.
    if hasattr(obj,'x'):
        return round(obj.x,3),round(obj.y,3)
    return round((obj.x1+obj.x2)/2,3),round((obj.y1+obj.y2)/2,3)


def inspect(fab,xml,hex_a):
    left = 30 if hex_a else 40
    mount_x, mount_y, hole_d = ((38.99,72.01),(-26.26,-56.74),2.7) if hex_a else ((48.8,79.2),(-34,-62.5),3.2)
    plots = {file.suffix:gn.GerberFile.open(file) for file in fab.glob('*.g*') if file.suffix!='.gbrjob'}
    assert set(plots)=={'.gtl','.g1','.g2','.gbl','.gto','.gbo','.gts','.gbs','.gm1'}
    profile = sh.polygonize([sh.LineString([(o.x1,o.y1),(o.x2,o.y2)]) for o in plots['.gm1'].objects])
    assert len(plots['.gm1'].objects)==4 and sh.equals(profile,sh.box(left,-128,148,-20))
    plated = gn.ExcellonFile.open(fab/'MesoShatter-PTH.drl').objects
    unplated = gn.ExcellonFile.open(fab/'MesoShatter-NPTH.drl').objects
    assert len(plated)==(442 if hex_a else 401) and len(unplated)==4
    assert {position(o) for o in unplated}=={(x,y) for x in mount_x for y in mount_y}
    assert all(o.aperture.diameter==hole_d for o in unplated)
    slots = collections.Counter((o.aperture.diameter,round(abs(o.y1-o.y2)+o.aperture.diameter,2))
                                for o in plated if hasattr(o,'x1'))
    assert slots=={(1.2 if hex_a else 1.1,1.8):16,(1.9,2.7):2}
    if hex_a:
        # P0915N tabs flank each fixed shaft axis by 4.75 mm.
        tabs = {position(o) for o in plated if hasattr(o,'x1') and o.aperture.diameter==1.2}
        assert tabs=={(x+dx,y) for x in (90,106,122,138) for y in (-36,-54) for dx in (-4.75,4.75)}
    holes = {position(o):geometry(next(iter(o.to_primitives(unit=gn.MM)))) for o in plated+unplated}
    assert len(holes)==len(plated)+len(unplated)
    vias = {position(o) for o in plated if o.aperture.diameter==.35}
    assert len(vias)==(85 if hex_a else 55)
    for side in ('.gts','.gbs'):
        assert {position(o) for o in plots[side].objects}==holes.keys()-vias
    for side in ('.gto','.gbo'):
        assert len(plots[side].objects)>1000

    # Recover connectivity from physical copper, not KiCad's ratsnest. Each
    # plated barrel joins the polygons touching its rim on all four layers.
    schematic = {(pin.get('ref'),pin.get('pin')):net.get('name')
                 for net in ET.parse(xml).findall('nets/net') for pin in net.findall('node')}
    flashes = {position(o):o for o in plots['.gtl'].objects if hasattr(o,'x')}
    assert set(flashes)=={position(o) for o in plated}
    nets = {}
    pins = set()
    for xy,flash in flashes.items():
        key = flash.attrs.get('.P',())[:2]
        net = flash.attrs['.N'][0]
        if key in schematic:
            assert schematic[key]==net,(key,net)
            pins.add(key)
        elif key:
            assert not net or (key==('U3','1') and net=='N/C'),key
        else:
            assert xy in vias and net
        nets[xy] = net if net and net!='N/C' else str(xy)
    assert pins==set(schematic) and len(pins)==(339 if hex_a else 328)
    parent = {xy:xy for xy in flashes}
    def root(xy):
        while parent[xy]!=xy:
            xy = parent[xy]
        return xy
    drill = sh.union_all(list(holes.values()))
    for ext in ('.gtl','.g1','.g2','.gbl'):
        copper = sh.union_all([geometry(p) for o in plots[ext].objects for p in o.to_primitives()])
        assert sh.box(left+.44,-127.56,147.56,-20.44).covers(copper),ext
        for xy in holes.keys()-flashes.keys():
            assert not copper.intersects(holes[xy]),(ext,xy)
        for xy in flashes:
            assert copper.covers(holes[xy].buffer(.14)),(ext,xy)
        shapes = sh.get_parts(copper.difference(drill))
        tree = sh.STRtree(shapes)
        components = {}
        for xy in flashes:
            hits = tree.query(holes[xy].buffer(.01),predicate='intersects')
            assert len(hits)==1,(ext,xy)
            first = components.setdefault(hits[0],xy)
            assert nets[first]==nets[xy],('short',ext,first,xy)
            parent[root(xy)] = root(first)
        assert len(components)==len(shapes),('isolated copper',ext)
        if ext in ('.g1','.g2'):
            ground = [i for i,xy in components.items() if nets[xy]=='GND']
            assert sum(shapes[i].area for i in ground)>9000
        print(ext,len(shapes),'copper regions after drilling')
    assert len({root(xy) for xy in flashes})==len(set(nets.values())),'open circuit'
    print('Matched plotted copper and drills to all',len(pins),'schematic pins.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--hex',action='store_true',help='use the 24 HP HEX-A project instead of THT-A')
    hex_a = parser.parse_args().hex
    revision = 'HEX-A' if hex_a else 'THT-A'
    name = 'MesoShatter-' + revision
    root = BASE / ('trill-hex' if hex_a else 'through-hole')

    def run(*args):
        subprocess.run([K,*args],cwd=root,check=True)

    if not __debug__:
        raise RuntimeError('Assertions are required')
    with tempfile.TemporaryDirectory() as temp:
        tmp = Path(temp)
        fab = tmp/'fab'
        fab.mkdir()
        for kind,cmd,source,flags in [('sch','erc',SCH,[]),('pcb','drc',PCB,['--schematic-parity','--all-track-errors','--refill-zones'])]:
            run(kind,cmd,*flags,'--exit-code-violations','--format','json','-o',tmp/(cmd+'.json'),source)
        run('sch','export','netlist','--format','kicadxml','-o',tmp/'nets.xml',SCH)
        run('pcb','export','gerbers','--layers',LAYERS,'--subtract-soldermask','--check-zones','-o',str(fab)+'/',PCB)
        run('pcb','export','drill','--format','excellon','--excellon-units','mm','--excellon-oval-format','route',
            '--excellon-separate-th','--generate-report','--report-path',tmp/'drills.txt','-o',str(fab)+'/',PCB)
        job = json.loads((fab/'MesoShatter-job.gbrjob').read_text())
        spec = job['GeneralSpecs']
        assert spec['LayerNumber']==4 and spec['BoardThickness']==1.6 and spec['ProjectId']['Revision']==revision
        files = sorted(fab.glob('*.drl'))+[fab/a['Path'] for a in job['FilesAttributes']]
        assert len(files)==len(set(files))==11
        inspect(fab,tmp/'nets.xml',hex_a)
        run('pcb','export','ipcd356','-o',tmp/(name+'.d356'),PCB)
        archive = tmp/(name+'-Gerbers.zip')
        with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
            for file in files:
                z.write(file,file.name)
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None
        out = root/'fabrication'
        out.mkdir(exist_ok=True)
        for file in [archive,tmp/'drills.txt',tmp/(name+'.d356')]:
            shutil.copyfile(file,out/file.name)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        (out/'SHA256SUMS').write_text(f'{digest}  {archive.name}\n')
        print(out/archive.name,digest)


if __name__=='__main__':
    main()

"""Build a full-size THT-A paper fit check and grouped BOM from the routed board."""
from collections import defaultdict
import csv
from html import escape
from pathlib import Path
import re
import subprocess
import tempfile
import pcbnew as p
from through_hole import BOARD, OUT, ROOT, bounds, mm, front_bodies


def bom(fps):
    groups = defaultdict(list)
    for ref,f in fps.items():
        value = f.GetValue()
        if ref=='P1':
            value = 'Eurorack 2x5 straight unshrouded header, 2.54 mm pitch'
        elif ref=='A1':
            value = 'Daisy Seed3, 40-pin compatible module'
        elif ref.startswith('J_'):
            value = 'WQP-WQP518MA switched mono'
        groups['front' if f.GetLayer()==p.F_Cu else 'rear',value,
               str(f.GetFPID().GetLibItemName()),not f.IsDNP()].append(ref)
    assert sum(map(len,groups.values()))==104
    with (OUT/'bom.csv').open('w') as file:
        w = csv.writer(file,lineterminator='\n')
        w.writerow(['side','quantity_to_fit','value_or_part','footprint','references'])
        for (side,value,fp,fit),refs in sorted(groups.items()):
            refs.sort(key=lambda r: (r.rstrip('0123456789'),int(re.search(r'\d+$',r)[0])))
            w.writerow([side,len(refs) if fit else 0,value,fp,' '.join(refs)])
        for n,refs in [(8,'U1 U13 U15'),(14,'U2'),(16,'U12')]:
            w.writerow(['rear',len(refs.split()),f'DIP-{n} socket','7.62 mm row spacing',refs])
        w.writerow(['rear',2,'1x20 female socket strip','2.54 mm pitch; 15.24 mm between rows','A1'])
        w.writerow(['front',1,'1x04 male pins if not on display','2.54 mm pitch; verify installed height','J8'])


def fit(fps):
    # Coordinates in mm. The upper drawing uses front view; lower drawing
    # mirrors x only, so physical parts can be laid on their own side.
    art = ['<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="279mm" viewBox="0 0 210 279">',
           '<rect width="210" height="279" fill="white"/>',
           '<g font-family="Helvetica,Arial,sans-serif" fill="#172b36">']
    def label(x,y,text,size=3.1,bold=False):
        art.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}">{escape(text)}</text>')
    label(14,14,'MesoShatter   /   THT-A',5.6,True)
    label(14,20,'Print at 100% · no scaling · confirm both dimensions of the 108 mm square.')
    art.append('<path d="M143 10v5m0 -2.5h50m0 -2.5v5" fill="none" stroke="#172b36" stroke-width=".25"/>')
    label(161,10,'50 mm',3,True)
    with (ROOT/'review/2026-12-13/3U-layout/faceplate-hole-schedule.csv').open() as file:
        cutouts = {row['reference']:row for row in csv.DictReader(file)}
    assert set(cutouts)=={r for r,f in fps.items() if f.GetLayer()==p.F_Cu}|{'RAIL1','RAIL2','RAIL3','RAIL4'}
    for rear,top in [(False,27),(True,151)]:
        head = '02   Rear' if rear else '01   Front'
        label(131,top+5,head,4.7,True)
        notes = (['USB and red stripe point down.', 'Fit two 1×20 socket strips, then', 'check the Seed and USB plug.', '',
                  'Trim all nine jack leads inside', 'the Seed outline. Check clearance', 'to its underside before insertion.', '',
                  'P1 is a straight, unshrouded', '2×5 header. Check the cable body', 'against the parts on both sides.', '',
                  'Check socket and capacitor height', 'against the case and rail lips.', '', 'Blue: rear part holes', 'Grey: front leads'] if rear else
                 ['Confirm pot and encoder slots,', 'jack contacts and switch spacing.', 'Crosses mark panel centres.', '',
                  'J8: GND · 3V3 · SCL · SDA', 'Header at top. Check all four', 'mounting holes and the window.', '',
                  'Fit is provisional: compare the', 'actual OLED to the dashed box.', 'Check P1 tails below the display.', '',
                  'Confirm 10 mm nominal gap to', 'panel rear using actual hardware.', '', 'Blue: front part holes', 'Grey: rear leads'])
        for k,line in enumerate(notes):
            label(131,top+13+5.35*k,line,3.12,k in (4,15))
        art.append(f'<g transform="translate(14 {top})"><rect width="108" height="108" fill="none" stroke="#172b36" stroke-width=".19"/>')
        def outline(x,y,w,h,raised=False):
            style = 'stroke="#b06010" stroke-dasharray="1 .65" fill="#fff6e9"' if raised else 'stroke="#a6b9c0" fill="none"'
            art.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" {style} stroke-width=".15"/>')
        if rear:
            outline(148-100.12,50,20.24,58,True)
            outline(148-56.55,21.65,5.1,12.7)
            for ref,f in fps.items():
                if f.GetLayer()==p.B_Cu and ref not in ('P1','A1'):
                    a,b,c,d = bounds(f)
                    outline(148-c,b-20,c-a,d-b)
        else:
            outline(6.3,11.5,35.4,33.5,True)
            for a,b,c,d in front_bodies(fps):
                outline(a-40,b-20,c-a,d-b)
            for ref,row in cutouts.items():
                if ref.startswith('RAIL'):
                    continue
                x,y = float(row['x_from_left_mm'])-1.71,float(row['y_from_top_mm'])-10.25
                a,b = mm(fps[ref].GetPosition())
                if ref.startswith('VR'):
                    a,b = a+2.5,b-7.5
                if ref=='J8':
                    b += 14.7
                    outline(x-16,y-9,32,18)
                assert abs(a-40-x)<.001 and abs(b-20-y)<.001,ref
                art.append(f'<path d="M{x-1.4} {y}h2.8m-1.4 -1.4v2.8" stroke="#b06010" stroke-width=".17"/>')
        for ref,f in fps.items():
            own = (f.GetLayer()==p.B_Cu)==rear
            for pad in f.Pads():
                x,y = mm(pad.GetPosition())
                x,y = (148-x if rear else x-40),y-20
                w,h = mm(pad.GetDrillSize())
                if round(pad.GetOrientationDegrees()/90)%2:
                    w,h = h,w
                color = '#005170' if own else '#a7abad'
                art.append(f'<rect x="{x-w/2}" y="{y-h/2}" width="{w}" height="{h}" rx="{min(w,h)/2}" stroke="{color}" fill="white" stroke-width=".16"/>')
        art.append('</g>')
    label(14,268,'Drill outlines only; vias omitted. Body boxes show estimated clearance, not certified outlines. Not a machining file.',2.88)
    art.append('</g></svg>')
    with tempfile.TemporaryDirectory() as tmp:
        svg = Path(tmp)/'fit.svg'
        svg.write_text('\n'.join(art))
        subprocess.run(['rsvg-convert','-f','pdf','-o',OUT/'fit-1to1.pdf',svg],check=True)
    subprocess.run(['rsvg-convert','-f','pdf','-o',OUT/'rear-assembly.pdf',OUT/'rear-assembly.svg'],check=True)


if __name__=='__main__':
    board = p.LoadBoard(str(OUT/BOARD))
    fps = {f.GetReference():f for f in board.GetFootprints()}
    bom(fps)
    fit(fps)

"""Copper and project rules for the 22 HP through-hole carrier (KiCad 10)."""
from pathlib import Path
import json
import re
import pcbnew as p


def rules(project):
    data = json.loads(project.read_text())
    settings = data['board']['design_settings']
    settings['drc_exclusions'] = []
    settings['rules'].update(min_clearance=.2, min_copper_edge_clearance=.45, min_silk_clearance=.1,
                             min_track_width=.2, min_hole_clearance=.2,
                             min_via_diameter=.7, min_via_annular_width=.15,
                             min_through_hole_diameter=.35)
    for name in ('silk_edge_clearance','silk_over_copper','silk_overlap','track_not_centered_on_via'):
        settings['rule_severities'][name] = 'warning'
    for cls in data['net_settings']['classes']:
        cls.update(clearance=.2, track_width=.22, via_diameter=.7, via_drill=.35)
    project.write_text(json.dumps(data,indent=2)+'\n')


def route(board,removed):
    # The SMD study's two-layer traces are not reused. Fixed paths use the
    # coordinates in through_hole_positions.csv; after moving parts, reroute.
    for track in list(board.GetTracks()):
        removed.append(track)
        board.Remove(track)
    board.SetCopperLayerCount(4)
    for line in Path(__file__).with_name('through_hole_routes.txt').read_text().splitlines():
        if line.startswith('#') or not line:
            continue
        name,width,side,*vertices = line.split()
        net = board.FindNet(name)
        assert net and name!='GND',name
        layer = {'F':p.F_Cu,'B':p.B_Cu}[side]
        last = None
        for vertex in vertices:
            if vertex=='*':
                via = p.PCB_VIA(board)
                via.SetPosition(last)
                via.SetWidth(p.FromMM(.70))
                via.SetDrill(p.FromMM(.35))
                via.SetLayerPair(p.F_Cu,p.B_Cu)
                via.SetNet(net)
                board.Add(via)
                layer = p.B_Cu if layer==p.F_Cu else p.F_Cu
                continue
            pos = p.VECTOR2I(*(round(float(v)*1e6) for v in vertex.split(',')))
            if last is not None:
                segment = p.PCB_TRACK(board)
                segment.SetStart(last)
                segment.SetEnd(pos)
                segment.SetLayer(layer)
                segment.SetWidth(p.FromMM(float(width)))
                segment.SetNet(net)
                board.Add(segment)
            last = pos
    for layer in (p.In1_Cu,p.In2_Cu):
        zone = p.ZONE(board)
        zone.SetLayer(layer)
        zone.SetNet(board.FindNet('GND'))
        zone.SetLocalClearance(p.FromMM(.25))
        zone.SetMinThickness(p.FromMM(.2))
        zone.SetIslandRemovalMode(p.ISLAND_REMOVAL_MODE_ALWAYS)
        zone.SetPadConnection(p.ZONE_CONNECTION_THERMAL)
        zone.SetThermalReliefGap(p.FromMM(.3))
        zone.SetThermalReliefSpokeWidth(p.FromMM(.3))
        zone.Outline().NewOutline()
        for x,y in ((40.55,20.55),(147.45,20.55),(147.45,127.45),(40.55,127.45)):
            zone.Outline().Append(round(x*1e6),round(y*1e6))
        board.Add(zone)


def stackup(path):
    # SetCopperLayerCount does not replace KiCad's serialized 2-layer stack.
    # Symmetric nominal 1.60 mm build including two 10 um solder masks.
    data = path.read_text()
    layers = []
    for i,(material,thickness) in enumerate([('prepreg',.20),('core',1.074),('prepreg',.20)],1):
        layers.append(f'''\t\t\t(layer "dielectric {i}"
\t\t\t\t(type "{material}")
\t\t\t\t(thickness {thickness})
\t\t\t\t(material "FR4")
\t\t\t\t(epsilon_r 4.5)
\t\t\t\t(loss_tangent 0.02)
\t\t\t)''')
        if i<3:
            layers.append(f'''\t\t\t(layer "In{i}.Cu"
\t\t\t\t(type "copper")
\t\t\t\t(thickness 0.018)
\t\t\t)''')
    data,count = re.subn(r'^\t\t\t\(layer "dielectric 1".*?^\t\t\t\)', '\n'.join(layers),data,flags=re.M|re.S)
    assert count==1 and data.count('(layer "dielectric ')==3
    path.write_text(data)


def verify(board):
    # Check the saved board, including the actual filled pours, not just ratsnest counts.
    assert board.GetCopperLayerCount()==4 and len(list(board.GetFootprints()))==104
    assert {zone.GetLayer() for zone in board.Zones() if zone.GetNetname()=='GND' and zone.IsFilled()}=={p.In1_Cu,p.In2_Cu}
    board.BuildConnectivity()
    conn = board.GetConnectivity()
    nets = {}
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            assert pad.GetAttribute()!=p.PAD_ATTRIB_SMD
            name = pad.GetNetname()
            if name and not name.startswith('unconnected-'):
                nets.setdefault(name,[]).append(pad)
    for name,pads in nets.items():
        ids = {i.m_Uuid.AsString() for i in conn.GetConnectedItems(pads[0])}
        assert len(pads)>1 and all(pad.m_Uuid.AsString() in ids for pad in pads[1:]),name
    print('Verified copper continuity for',len(nets),'nets, including',len(nets['GND']),'ground pads.')

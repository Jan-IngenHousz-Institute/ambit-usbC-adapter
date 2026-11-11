#!/usr/bin/env python3
"""Generate ambit-usbC-adapter.kicad_pcb from the schematic netlist.

Run with KiCad's bundled Python (it provides the pcbnew module):
    "C:/Program Files/KiCad/9.0/bin/python.exe" scripts/gen_pcb.py [--pads]

All coordinates are mm, board-local: x from the board centre line, y from the
plug shoulder edge (y = 0) towards the FFC end. Rules: AISLER 2 layer 0.8 mm,
70 um Cu (0.175 mm track/space, vias 0.65/0.3 mm).
"""
import os
import re
import subprocess
import sys
import tempfile
import time

import pcbnew

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = 'ambit-usbC-adapter'
KICAD = 'C:/Program Files/KiCad/9.0'
TEMPLATE = os.path.join(PROJ, 'scripts', 'aisler-2-layer-template.kicad_pcb')
X0, Y0 = 150.0, 100.0           # absolute position of the board-local origin

# ---------------------------------------------------------------- board geometry
W, L = 17.0, 27.0
TONGUE_W, TONGUE_H, TONGUE_R = 6.10, 0.90, 0.30    # plug tongue, XKB drawing
CORNER_R = 1.0
YQ = 11.5                                           # CH9102F centre
HOLE = (6.5, 14.5)                                  # 2 mm case holes at (+-x, y)
FFC_Y = L - 3.55                                    # J2 origin (MP pads 0.35 from edge)

# ---------------------------------------------------------------- placement
PLACE = {   # ref: (x, y, rotation)
    'J1': (0.0, 1.08, 180),     # USB-C plug, shoulder edge at y = 0
    'U2': (3.25, 4.8, 0),       # ESD, taps D- above / D+ below the crossover
    'R1': (-1.6, 5.0, 270),     # CC Rd
    'C3': (-2.6, 7.75, 0),      # V3 decoupling
    'R4': (-5.95, 7.75, 180),   # LED resistor
    'D1': (-5.95, 9.6, 180),    # LED
    'C2': (-5.95, 11.5, 0),     # VBUS decoupling
    'U1': (0.0, YQ, 270),       # CH9102F: D+/D- up, UART right, VDD5/ACT left
    'H1': (-HOLE[0], HOLE[1], 0),
    'H2': (HOLE[0], HOLE[1], 0),
    'R2': (-1.2, 15.55, 180),
    'Q1': (-1.4, 18.0, 0),      # reset_EN driver
    'C1': (-4.0, 20.6, 180),    # VBUS bulk at the FFC
    'Q2': (6.0, 22.5, 180),     # BOOT driver
    'R3': (6.0, 25.3, 0),
    'J2': (0.0, FFC_Y, 0),      # Ambit FFC, cable leaves through the bottom edge
}

# ---------------------------------------------------------------- routing
F, B = 'F', 'B'
TRACKS = [  # (net, layer, width, points)
    # plug GND / VBUS escapes; A4/B9 and A9/B4 are tied by vias, B.Cu bar joins both sides
    ('GND', F, 0.3, [(-2.75, 1.05), (-2.75, 2.45)]),
    ('GND', F, 0.3, [(-3.6, 1.11), (-3.6, 1.95), (-2.75, 2.45)]),
    ('GND', B, 0.3, [(-2.75, 1.05), (-2.75, 2.45)]),
    ('GND', F, 0.3, [(2.75, 1.05), (2.75, 2.45)]),
    ('GND', B, 0.3, [(2.75, 1.05), (2.75, 2.45)]),
    ('GND', B, 0.3, [(3.6, 1.11), (3.6, 1.95), (2.75, 2.45)]),
    ('VBUS', F, 0.3, [(-1.25, 1.05), (-1.25, 1.9), (-1.4, 2.75)]),
    ('VBUS', B, 0.3, [(-1.25, 1.05), (-1.25, 1.9), (-1.4, 2.75)]),
    ('VBUS', F, 0.3, [(1.25, 1.05), (1.25, 1.9), (1.4, 2.75)]),
    ('VBUS', B, 0.3, [(1.25, 1.05), (1.25, 1.9), (1.4, 2.75)]),
    ('VBUS', B, 0.4, [(-1.4, 2.75), (1.4, 2.75)]),
    # VBUS to the ESD array (B.Cu)
    ('VBUS', B, 0.4, [(1.4, 2.75), (2.0, 3.35), (5.4, 3.35), (5.95, 3.9), (5.95, 4.8)]),
    ('VBUS', F, 0.3, [(4.6, 4.8), (5.95, 4.8)]),
    # VBUS trunk on B.Cu: plug -> VDD5/VBUS pins -> C2 -> FFC
    ('VBUS', B, 0.5, [(-1.4, 2.75), (-2.6, 3.95), (-2.6, 9.8), (-3.3, 10.5)]),
    ('VBUS', B, 0.5, [(-3.3, 10.5), (-3.3, 19.3), (-1.5, 20.5)]),
    ('VBUS', B, 0.4, [(-3.3, 10.5), (-4.3, 11.5), (-7.75, 11.5)]),
    ('VBUS', F, 0.4, [(-3.3, 10.5), (-2.4, 10.5)]),
    ('VBUS', F, 0.25, [(-2.4, 10.25), (-2.4, 10.75)]),
    ('VBUS', F, 0.4, [(-6.8125, 11.5), (-7.75, 11.5)]),
    ('VBUS', F, 0.3, [(-1.5, 20.5), (-1.75, 21.8)]),
    ('VBUS', F, 0.3, [(-1.5, 20.5), (-1.25, 21.8)]),
    ('VBUS', F, 0.4, [(-1.5, 20.5), (-3.1375, 20.6)]),
    # CC -> Rd
    ('/CC', F, 0.2, [(-0.75, 1.05), (-0.75, 4.1), (-1.6, 4.1)]),
    # USB D+ (top) and D- (crosses under D+ on B.Cu), ESD taps
    ('/USB_D+', F, 0.2, [(-0.25, 1.05), (-0.25, 5.25), (0.25, 5.75), (0.25, YQ - 2.0875)]),
    ('/USB_D+', F, 0.2, [(0.25, 5.75), (1.9, 5.75)]),
    ('/USB_D-', F, 0.2, [(0.25, 1.05), (0.25, 3.85), (1.9, 3.85)]),
    ('/USB_D-', F, 0.2, [(0.25, 3.85), (0.55, 4.35)]),
    ('/USB_D-', B, 0.2, [(0.55, 4.35), (-0.6, 7.0)]),
    ('/USB_D-', F, 0.2, [(-0.6, 7.0), (-0.25, 7.35), (-0.25, YQ - 2.0875)]),
    # local GND
    ('GND', F, 0.3, [(-1.6, 5.9125), (-1.6, 6.85)]),
    ('GND', F, 0.3, [(-1.7375, 7.75), (-1.6, 6.85)]),
    ('GND', F, 0.3, [(1.9, 4.8), (3.25, 4.8)]),
    ('GND', F, 0.25, [(0.75, YQ - 2.0875), (0.75, YQ - 1.1)]),
    ('GND', F, 0.3, [(-5.0875, 11.5), (-5.09, 12.55)]),
    ('GND', F, 0.3, [(-4.8625, 20.6), (-5.9, 20.6)]),
    ('GND', F, 0.25, [(-0.75, 21.8), (-0.5, 20.9)]),
    ('GND', F, 0.25, [(-0.25, 21.8), (-0.5, 20.9)]),
    ('GND', F, 0.3, [(-2.54, 25.0), (-3.25, 25.0)]),
    ('GND', F, 0.3, [(2.54, 25.0), (3.25, 25.0)]),
    # V3 (internal LDO) -> VIO, C3, LED resistor
    ('/V3', F, 0.2, [(-0.75, YQ - 2.0875), (-1.25, YQ - 2.0875)]),
    ('/V3', F, 0.25, [(-1.25, YQ - 2.0875), (-1.25, 8.6), (-3.4625, 8.6), (-3.4625, 7.75)]),
    ('/V3', F, 0.25, [(-3.4625, 7.75), (-5.0375, 7.75)]),
    # LED: R4 -> D1 -> ACT#
    ('/LED_A', F, 0.25, [(-6.8625, 7.75), (-6.8625, 8.7), (-6.825, 9.6)]),
    ('/LED_K', F, 0.2, [(-5.075, 9.6), (-4.2, 10.475), (-4.2, 11.4), (-3.85, 11.75), (-2.0875, 11.75)]),
    # UART: CH9102F TXD -> Ambit Rxd (J2.7), RXD <- Ambit Txd (J2.6)
    ('/Rxd', F, 0.2, [(2.0875, YQ + 0.25), (4.05, YQ + 0.25), (4.05, 18.6), (1.25, 21.4), (1.25, 21.8)]),
    ('/Txd', F, 0.2, [(2.0875, YQ + 0.75), (3.5, YQ + 0.75), (3.5, 18.05), (0.75, 20.8), (0.75, 21.75)]),
    # DTR: Q2 emitter on top, hop under the UART pair (B.Cu) to R2
    ('/DTR', F, 0.2, [(2.0875, YQ - 0.75), (4.7, YQ - 0.75), (4.7, 20.5), (6.9375, 20.5), (6.9375, 21.55)]),
    ('/DTR', B, 0.2, [(4.7, 15.55), (0.65, 15.55)]),
    ('/DTR', F, 0.2, [(0.65, 15.55), (-0.2875, 15.55)]),
    # RTS: Q1 emitter on top, hop to R3 (B.Cu)
    ('/RTS', F, 0.2, [(2.0875, YQ + 1.25), (2.95, YQ + 1.25), (2.95, 15.9), (2.3, 16.5)]),
    ('/RTS', F, 0.2, [(2.95, 14.65), (-3.7, 14.65), (-3.7, 18.95), (-2.3375, 18.95)]),
    ('/RTS', B, 0.2, [(2.3, 16.5), (4.15, 18.35), (4.15, 25.6)]),
    ('/RTS', F, 0.2, [(4.15, 25.6), (5.0875, 25.3)]),
    # auto-reset outputs
    ('/Q1_B', F, 0.2, [(-2.1125, 15.55), (-2.3375, 17.05)]),
    ('/Q2_B', F, 0.2, [(6.9375, 23.45), (6.9125, 25.3)]),
    ('/reset_EN', F, 0.2, [(-0.4625, 18.0), (0.25, 18.71), (0.25, 22.0)]),
    ('/BOOT', F, 0.2, [(5.0625, 22.5), (1.75, 22.5)]),
]

VIAS = [  # (net, x, y)
    ('GND', -2.75, 2.45), ('GND', 2.75, 2.45),
    ('VBUS', -1.4, 2.75), ('VBUS', 1.4, 2.75), ('VBUS', 5.95, 4.8),
    ('VBUS', -3.3, 10.5), ('VBUS', -7.75, 11.5), ('VBUS', -1.5, 20.5),
    ('/USB_D-', 0.55, 4.35), ('/USB_D-', -0.6, 7.0),
    ('GND', -1.6, 6.85), ('GND', 3.25, 4.8), ('GND', -5.09, 12.55), ('GND', -5.9, 20.6),
    ('GND', -0.5, 20.9), ('GND', -3.25, 25.0), ('GND', 3.25, 25.0),
    ('/DTR', 4.7, 15.55), ('/DTR', 0.65, 15.55),
    ('/RTS', 2.3, 16.5), ('/RTS', 4.15, 25.6),
    # GND stitching
    ('GND', -7.6, 3.2), ('GND', 7.6, 3.2), ('GND', 7.0, 8.5), ('GND', 5.5, 10.0),
    ('GND', 1.2, 17.2), ('GND', -7.6, 17.0), ('GND', 7.4, 18.5), ('GND', -7.4, 24.5),
    ('GND', -7.6, 6.0),
]

SILK = [  # (layer, text, x, y, size, rotation)
    ('F.SilkS', '+5V', -5.6, 23.6, 0.8, 0),
    ('F.SilkS', 'FLIPPED', -5.6, 22.3, 0.8, 0),
    ('B.SilkS', 'AMBIT USB-C', 0.0, 9.0, 1.0, 0),
    ('B.SilkS', 'v1.0  2026', 0.0, 23.0, 0.8, 0),
]


def mm(v):
    return pcbnew.FromMM(v)


def P(x, y):
    return pcbnew.VECTOR2I(mm(X0 + x), mm(Y0 + y))


def layer(side):
    return pcbnew.F_Cu if side == F else pcbnew.B_Cu


# ---------------------------------------------------------------- netlist
def read_netlist():
    out = os.path.join(tempfile.gettempdir(), NAME + '.net')
    subprocess.run([KICAD + '/bin/kicad-cli.exe', 'sch', 'export', 'netlist', '--format', 'kicadsexpr',
                    '-o', out, os.path.join(PROJ, NAME + '.kicad_sch')], check=True, capture_output=True)
    text = open(out, encoding='utf-8').read()
    comps = {}
    for chunk in text.split('(comp (ref ')[1:]:
        ref = re.match(r'"([^"]+)"', chunk).group(1)
        comps[ref] = {
            'value': re.search(r'\(value "([^"]*)"\)', chunk).group(1),
            'footprint': re.search(r'\(footprint "([^"]*)"\)', chunk).group(1),
            'uuid': re.findall(r'\(tstamps "([^"]*)"\)', chunk)[-1],
        }
    nets = {}
    for chunk in text.split('(net (code ')[1:]:
        name = re.search(r'\(name "([^"]*)"\)', chunk).group(1)
        nets[name] = re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', chunk)
    return comps, nets


def lib_path(nick):
    if nick == 'ambit_usbc':
        return os.path.join(PROJ, 'ambit_usbc.pretty')
    return '%s/share/kicad/footprints/%s.pretty' % (KICAD, nick)


# ---------------------------------------------------------------- builders
def make_board():
    with open(TEMPLATE, encoding='utf-8') as f:
        text = f.read()
    path = os.path.join(PROJ, NAME + '.kicad_pcb')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    board = pcbnew.LoadBoard(path)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(mm(0.8))
    ds.m_TentViasFront = False   # AISLER does not tent vias
    ds.m_TentViasBack = False
    tb = board.GetTitleBlock()
    tb.SetTitle('Ambit USB-C adapter (CH9102F)')
    tb.SetRevision('1.0')
    tb.SetDate('2026-10-22')
    tb.SetComment(0, 'AISLER 2 layer, 0.8 mm, 70 um Cu, ENIG')
    tb.SetComment(1, 'J2 = AmbitFlasher FLIPPED pinout')
    return board, path


def outline_points():
    """Board outline as (kind, start, end, mid) tuples, clockwise from the tongue."""
    hw, tw, th, tr, r = W / 2, TONGUE_W / 2, TONGUE_H, TONGUE_R, CORNER_R
    k = 0.70710678
    return [
        ('L', (-tw, 0), (-hw + r, 0), None),
        ('A', (-hw + r, 0), (-hw, r), (-hw + r - r * k, r - r * k)),
        ('L', (-hw, r), (-hw, L - r), None),
        ('A', (-hw, L - r), (-hw + r, L), (-hw + r - r * k, L - r + r * k)),
        ('L', (-hw + r, L), (hw - r, L), None),
        ('A', (hw - r, L), (hw, L - r), (hw - r + r * k, L - r + r * k)),
        ('L', (hw, L - r), (hw, r), None),
        ('A', (hw, r), (hw - r, 0), (hw - r + r * k, r - r * k)),
        ('L', (hw - r, 0), (tw, 0), None),
        ('L', (tw, 0), (tw, -th + tr), None),
        ('A', (tw, -th + tr), (tw - tr, -th), (tw - tr + tr * k, -th + tr - tr * k)),
        ('L', (tw - tr, -th), (-tw + tr, -th), None),
        ('A', (-tw + tr, -th), (-tw, -th + tr), (-tw + tr - tr * k, -th + tr - tr * k)),
        ('L', (-tw, -th + tr), (-tw, 0), None),
    ]


def outline(board):
    for kind, start, end, mid in outline_points():
        sh = pcbnew.PCB_SHAPE(board)
        if kind == 'L':
            sh.SetShape(pcbnew.SHAPE_T_SEGMENT)
            sh.SetStart(P(*start))
            sh.SetEnd(P(*end))
        else:
            sh.SetShape(pcbnew.SHAPE_T_ARC)
            sh.SetArcGeometry(P(*start), P(*mid), P(*end))
        sh.SetLayer(pcbnew.Edge_Cuts)
        sh.SetWidth(mm(0.05))
        board.Add(sh)


def place_footprints(board, comps, nets):
    netinfo = {}
    for name in nets:
        ni = pcbnew.NETINFO_ITEM(board, name)
        board.Add(ni)
        netinfo[name] = ni
    pin_net = {(r, p): n for n, nodes in nets.items() for r, p in nodes}
    fps = {}
    for ref, c in sorted(comps.items()):
        nick, name = c['footprint'].split(':')
        fp = pcbnew.FootprintLoad(lib_path(nick), name)
        fp.SetFPID(pcbnew.LIB_ID(nick, name))
        fp.SetReference(ref)
        fp.SetValue(c['value'])
        fp.SetPath(pcbnew.KIID_PATH('/' + c['uuid']))
        fp.SetSheetname('/')
        fp.SetSheetfile(NAME + '.kicad_sch')
        x, y, rot = PLACE[ref]
        fp.SetPosition(P(x, y))
        fp.SetOrientationDegrees(rot)
        fp.Reference().SetVisible(False)
        board.Add(fp)
        for pad in fp.Pads():
            net = pin_net.get((ref, pad.GetNumber()))
            if net:
                pad.SetNet(netinfo[net])
        fps[ref] = fp
    return fps, netinfo


def add_tracks(board, netinfo):
    for net, side, width, pts in TRACKS:
        for a, b in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(P(*a))
            t.SetEnd(P(*b))
            t.SetWidth(mm(width))
            t.SetLayer(layer(side))
            t.SetNet(netinfo[net])
            board.Add(t)
    for net, x, y in VIAS:
        v = pcbnew.PCB_VIA(board)
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetPosition(P(x, y))
        v.SetWidth(pcbnew.F_Cu, mm(0.65))      # KiCad 9 padstack API: layer first
        v.SetDrill(mm(0.3))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(netinfo[net])
        board.Add(v)


def add_zones(board, netinfo):
    for lay in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(board)
        z.SetLayer(lay)
        z.SetNet(netinfo['GND'])
        ol = z.Outline()
        ol.NewOutline()
        for x, y in ((-W / 2, -TONGUE_H), (W / 2, -TONGUE_H), (W / 2, L), (-W / 2, L)):
            ol.Append(mm(X0 + x), mm(Y0 + y))
        z.SetLocalClearance(mm(0.25))
        z.SetMinThickness(mm(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.25))
        z.SetThermalReliefSpokeWidth(mm(0.3))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetZoneName('GND_' + ('F' if lay == pcbnew.F_Cu else 'B'))
        board.Add(z)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())


def add_silk(board):
    for lay, text, x, y, size, rot in SILK:
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetLayer(board.GetLayerID(lay))
        t.SetPosition(P(x, y))
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(0.15))
        t.SetTextAngleDegrees(rot)
        if lay.startswith('B.'):
            t.SetMirrored(True)
        board.Add(t)


def dump_pads(fps):
    for ref, fp in sorted(fps.items()):
        for pad in fp.Pads():
            pos = pad.GetPosition()
            print('%-4s %-4s %-28s %7.3f %7.3f  %s' % (
                ref, pad.GetNumber(), pad.GetNetname()[:28], pcbnew.ToMM(pos.x) - X0, pcbnew.ToMM(pos.y) - Y0,
                'B' if pad.IsOnLayer(pcbnew.B_Cu) and not pad.IsOnLayer(pcbnew.F_Cu) else 'F'))


def main():
    t0 = time.time()

    def step(msg):
        print('%5.1fs %s' % (time.time() - t0, msg), flush=True)

    comps, nets = read_netlist()
    step('netlist')
    board, path = make_board()
    step('board loaded')
    outline(board)
    fps, netinfo = place_footprints(board, comps, nets)
    step('placed')
    add_tracks(board, netinfo)
    add_silk(board)
    step('routed')
    if '--nofill' not in sys.argv:
        add_zones(board, netinfo)
        step('zones filled')
    if '--pads' in sys.argv:
        dump_pads(fps)
    pcbnew.SaveBoard(path, board, True)
    step('wrote ' + path)


if __name__ == '__main__':
    main()

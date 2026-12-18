#!/usr/bin/env python3
"""Generate ambit-usbC-adapter.kicad_pcb from the schematic netlist.

Run with KiCad's bundled Python (it provides the pcbnew module):
    "%KICAD_DIR%/bin/python.exe" scripts/gen_pcb.py [--pads]
KICAD_DIR is the KiCad 10 install folder (default C:/Program Files/KiCad/10.0).

All coordinates are mm, board-local: x from the board centre line, y from the
plug shoulder edge (y = 0) towards the FFC end. Rules: AISLER 4 layer 0.8 mm,
35 um Cu (0.125 mm track/space, vias 0.45/0.25 mm, copper 0.3 mm from the edge).

Stack: F.Cu parts and signals, In1.Cu GND plane, In2.Cu 5 V plane, B.Cu a few
signal hops and GND. All parts sit on F.Cu; only the plug also solders to B.Cu.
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
KICAD = os.environ.get('KICAD_DIR', 'C:/Program Files/KiCad/10.0').replace('\\', '/')
TEMPLATE = os.path.join(PROJ, 'scripts', 'aisler-4-layer-template.kicad_pcb')
X0, Y0 = 150.0, 100.0           # absolute position of the board-local origin

# ---------------------------------------------------------------- board geometry
W, L = 10.2, 12.6            # AISLER needs the shortest side over 10 mm
TONGUE_W, TONGUE_H, TONGUE_R = 6.10, 0.90, 0.30    # plug tongue, SHOU HAN / XKB drawing
CORNER_R = 0.5
FFC_Y = L - 2.45                                    # J2 origin (MP pads 0.3 from the edge)
VIA = (0.5, 0.25)                                   # diameter, drill

# ---------------------------------------------------------------- placement
PLACE = {   # ref: (x, y, rotation)
    'J1': (0.0, 1.08, 180),     # USB-C plug, shoulder edge at y = 0
    'R1': (-0.24, 2.6, 0),      # CC Rd
    'C3': (-2.72, 2.8, 180),    # V3 decoupling, at U1 pins 5/6
    'C1': (-4.47, 3.22, 90),    # VBUS decoupling, at U1 pins 7/8
    'U2': (3.55, 4.13, 270),    # ESD array
    'U1': (-1.03, 5.9, 270),    # CH9102F: USB up, VBUS/LED left, UART right
    'R4': (-4.47, 5.44, 270),   # LED resistor
    'D1': (-4.47, 7.68, 90),    # LED on ACT#
    'Q1': (3.16, 7.3, 180),     # auto-reset, dual NPN; keep its body clear of the J2 latch
    'J2': (0.0, FFC_Y, 0),      # Ambit FFC, cable leaves through the bottom edge
}
# AISLER's break-off bridges sit mid-edge (x = +-5.1, y = 5.9): keep the capacitors away from there

# ---------------------------------------------------------------- routing
F, IN1, IN2, B = 'F', 'In1', 'In2', 'B'
PLANES = [(F, 'GND'), (IN1, 'GND'), (IN2, 'VBUS'), (B, 'GND')]
TRACKS = [  # (net, layer, width, points)
    ('/CC', F, 0.15, [(-0.75, 1.05), (-0.75, 2.6)]),
    # USB D+ stays on top; D- hops under it on B.Cu
    ('/USB_D+', F, 0.15, [(-0.25, 1.05), (-0.25, 3.05), (-0.78, 3.58), (-0.78, 3.96)]),
    ('/USB_D+', F, 0.15, [(-0.25, 3.05), (0.0, 3.3), (1.65, 3.3), (2.35, 4.0), (3.55, 4.0), (4.5, 4.95), (4.5, 5.27)]),
    ('/USB_D-', F, 0.15, [(0.25, 1.05), (0.25, 1.75), (0.55, 2.05), (0.95, 2.05), (1.6, 2.7), (2.6, 2.7)]),
    ('/USB_D-', F, 0.15, [(1.7, 2.7), (1.7, 2.82)]),
    ('/USB_D-', B, 0.15, [(1.7, 2.82), (1.27, 3.25), (-1.25, 3.25), (-1.35, 3.15)]),
    ('/USB_D-', F, 0.15, [(-1.35, 3.15), (-1.35, 3.5), (-1.28, 3.57), (-1.28, 3.96)]),
    # V3 (internal LDO) -> VIO, C3, LED resistor
    ('/V3', F, 0.15, [(-2.28, 2.8), (-2.28, 3.96)]),
    ('/V3', F, 0.15, [(-4.47, 4.93), (-3.82, 4.28), (-1.78, 4.28)]),
    # LED: R4 -> D1 -> ACT#
    ('/LED_A', F, 0.15, [(-4.47, 5.95), (-4.47, 7.195)]),
    ('/LED_K', F, 0.15, [(-4.47, 8.165), (-3.6, 7.295), (-3.6, 6.4), (-3.35, 6.15), (-2.97, 6.15)]),
    # UART: CH9102F TXD -> Ambit Rxd (J2.7), RXD <- Ambit Txd (J2.6)
    ('/Txd', F, 0.15, [(0.91, 6.65), (1.4, 6.65), (1.95, 6.1)]),
    ('/Txd', B, 0.15, [(1.95, 6.1), (2.3, 6.45), (2.3, 9.4)]),
    ('/Txd', F, 0.15, [(2.3, 9.4), (1.95, 9.75), (1.05, 9.75), (0.75, 9.45), (0.75, 9.15)]),
    ('/Rxd', F, 0.15, [(0.91, 6.15), (1.25, 6.15), (1.7, 5.7), (1.7, 5.5)]),
    ('/Rxd', B, 0.15, [(1.7, 5.5), (1.3, 5.9), (1.3, 8.45)]),
    ('/Rxd', F, 0.15, [(1.3, 8.45), (1.25, 8.5), (1.25, 9.15)]),
    # auto-reset: DTR -> Q1.4/2, RTS -> Q1.5/1, reset_EN and BOOT to the FFC
    ('/DTR', F, 0.15, [(0.91, 5.15), (1.4, 5.15), (1.7, 4.85)]),
    ('/DTR', B, 0.15, [(1.7, 4.85), (3.1, 6.25), (3.1, 6.3)]),
    ('/DTR', F, 0.15, [(3.1, 6.3), (2.75, 6.65), (2.32, 6.65)]),
    ('/DTR', F, 0.15, [(2.7, 6.65), (3.35, 7.3), (4.0, 7.3)]),
    ('/RTS', F, 0.15, [(0.91, 7.15), (1.55, 7.15), (1.7, 7.3), (2.32, 7.3)]),
    ('/RTS', F, 0.15, [(2.7, 7.3), (3.35, 7.95), (4.0, 7.95)]),
    ('/RTS', F, 0.15, [(2.32, 7.3), (2.7, 7.3)]),
    ('/reset_EN', F, 0.15, [(2.32, 7.95), (1.15, 7.95), (0.25, 8.85), (0.25, 9.15)]),
    ('/BOOT', F, 0.15, [(4.0, 6.65), (4.4, 6.65), (4.72, 6.97), (4.72, 8.2), (4.02, 8.9), (1.75, 8.9), (1.75, 9.15)]),
    # VBUS: every pad drops to the In2 plane next to it
    ('VBUS', F, 0.25, [(-1.25, 1.05), (-1.25, 2.05), (-1.4, 2.2)]),
    ('VBUS', B, 0.25, [(-1.25, 1.05), (-1.25, 2.05), (-1.4, 2.2)]),
    ('VBUS', F, 0.25, [(1.25, 1.05), (1.25, 1.85), (1.6, 2.2), (1.9, 2.2)]),
    ('VBUS', B, 0.25, [(1.25, 1.05), (1.25, 1.85), (1.6, 2.2), (1.9, 2.2)]),
    ('VBUS', F, 0.25, [(-4.47, 3.8), (-3.8, 3.8)]),
    ('VBUS', F, 0.25, [(-2.97, 4.65), (-2.97, 5.15), (-3.6, 5.15), (-3.75, 5.0)]),
    ('VBUS', F, 0.25, [(3.55, 5.27), (3.55, 4.84), (3.05, 4.34), (2.04, 4.34), (1.95, 4.25)]),
    ('VBUS', F, 0.25, [(-2.5, 9.2), (-1.25, 9.2), (-1.25, 10.75), (-1.5, 11.0)]),
    # GND: plug contacts and shell, then one via per pad group
    ('GND', F, 0.25, [(-3.6, 1.11), (-2.75, 1.11), (-2.75, 2.15), (-3.2, 2.6), (-3.2, 2.8)]),
    ('GND', F, 0.25, [(-3.71, 1.11), (-4.45, 1.85), (-4.45, 2.74)]),
    ('GND', B, 0.25, [(-2.75, 1.05), (-2.75, 2.15)]),
    ('GND', F, 0.25, [(2.75, 1.05), (3.55, 1.05), (4.4, 1.9)]),
    ('GND', B, 0.25, [(2.75, 1.1), (3.6, 1.1), (4.4, 1.9)]),
    ('GND', F, 0.25, [(3.55, 1.05), (3.55, 3.4), (4.2, 4.05), (4.25, 4.05)]),
    ('GND', F, 0.25, [(0.27, 2.75), (0.9, 2.75)]),
    ('GND', F, 0.25, [(-0.28, 3.96), (-0.28, 4.9)]),
    ('GND', F, 0.25, [(-0.75, 9.15), (-0.75, 11.0)]),
    ('GND', F, 0.25, [(-0.25, 9.15), (-0.25, 10.75), (0.0, 11.0)]),
    ('GND', F, 0.25, [(-2.54, 11.8), (-3.1, 11.8)]),
    ('GND', F, 0.25, [(2.54, 11.8), (3.1, 11.8)]),
]

VIAS = [  # (net, x, y)
    ('/USB_D-', 1.7, 2.82), ('/USB_D-', -1.35, 3.15),
    ('/Txd', 1.95, 6.1), ('/Txd', 2.3, 9.4),
    ('/Rxd', 1.7, 5.5), ('/Rxd', 1.3, 8.45),
    ('/DTR', 1.7, 4.85), ('/DTR', 3.1, 6.3),
    ('VBUS', -1.4, 2.2), ('VBUS', 1.9, 2.2), ('VBUS', -3.8, 3.8), ('VBUS', -3.75, 5.0),
    ('VBUS', 1.95, 4.25), ('VBUS', -2.5, 9.2), ('VBUS', -1.5, 11.0),
    ('GND', -2.75, 2.15), ('GND', -4.45, 1.85), ('GND', 4.4, 1.9), ('GND', 4.25, 4.05), ('GND', 0.9, 2.75),
    ('GND', -0.75, 11.0), ('GND', 0.0, 11.0), ('GND', -3.1, 11.8), ('GND', 3.1, 11.8),
    # U1 thermal pad, in the gaps between its four paste openings
    ('GND', -1.93, 5.9), ('GND', -1.03, 5.9), ('GND', -0.13, 5.9),
    # GND stitching
    ('GND', -3.3, 10.4), ('GND', 3.3, 10.4),
]

SILK = [  # (layer, text, x, y, size, rotation)
    ('F.SilkS', '+5V', -4.1, 10.1, 0.8, 90),
    ('F.SilkS', 'FLPPD', 4.1, 10.5, 0.8, 90),
    # crosses three open vias, so the silkscreen is cut there (3 DRC warnings)
    ('B.SilkS', 'Ambit to USB\nJII-2026-LC\nv1.2', -0.1, 8.0, 0.8, 0),
]


def mm(v):
    return pcbnew.FromMM(v)


def P(x, y):
    return pcbnew.VECTOR2I(mm(X0 + x), mm(Y0 + y))


def layer(side):
    return {F: pcbnew.F_Cu, IN1: pcbnew.In1_Cu, IN2: pcbnew.In2_Cu, B: pcbnew.B_Cu}[side]


# ---------------------------------------------------------------- netlist
def read_netlist():
    out = os.path.join(tempfile.gettempdir(), NAME + '.net')
    subprocess.run([KICAD + '/bin/kicad-cli.exe', 'sch', 'export', 'netlist', '--format', 'kicadsexpr',
                    '-o', out, os.path.join(PROJ, NAME + '.kicad_sch')], check=True, capture_output=True)
    text = re.sub(r'\s+', ' ', open(out, encoding='utf-8').read())   # KiCad 10 writes one token per line
    comps = {}
    for chunk in text.split('(comp (ref ')[1:]:
        ref = re.match(r'"([^"]+)"', chunk).group(1)
        comps[ref] = {
            'value': re.search(r'\(value "([^"]*)"\)', chunk).group(1),
            'footprint': re.search(r'\(footprint "([^"]*)"\)', chunk).group(1),
            'uuid': re.findall(r'\(tstamps "([^"]*)"', chunk)[-1],   # unit 1 of a multi-unit part
            'fields': re.findall(r'\(field \(name "([^"]+)"\) "([^"]*)"\)', chunk.split('(libsource')[0]),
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
    tb.SetRevision('1.2')
    tb.SetDate('2026-12-17')
    tb.SetComment(0, 'AISLER 4 layer, 0.8 mm, 35 um Cu, ENIG')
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
        for key, val in c['fields']:      # MPN, LCSC, Description ... (checked by schematic parity)
            if key == 'Footprint':
                continue
            fp.SetField(key, val)
            fp.GetField(key).SetVisible(False)
            fp.GetField(key).SetLayer(pcbnew.F_Fab)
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
        v.SetWidth(pcbnew.F_Cu, mm(VIA[0]))      # KiCad 9 padstack API: layer first
        v.SetDrill(mm(VIA[1]))
        v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        v.SetNet(netinfo[net])
        board.Add(v)


def add_zones(board, netinfo):
    for side, net in PLANES:
        z = pcbnew.ZONE(board)
        z.SetLayer(layer(side))
        z.SetNet(netinfo[net])
        ol = z.Outline()
        ol.NewOutline()
        for x, y in ((-W / 2, -TONGUE_H), (W / 2, -TONGUE_H), (W / 2, L), (-W / 2, L)):
            ol.Append(mm(X0 + x), mm(Y0 + y))
        z.SetLocalClearance(mm(0.15))
        z.SetMinThickness(mm(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.15))
        z.SetThermalReliefSpokeWidth(mm(0.2))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetZoneName('%s_%s' % (net, side))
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

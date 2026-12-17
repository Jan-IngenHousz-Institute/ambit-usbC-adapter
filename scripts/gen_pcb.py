#!/usr/bin/env python3
"""Generate ambit-usbC-adapter.kicad_pcb from the schematic netlist.

Run with KiCad's bundled Python (it provides the pcbnew module):
    "%KICAD_DIR%/bin/python.exe" scripts/gen_pcb.py [--pads]
KICAD_DIR is the KiCad 10 install folder (default C:/Program Files/KiCad/10.0).

All coordinates are mm, board-local: x from the board centre line, y from the
plug shoulder edge (y = 0) towards the FFC end. Rules: AISLER 2 layer 0.8 mm,
70 um Cu (0.175 mm track/space, vias 0.65/0.3 mm).

Layout: every part except the FFC connector J2 is packed into the plug end
(y < 13.8); the band between that group and J2 only carries the five FFC
signals. The two case holes sit on both sides of J2.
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
TEMPLATE = os.path.join(PROJ, 'scripts', 'aisler-2-layer-template.kicad_pcb')
X0, Y0 = 150.0, 100.0           # absolute position of the board-local origin

# ---------------------------------------------------------------- board geometry
W, L = 14.0, 27.0
TONGUE_W, TONGUE_H, TONGUE_R = 6.10, 0.90, 0.30    # plug tongue, XKB drawing
CORNER_R = 1.0
YQ = 9.0                                            # CH9102F centre
HOLE = (5.2, 24.0)                                  # 2 mm case holes at (+-x, y), beside J2
FFC_Y = L - 3.55                                    # J2 origin (MP pads 0.35 from edge)

# ---------------------------------------------------------------- placement
PLACE = {   # ref: (x, y, rotation)
    'J1': (0.0, 1.08, 180),     # USB-C plug, shoulder edge at y = 0
    'U2': (4.03, 4.15, 0),      # ESD, taps D- above / D+ below the crossover
    'R1': (-2.25, 3.5, 180),    # CC Rd
    'C1': (-5.15, 1.85, 90),    # VBUS bulk, beside the plug
    'C2': (-5.15, 5.29, 270),   # VBUS decoupling
    'C3': (-2.6, 5.15, 180),    # V3 decoupling
    'U1': (0.0, YQ, 270),       # CH9102F: D+/D- up, UART right, VDD5/ACT left
    'R4': (-4.97, 7.83, 180),   # LED resistor
    'D1': (-4.97, 9.43, 180),   # LED, cathode towards U1
    'Q1': (-4.97, 12.0, 180),   # reset_EN driver
    'R2': (-1.25, 12.95, 180),
    'Q2': (5.2, 8.05, 270),     # BOOT driver
    'R3': (6.1, 11.85, 90),
    'H1': (-HOLE[0], HOLE[1], 0),
    'H2': (HOLE[0], HOLE[1], 0),
    'J2': (0.0, FFC_Y, 0),      # Ambit FFC, cable leaves through the bottom edge
}

# ---------------------------------------------------------------- routing
F, B = 'F', 'B'
TU = YQ - 2.0875        # U1 top pin row (pins 1..6)
XL, XR = -2.0875, 2.0875  # U1 left (7..12) / right (19..24) pin columns
TRACKS = [  # (net, layer, width, points)
    # plug GND / VBUS escapes; A4/B9 and A9/B4 are tied by vias, B.Cu bar joins both sides
    ('GND', F, 0.3, [(-2.75, 1.05), (-2.75, 2.35)]),
    ('GND', F, 0.3, [(-3.6, 1.11), (-3.6, 1.95), (-2.75, 2.35)]),
    ('GND', B, 0.3, [(-2.75, 1.05), (-2.75, 2.35)]),
    ('GND', F, 0.3, [(2.75, 1.05), (2.75, 1.9), (3.45, 2.05)]),     # via clears the U2 pin-1 mark
    ('GND', B, 0.3, [(2.75, 1.05), (2.75, 1.9), (3.45, 2.05)]),
    ('GND', B, 0.3, [(3.6, 1.11), (3.45, 2.05)]),
    ('VBUS', F, 0.3, [(-1.25, 1.05), (-1.25, 1.9), (-1.4, 2.45)]),
    ('VBUS', B, 0.3, [(-1.25, 1.05), (-1.25, 1.9), (-1.4, 2.45)]),
    ('VBUS', F, 0.3, [(1.25, 1.05), (1.25, 1.9), (1.4, 2.45)]),
    ('VBUS', B, 0.3, [(1.25, 1.05), (1.25, 1.9), (1.4, 2.45)]),
    ('VBUS', B, 0.4, [(-1.4, 2.45), (1.4, 2.45)]),
    # VBUS to the ESD array (B.Cu, up next to the board edge)
    ('VBUS', B, 0.4, [(1.4, 2.45), (2.05, 3.1), (5.5, 3.1), (6.35, 2.25)]),
    ('VBUS', F, 0.3, [(6.35, 2.25), (6.5, 2.4), (6.5, 4.15), (5.38, 4.15)]),
    # VBUS bulk / decoupling caps beside the plug
    ('VBUS', B, 0.4, [(-4.2, 3.57), (-1.8, 3.57)]),
    ('VBUS', F, 0.4, [(-5.15, 2.7125), (-5.15, 4.4275)]),
    ('VBUS', F, 0.4, [(-5.15, 3.57), (-4.2, 3.57)]),
    # VBUS trunk on B.Cu: plug -> VDD5/VBUS pins (via in the U1 corner) -> FFC
    ('VBUS', B, 0.5, [(-1.4, 2.45), (-1.8, 2.85), (-1.8, 5.9), (-2.75, 6.85)]),
    ('VBUS', B, 0.5, [(-2.75, 6.85), (-2.75, 13.7), (-1.5, 14.95), (-1.5, 20.3)]),
    ('VBUS', F, 0.4, [(-2.75, 6.85), (-2.45, 7.15), (-2.45, YQ - 1.25)]),
    ('VBUS', F, 0.25, [(-2.45, YQ - 1.25), (-2.45, YQ - 0.75)]),
    ('VBUS', F, 0.3, [(-1.5, 20.3), (-1.75, 21.8)]),
    ('VBUS', F, 0.3, [(-1.5, 20.3), (-1.25, 21.8)]),
    # CC -> Rd
    ('/CC', F, 0.2, [(-0.75, 1.05), (-0.75, 3.5), (-1.3375, 3.5)]),
    # USB D+ (top) and D- (crosses under D+ on B.Cu), ESD taps
    ('/USB_D+', F, 0.2, [(-0.25, 1.05), (-0.25, 4.2), (0.25, 4.7), (0.25, TU)]),
    ('/USB_D+', F, 0.2, [(0.25, 5.1), (2.68, 5.1)]),
    ('/USB_D-', F, 0.2, [(0.25, 1.05), (0.25, 3.2), (2.68, 3.2)]),
    ('/USB_D-', F, 0.2, [(0.25, 3.2), (0.55, 3.7)]),
    ('/USB_D-', B, 0.2, [(0.55, 3.7), (-0.6, 4.95)]),
    ('/USB_D-', F, 0.2, [(-0.6, 4.95), (-0.25, 5.3), (-0.25, TU)]),
    # local GND
    ('GND', F, 0.3, [(-3.4625, 5.15), (-3.3, 4.4), (-3.1625, 3.5), (-2.75, 2.35)]),
    ('GND', F, 0.3, [(2.68, 4.15), (4.03, 4.15)]),
    ('GND', F, 0.25, [(0.75, TU), (0.75, YQ - 1.1)]),
    ('GND', F, 0.3, [(-5.15, 6.1525), (-6.3, 6.15)]),
    ('GND', F, 0.3, [(-5.15, 0.9875), (-6.2, 2.0)]),
    ('GND', F, 0.25, [(-0.75, 21.8), (-0.5, 20.9)]),
    ('GND', F, 0.25, [(-0.25, 21.8), (-0.5, 20.9)]),
    ('GND', F, 0.3, [(-2.54, 25.0), (-3.25, 25.0)]),
    ('GND', F, 0.3, [(2.54, 25.0), (3.25, 25.0)]),
    # V3 (internal LDO) -> VIO, C3, LED resistor
    ('/V3', F, 0.2, [(-0.75, TU), (-1.25, TU)]),
    ('/V3', F, 0.25, [(-1.25, TU), (-1.25, 5.15)]),
    ('/V3', F, 0.25, [(-1.25, 6.15), (-3.2, 6.15), (-4.0575, 7.0), (-4.0575, 7.83)]),
    # LED: R4 -> D1 -> ACT#
    ('/LED_A', F, 0.25, [(-5.8825, 7.83), (-5.845, 9.43)]),
    ('/LED_K', F, 0.2, [(-4.095, 9.43), (-3.7, 9.25), (XL, 9.25)]),
    # UART: CH9102F TXD -> Ambit Rxd (J2.7), RXD <- Ambit Txd (J2.6); straight down to J2
    ('/Rxd', F, 0.2, [(XR, YQ + 0.25), (3.5, YQ + 0.25), (3.5, 12.75), (1.25, 12.75), (1.25, 22.3)]),
    ('/Txd', F, 0.2, [(XR, YQ + 0.75), (3.1, YQ + 0.75), (3.1, 12.35), (0.75, 12.35), (0.75, 22.3)]),
    # DTR: Q2 emitter on top, hop under the UART pair and RTS (B.Cu) to R2
    ('/DTR', F, 0.2, [(XR, YQ - 0.75), (3.1, YQ - 0.75), (3.6, YQ - 0.75), (4.25, 7.6)]),
    ('/DTR', B, 0.2, [(3.1, YQ - 0.75), (1.6, 9.75), (1.6, 12.0), (-0.34, 14.0)]),
    ('/DTR', F, 0.2, [(-0.34, 14.0), (-0.3375, 12.95)]),
    # RTS: under U1 to the Q1 emitter, hop under the UART pair and BOOT (B.Cu) to R3
    ('/RTS', F, 0.2, [(XR, YQ + 1.25), (2.4, YQ + 1.25), (2.4, 11.95), (-2.6, 11.95), (-3.5, 11.05),
                      (-4.0325, 11.05)]),
    ('/RTS', B, 0.2, [(2.4, 11.6), (3.7, 12.9), (5.05, 12.9)]),
    ('/RTS', F, 0.2, [(5.05, 12.9), (6.1, 12.7625)]),
    # auto-reset outputs
    ('/Q1_B', F, 0.2, [(-4.0325, 12.95), (-2.1625, 12.95)]),
    ('/Q2_B', F, 0.2, [(6.1, 10.9375), (6.1, 7.6)]),
    ('/reset_EN', F, 0.2, [(-5.9075, 12.0), (-5.9075, 14.3), (0.25, 20.4575), (0.25, 22.3)]),
    ('/BOOT', F, 0.2, [(5.2, 8.9875), (5.2, 9.9), (4.4, 10.7), (4.4, 13.15), (1.75, 13.15), (1.75, 22.3)]),
]

VIAS = [  # (net, x, y)
    ('GND', -2.75, 2.35), ('GND', 3.45, 2.05),
    ('VBUS', -1.4, 2.45), ('VBUS', 1.4, 2.45), ('VBUS', 6.35, 2.25),
    ('VBUS', -4.2, 3.57), ('VBUS', -2.75, 6.85), ('VBUS', -1.5, 20.3),
    ('/USB_D-', 0.55, 3.7), ('/USB_D-', -0.6, 4.95),
    ('GND', 4.03, 4.15), ('GND', -6.3, 6.15), ('GND', -6.2, 2.0), ('GND', 3.0, 6.5),
    ('GND', -0.5, 20.9), ('GND', -3.25, 25.0), ('GND', 3.25, 25.0),
    ('/DTR', 3.1, YQ - 0.75), ('/DTR', -0.34, 14.0),
    ('/RTS', 2.4, 11.6), ('/RTS', 5.05, 12.9),
    # GND stitching in the free band
    ('GND', -6.3, 15.2), ('GND', 6.3, 15.2), ('GND', 3.0, 15.2), ('GND', -3.0, 15.5),
    ('GND', -6.3, 19.0), ('GND', 6.3, 19.0), ('GND', 3.0, 19.5), ('GND', -3.6, 19.6),
]

SILK = [  # (layer, text, x, y, size, rotation)
    ('F.SilkS', 'FLPPD', -4.6, 21.0, 0.8, 0),
    ('B.SilkS', 'AMBIT to USB-C', 0.0, 17.0, 1.0, 0),
    ('B.SilkS', 'v1.1  2026', 0.0, 18.5, 0.8, 0),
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
    text = re.sub(r'\s+', ' ', open(out, encoding='utf-8').read())   # KiCad 10 writes one token per line
    comps = {}
    for chunk in text.split('(comp (ref ')[1:]:
        ref = re.match(r'"([^"]+)"', chunk).group(1)
        comps[ref] = {
            'value': re.search(r'\(value "([^"]*)"\)', chunk).group(1),
            'footprint': re.search(r'\(footprint "([^"]*)"\)', chunk).group(1),
            'uuid': re.findall(r'\(tstamps "([^"]*)"\)', chunk)[-1],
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
    tb.SetRevision('1.1')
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

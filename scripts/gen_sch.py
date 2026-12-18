#!/usr/bin/env python3
"""Generate ambit-usbC-adapter.kicad_sch (KiCad 10).

Connectivity is made with a net label (or power symbol) on every pin, so the
whole design is described by the PARTS table below. Library symbols are
embedded from the KiCad 10 stock libraries (derived symbols are flattened).
UUIDs are deterministic, so re-running keeps the schematic <-> PCB links.

Run with any Python 3:  python scripts/gen_sch.py
KICAD_DIR is the KiCad 10 install folder (default C:/Program Files/KiCad/10.0).
"""
import copy
import os
import uuid

KICAD = os.environ.get('KICAD_DIR', 'C:/Program Files/KiCad/10.0').replace('\\', '/')
KICAD_SYM = KICAD + '/share/kicad/symbols'
PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = 'ambit-usbC-adapter'
NS = uuid.UUID('6f1d7b0e-3c55-4c43-9b0a-a3b1d5c0e7a1')


def uid(key):
    return str(uuid.uuid5(NS, key))


ROOT_UUID = uid('root')


# ---------------------------------------------------------------- s-expressions
class Q(str):
    """A quoted string atom."""


def parse(text):
    pos, n = 0, len(text)
    stack, cur = [], []
    while pos < n:
        c = text[pos]
        if c in ' \t\r\n':
            pos += 1
        elif c == '(':
            stack.append(cur)
            cur = []
            pos += 1
        elif c == ')':
            done = cur
            cur = stack.pop()
            cur.append(done)
            pos += 1
        elif c == '"':
            pos += 1
            buf = []
            while text[pos] != '"':
                if text[pos] == '\\':
                    buf.append(text[pos:pos + 2])
                    pos += 2
                else:
                    buf.append(text[pos])
                    pos += 1
            pos += 1
            cur.append(Q(''.join(buf)))
        else:
            start = pos
            while pos < n and text[pos] not in ' \t\r\n()':
                pos += 1
            cur.append(text[start:pos])
    return cur[0]


def dump(node, ind=0):
    if not isinstance(node, list):
        return '"%s"' % node if isinstance(node, Q) else str(node)
    if all(not isinstance(x, list) for x in node):
        return '(' + ' '.join(dump(x) for x in node) + ')'
    out = '(' + ' '.join(dump(x) for x in node if not isinstance(x, list))
    for x in node:
        if isinstance(x, list):
            out += '\n' + '\t' * (ind + 1) + dump(x, ind + 1)
    return out + '\n' + '\t' * ind + ')'


def find(node, key):
    return [x for x in node if isinstance(x, list) and x and x[0] == key]


def fmt(v):
    s = ('%.4f' % v).rstrip('0').rstrip('.')
    return '0' if s in ('-0', '') else s


# ---------------------------------------------------------------- library symbols
_libs = {}


def lib_symbol(lib_id):
    lib, name = lib_id.split(':')
    if lib not in _libs:
        with open(os.path.join(KICAD_SYM, lib + '.kicad_sym'), encoding='utf-8') as f:
            _libs[lib] = {s[1]: s for s in find(parse(f.read()), 'symbol')}
    sym = copy.deepcopy(_libs[lib][name])
    ext = find(sym, 'extends')
    if ext:  # flatten a derived symbol onto its parent
        parent = copy.deepcopy(_libs[lib][ext[0][1]])
        props = find(sym, 'property')
        flat = [x for x in parent if not (isinstance(x, list) and x[0] == 'property')]
        i = next(k for k, x in enumerate(flat) if isinstance(x, list) and x[0] == 'symbol')
        flat[i:i] = props
        for sub in find(flat, 'symbol'):
            sub[1] = Q(name + sub[1][len(parent[1]):])
        sym = flat
    sym[1] = Q(lib_id)
    return sym


def sym_pins(sym, unit=None):
    """{number: (x, y, angle)} of the pin connection points (symbol coords, y up)."""
    pins = {}
    for sub in find(sym, 'symbol'):
        if unit and int(sub[1].split('_')[-2]) not in (0, unit):
            continue
        for p in find(sub, 'pin'):
            at = find(p, 'at')[0]
            num = find(p, 'number')[0][1]
            pins.setdefault(num, []).append((float(at[1]), float(at[2]), int(float(at[3]))))
    return pins


# ---------------------------------------------------------------- design
FP = 'ambit_usbc:'   # *_NoSilk = KiCad stock footprint, silkscreen cut down to the pin 1 mark
# MPN is what AISLER's BOM import reads: a plain part number, or Smart Match text for R, C and LED
PARTS = [
    # ref, lib_id, value, footprint, (x, y) or one (x, y) per unit, {pin: net}, extra fields
    ('J1', 'Connector:USB_C_Plug_USB2.0', 'USB-C plug', FP + 'USB_C_Plug_XKB_U261-241N-4BS60', (38.1, 76.2),
     {'A1': '#GND', 'A4': '#VBUS', 'A5': 'CC', 'A6': 'USB_D+', 'A7': 'USB_D-', 'B5': None, 'SH': '#GND'},
     {'MPN': 'TYPE-C 24P-GTJB 040', 'Manufacturer': 'SHOU HAN', 'LCSC': 'C3151751', 'Alt': 'XKB U261-241N-4BS60 (C319150)'}),
    ('R1', 'Device:R', '5.1k', FP + 'R_0402_1005Metric_NoSilk', (66.04, 76.2),
     {'1': 'CC', '2': '#GND'}, {'MPN': '5.1k 0402 1%'}),
    ('U2', 'Power_Protection:USBLC6-2SC6', 'USBLC6-2SC6', FP + 'SOT-23-6_NoSilk', (88.9, 76.2),
     # one pin per channel (1/6 and 3/4 are the same channel inside); channel order chosen for the layout
     {'3': 'USB_D-', '6': 'USB_D+', '1': None, '4': None, '5': '#VBUS', '2': '#GND'},
     {'MPN': 'USBLC6-2SC6', 'Manufacturer': 'STMicroelectronics'}),
    ('U1', 'Interface_USB:CH9102F', 'CH9102F', FP + 'QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm_NoSilk', (152.4, 101.6),
     {'7': '#VBUS', '8': '#VBUS', '6': 'V3', '5': 'V3', '2': '#GND', '3': 'USB_D+', '4': 'USB_D-',
      '21': 'Rxd', '20': 'Txd', '19': 'RTS', '23': 'DTR', '10': 'LED_K',
      '1': None, '9': None, '11': None, '12': None, '13': None, '14': None, '15': None, '16': None,
      '17': None, '18': None, '22': None, '24': None},
     {'MPN': 'CH9102F', 'Manufacturer': 'WCH', 'LCSC': 'C2858418'}),
    ('C1', 'Device:C', '1u', FP + 'C_0402_1005Metric_NoSilk', (127.0, 63.5),
     {'1': '#VBUS', '2': '#GND'}, {'MPN': '1uF 16V X5R 0402'}),
    ('C3', 'Device:C', '100n', FP + 'C_0402_1005Metric_NoSilk', (175.26, 63.5),
     {'1': 'V3', '2': '#GND'}, {'MPN': '100nF 16V X7R 0402'}),
    ('R4', 'Device:R', '1k', FP + 'R_0402_1005Metric_NoSilk', (180.34, 105.41),
     {'1': 'V3', '2': 'LED_A'}, {'MPN': '1k 0402 1%'}),
    ('D1', 'Device:LED', 'red', 'LED_SMD:LED_0402_1005Metric', (180.34, 132.08),
     {'1': 'LED_K', '2': 'LED_A'}, {'MPN': 'led red 0402'}),
    # dual NPN with 4.7k base resistors; unit 1 drives reset_EN, unit 2 drives BOOT
    ('Q1', 'Transistor_BJT:UMH3N', 'UMH3N', FP + 'SOT-363_SC-70-6_NoSilk', [(215.9, 76.2), (215.9, 101.6)],
     {'1': 'RTS', '2': 'DTR', '6': 'reset_EN', '4': 'DTR', '5': 'RTS', '3': 'BOOT'},
     {'MPN': 'UMH3NTN', 'Manufacturer': 'ROHM'}),
    ('J2', 'Connector_Generic_MountingPin:Conn_01x08_MountingPin', 'Ambit FFC (FLIPPED)',
     FP + 'Molex_5034800800_1x08-1MP_P0.50mm_Horizontal', (256.54, 88.9),
     {'1': '#VBUS', '2': '~', '3': '~', '4': '#GND', '5': 'reset_EN', '6': 'Txd', '7': 'Rxd',
      '8': 'BOOT', 'MP': '#GND'}, {'MPN': '5034800800', 'Manufacturer': 'Molex'}),
]
# pins tied together with a wire instead of a label ('~' in the net map)
JOINS = [('J2', '1', '2'), ('J2', '3', '4')]
# PWR_FLAGs on the supply nets: (ref, pin, wire dx, wire dy, flag body direction)
FLAGS = [('J1', 'A4', 0, -5.08, 90), ('J1', 'A1', 7.62, 0, 270)]

NOTES = [
    ((22.86, 30.48), 'USB-C, OTG host <-> Ambit 8-pin 0.5mm FFC\nCH9102F enumerates as standard CDC-ACM.'),
    ((22.86, 116.84), 'CC: Rd 5.1k to GND '),
    ((93.218, 85.598), 'U2 optional'),
    ((165.1, 142.24), 'LED on ACT#: lit once the phone has enumerated the adapter.'),
]


# ---------------------------------------------------------------- emit helpers
def font(size=1.27):
    return ['effects', ['font', ['size', size, size]]]


def prop(key, val, x, y, hide=False, ang=0):
    p = ['property', Q(key), Q(val), ['at', fmt(x), fmt(y), ang], font()]
    if hide:
        p[-1].append(['hide', 'yes'])
    return p


def xform(X, Y, rot, px, py):
    """symbol coords (y up) -> sheet coords (y down) for an instance at X, Y with rotation rot (CCW)."""
    c, s = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[rot % 360]
    return X + px * c - py * s, Y - (px * s + py * c)


def instance(ref, lib_id, value, footprint, X, Y, rot, sym, fields, unit=1):
    key0 = ref if unit == 1 else '%s:%d' % (ref, unit)
    node = ['symbol', ['lib_id', Q(lib_id)], ['at', fmt(X), fmt(Y), rot], ['unit', unit],
            ['exclude_from_sim', 'no'], ['in_bom', 'yes'], ['on_board', 'yes'],
            ['dnp', 'no'], ['uuid', Q(uid('sym:' + key0))]]
    for p in find(sym, 'property'):
        key = p[1]
        at = find(p, 'at')[0]
        x, y = xform(X, Y, rot, float(at[1]), float(at[2]))
        hidden = any(isinstance(e, list) and find(e, 'hide') for e in find(p, 'effects'))
        if key == 'Reference':
            node.append(prop('Reference', ref, x, y, hidden))
        elif key == 'Value':
            node.append(prop('Value', value, x, y, hidden))
        elif key == 'Footprint':
            node.append(prop('Footprint', footprint, x, y, True))
        elif key in ('Datasheet', 'Description'):
            node.append(prop(key, p[2], x, y, True))
    for k, v in fields.items():
        node.append(prop(k, v, X, Y, True))
    for num in sorted(sym_pins(sym)):
        node.append(['pin', Q(num), ['uuid', Q(uid('pin:%s:%s' % (key0, num)))]])
    node.append(['instances', ['project', Q(NAME), ['path', Q('/' + ROOT_UUID), ['reference', Q(ref)], ['unit', unit]]]])
    return node


def label(net, x, y, ang):
    just = ['justify', 'left' if ang in (0, 90) else 'right', 'bottom']
    return ['label', Q(net), ['at', fmt(x), fmt(y), ang], ['effects', ['font', ['size', 1.27, 1.27]], just],
            ['uuid', Q(uid('lbl:%s:%s:%s' % (net, fmt(x), fmt(y))))]]


def wire(p1, p2):
    return ['wire', ['pts', ['xy', fmt(p1[0]), fmt(p1[1])], ['xy', fmt(p2[0]), fmt(p2[1])]],
            ['stroke', ['width', 0], ['type', 'default']],
            ['uuid', Q(uid('wire:%s,%s:%s,%s' % (fmt(p1[0]), fmt(p1[1]), fmt(p2[0]), fmt(p2[1]))))]]


# body direction (sheet, CCW degrees) of the power symbols at rotation 0
POWER_BODY = {'power:GND': 270, 'power:VBUS': 90, 'power:PWR_FLAG': 90}


def main():
    lib_ids = sorted({p[1] for p in PARTS} | {'power:GND', 'power:VBUS', 'power:PWR_FLAG'})
    syms = {lid: lib_symbol(lid) for lid in lib_ids}
    items, pwr_n = [], [0]

    def power(lib_id, x, y, away, key):
        pwr_n[0] += 1
        ref = ('#FLG%02d' if lib_id == 'power:PWR_FLAG' else '#PWR%02d') % pwr_n[0]
        rot = (away - POWER_BODY[lib_id]) % 360
        val = lib_id.split(':')[1]
        node = instance(ref, lib_id, val, '', x, y, rot, syms[lib_id], {})
        node[node.index(['uuid', Q(uid('sym:' + ref))])] = ['uuid', Q(uid('pwr:' + key))]
        items.append(node)

    units = [(p, xy, n) for p in PARTS for n, xy in enumerate(p[4] if isinstance(p[4], list) else [p[4]], 1)]
    for (ref, lib_id, value, footprint, _, nets, fields), (X, Y), unit in units:
        sym = syms[lib_id]
        items.append(instance(ref, lib_id, value, footprint, X, Y, 0, sym, fields, unit))
        pins = sym_pins(sym, unit)
        for num, net in nets.items():
            if num not in pins:
                continue
            px, py, ang = pins[num][0]
            x, y = xform(X, Y, 0, px, py)
            away = (ang + 180) % 360
            if net is None:
                items.append(['no_connect', ['at', fmt(x), fmt(y)], ['uuid', Q(uid('nc:%s:%s' % (ref, num)))]])
            elif net == '~':
                pass
            elif net.startswith('#'):
                power('power:' + net[1:], x, y, away, '%s:%s' % (ref, num))
            else:
                items.append(label(net, x, y, away))

        def pin_xy(num):
            px, py, _ = pins[num][0]
            return xform(X, Y, 0, px, py)

        for jref, a, b in JOINS:
            if jref == ref:
                items.append(wire(pin_xy(a), pin_xy(b)))
        for fref, fpin, dx, dy, body in FLAGS:
            if fref == ref:
                x, y = pin_xy(fpin)
                items.append(wire((x, y), (x + dx, y + dy)))
                power('power:PWR_FLAG', x + dx, y + dy, body, 'flag:%s:%s' % (ref, fpin))
    for (x, y), txt in NOTES:
        items.append(['text', Q(txt.replace('"', '\\"').replace('\n', '\\n')), ['exclude_from_sim', 'no'],
                      ['at', fmt(x), fmt(y), 0],
                      ['effects', ['font', ['size', 1.27, 1.27]], ['justify', 'left', 'bottom']],
                      ['uuid', Q(uid('txt:' + txt[:20]))]])

    sch = ['kicad_sch', ['version', 20260306], ['generator', Q('eeschema')], ['generator_version', Q('10.0')],
           ['uuid', Q(ROOT_UUID)], ['paper', Q('A4')],
           ['title_block', ['title', Q('Ambit USB-C adapter (CH9102F)')], ['date', Q('2026-12-17')],
            ['rev', Q('1.2')], ['comment', 1, Q('USB-C <-> Ambit FFC serial bridge')]],
           ['lib_symbols'] + [syms[k] for k in lib_ids]] + items + \
          [['sheet_instances', ['path', Q('/'), ['page', Q('1')]]], ['embedded_fonts', 'no']]
    out = os.path.join(PROJ, NAME + '.kicad_sch')
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(dump(sch) + '\n')
    print('wrote', out)


if __name__ == '__main__':
    main()

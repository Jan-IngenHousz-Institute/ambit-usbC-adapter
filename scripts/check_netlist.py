#!/usr/bin/env python3
"""Check the schematic netlist against the intended adapter pinout.

Usage:  python scripts/check_netlist.py [netlist.net]
Without an argument it exports the netlist with kicad-cli first.
Exit code 1 if any pin is on the wrong net.
"""
import os
import re
import subprocess
import sys
import tempfile

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KICAD_CLI = os.environ.get('KICAD_DIR', 'C:/Program Files/KiCad/10.0').replace('\\', '/') + '/bin/kicad-cli.exe'

EXPECTED = {
    # Ambit FFC, AmbitFlasher "FLIPPED" pinout (mirror of Ambit J1)
    'J2.1': 'VBUS', 'J2.2': 'VBUS', 'J2.3': 'GND', 'J2.4': 'GND', 'J2.5': 'reset_EN',
    'J2.6': 'Txd', 'J2.7': 'Rxd', 'J2.8': 'BOOT', 'J2.MP': 'GND',
    # CH9102F: UART crossed (RXD <- ESP Txd, TXD -> ESP Rxd), VIO tied to V3
    'U1.20': 'Txd', 'U1.21': 'Rxd', 'U1.19': 'RTS', 'U1.23': 'DTR', 'U1.10': 'LED_K',
    'U1.3': 'USB_D+', 'U1.4': 'USB_D-', 'U1.7': 'VBUS', 'U1.8': 'VBUS', 'U1.5': 'V3', 'U1.6': 'V3',
    'U1.2': 'GND', 'U1.25': 'GND',
    # USB-C plug, Rd on CC
    'J1.A1': 'GND', 'J1.A12': 'GND', 'J1.B1': 'GND', 'J1.B12': 'GND', 'J1.S1': 'GND',
    'J1.A4': 'VBUS', 'J1.A9': 'VBUS', 'J1.B4': 'VBUS', 'J1.B9': 'VBUS',
    'J1.A5': 'CC', 'J1.A6': 'USB_D+', 'J1.A7': 'USB_D-', 'J1.B5': None,
    'R1.1': 'CC', 'R1.2': 'GND',
    'U2.1': 'USB_D-', 'U2.3': 'USB_D+', 'U2.6': None, 'U2.4': None, 'U2.5': 'VBUS', 'U2.2': 'GND',
    # auto-reset (AmbitFlasher circuit)
    'R2.1': 'DTR', 'R2.2': 'Q1_B', 'Q1.1': 'Q1_B', 'Q1.2': 'RTS', 'Q1.3': 'reset_EN',
    'R3.1': 'RTS', 'R3.2': 'Q2_B', 'Q2.1': 'Q2_B', 'Q2.2': 'DTR', 'Q2.3': 'BOOT',
    # LED on ACT#
    'R4.1': 'V3', 'R4.2': 'LED_A', 'D1.2': 'LED_A', 'D1.1': 'LED_K',
    'C1.1': 'VBUS', 'C1.2': 'GND', 'C2.1': 'VBUS', 'C2.2': 'GND', 'C3.1': 'V3', 'C3.2': 'GND',
}


def read_nets(path):
    with open(path, encoding='utf-8') as f:
        text = re.sub(r'\s+', ' ', f.read())   # KiCad 10 writes one token per line
    where = {}
    for chunk in text.split('(net (code ')[1:]:
        name = re.search(r'\(name "([^"]*)"\)', chunk).group(1).lstrip('/')
        for ref, pin in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', chunk):
            where['%s.%s' % (ref, pin)] = None if name.startswith('unconnected-') else name
    return where


def main():
    if len(sys.argv) > 1:
        net = sys.argv[1]
    else:
        net = os.path.join(tempfile.gettempdir(), 'ambit-usbC-adapter.net')
        subprocess.run([KICAD_CLI, 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', net,
                        os.path.join(PROJ, 'ambit-usbC-adapter.kicad_sch')], check=True, capture_output=True)
    where = read_nets(net)
    bad = [(pin, want, where.get(pin, 'missing')) for pin, want in EXPECTED.items() if where.get(pin, 'missing') != want]
    for pin, want, got in bad:
        print('MISMATCH %-6s expected %-10s got %s' % (pin, want, got))
    print('%d pins checked, %d mismatches' % (len(EXPECTED), len(bad)))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()

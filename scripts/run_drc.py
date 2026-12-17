#!/usr/bin/env python3
"""Run KiCad DRC (with schematic parity) and print a compact summary.

Usage: python scripts/run_drc.py     -> exit code 1 if any error/warning remains
"""
import collections
import json
import os
import subprocess
import sys

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KICAD_CLI = os.environ.get('KICAD_DIR', 'C:/Program Files/KiCad/10.0').replace('\\', '/') + '/bin/kicad-cli.exe'
X0, Y0 = 150.0, 100.0


def where(item):
    return '%s @(%.2f,%.2f)' % (item['description'], item['pos']['x'] - X0, item['pos']['y'] - Y0)


def main():
    out = os.path.join(PROJ, 'fab', 'reports', 'drc.json')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run([KICAD_CLI, 'pcb', 'drc', '--format', 'json', '--severity-all', '--schematic-parity',
                    '-o', out, os.path.join(PROJ, 'ambit-usbC-adapter.kicad_pcb')], check=True, capture_output=True)
    d = json.load(open(out, encoding='utf-8'))
    total = 0
    for key in ('violations', 'unconnected_items', 'schematic_parity'):
        items = d.get(key, [])
        total += len(items)
        print('%-18s %3d  %s' % (key, len(items), dict(collections.Counter(x['type'] for x in items))))
        for x in items[:int(os.environ.get('DRC_SHOW', '80'))]:
            print('   %-28s %s | %s' % (x['type'], x['description'][:70], ' || '.join(where(i) for i in x['items'])))
    sys.exit(1 if total else 0)


if __name__ == '__main__':
    main()

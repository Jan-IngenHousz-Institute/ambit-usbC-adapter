#!/usr/bin/env python3
"""Export manufacturing / review outputs into fab/ with kicad-cli.

Usage: python scripts/export_fab.py
Produces: Gerbers + drill (zipped for upload), schematic PDF, BOM, assembly
drawing, placement file, STEP (for the case) and 3D renders.
ERC/DRC reports go to fab/reports/. Exit code 1 if ERC or DRC is not clean.
"""
import os
import shutil
import subprocess
import sys
import zipfile

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = 'ambit-usbC-adapter'
CLI = os.environ.get('KICAD_DIR', 'C:/Program Files/KiCad/10.0').replace('\\', '/') + '/bin/kicad-cli.exe'
SCH = os.path.join(PROJ, NAME + '.kicad_sch')
PCB = os.path.join(PROJ, NAME + '.kicad_pcb')
FAB = os.path.join(PROJ, 'fab')
GERBER_LAYERS = 'F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts'


def cli(*args):
    print('kicad-cli', ' '.join(a for a in args[:3]))
    return subprocess.run([CLI] + list(args), capture_output=True, text=True)


def main():
    reports = os.path.join(FAB, 'reports')
    gerber = os.path.join(FAB, 'gerber')
    shutil.rmtree(gerber, ignore_errors=True)
    os.makedirs(reports, exist_ok=True)
    os.makedirs(gerber, exist_ok=True)

    erc = cli('sch', 'erc', '--severity-all', '--exit-code-violations', '-o', os.path.join(reports, 'erc.rpt'), SCH)
    drc = cli('pcb', 'drc', '--severity-all', '--schematic-parity', '--exit-code-violations',
              '-o', os.path.join(reports, 'drc.rpt'), PCB)

    cli('pcb', 'export', 'gerbers', '--layers', GERBER_LAYERS, '--subtract-soldermask', '-o', gerber + '/', PCB)
    cli('pcb', 'export', 'drill', '--format', 'excellon', '--excellon-separate-th', '--generate-map',
        '--map-format', 'pdf', '-o', gerber + '/', PCB)
    zpath = os.path.join(FAB, NAME + '-gerbers.zip')
    with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(gerber)):
            z.write(os.path.join(gerber, f), f)

    cli('sch', 'export', 'pdf', '-o', os.path.join(FAB, NAME + '-schematic.pdf'), SCH)
    cli('sch', 'export', 'bom', '-o', os.path.join(FAB, NAME + '-bom.csv'),
        '--fields', 'Reference,Value,Footprint,MPN,Manufacturer,LCSC,Alt,${QUANTITY}',
        '--labels', 'Refs,Value,Footprint,MPN,Manufacturer,LCSC,Alternative,Qty',
        '--group-by', 'Value,Footprint,MPN', SCH)
    cli('pcb', 'export', 'pdf', '--mode-single', '--layers', 'F.Fab,F.SilkS,Edge.Cuts', '--ibt', '--ev',
        '-o', os.path.join(FAB, NAME + '-assembly-top.pdf'), PCB)
    cli('pcb', 'export', 'pos', '--side', 'front', '--format', 'csv', '--units', 'mm',
        '-o', os.path.join(FAB, NAME + '-pos.csv'), PCB)
    cli('pcb', 'export', 'step', '--subst-models', '--force', '-o', os.path.join(FAB, NAME + '.step'), PCB)
    cli('pcb', 'render', '-o', os.path.join(FAB, NAME + '-top.png'), '--side', 'top', '-w', '800', '-h', '1500',
        '--zoom', '0.55', '--pan', '0,-5,0', '--background', 'opaque', '--quality', 'high', PCB)
    cli('pcb', 'render', '-o', os.path.join(FAB, NAME + '-iso.png'), '-w', '1400', '-h', '1000', '--zoom', '0.9',
        '--rotate', '305,0,30', '--perspective', '--background', 'opaque', '--quality', 'high', PCB)

    print('ERC exit %d, DRC exit %d' % (erc.returncode, drc.returncode))
    print(open(os.path.join(reports, 'erc.rpt'), encoding='utf-8').read().strip().splitlines()[-1])
    print([l for l in open(os.path.join(reports, 'drc.rpt'), encoding='utf-8').read().splitlines()
           if l.startswith('**')])
    sys.exit(1 if erc.returncode or drc.returncode else 0)


if __name__ == '__main__':
    main()

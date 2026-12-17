#!/usr/bin/env python3
"""Rasterise board layers to PNG with a board-local mm grid (layout review aid).

Usage: python scripts/render_pcb.py OUT.png LAYER[,LAYER...] [dpi]
Needs PyMuPDF (fitz). Grid origin = board centre line / plug shoulder edge.
"""
import os
import subprocess
import sys
import tempfile

import fitz

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KICAD_CLI = os.environ.get('KICAD_DIR', 'C:/Program Files/KiCad/10.0').replace('\\', '/') + '/bin/kicad-cli.exe'
X0, Y0 = 150.0, 100.0
XMIN, XMAX, YMIN, YMAX = -9.5, 9.5, -2.0, 27.0
PT = 72 / 25.4


def main():
    out, layers = sys.argv[1], sys.argv[2]
    dpi = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
    pdf = os.path.join(tempfile.gettempdir(), 'ambit_render.pdf')
    subprocess.run([KICAD_CLI, 'pcb', 'export', 'pdf', '--mode-single', '--layers', layers, '--drill-shape-opt', '2',
                    '-o', pdf, os.path.join(PROJ, 'ambit-usbC-adapter.kicad_pcb')], check=True, capture_output=True)
    doc = fitz.open(pdf)
    page = doc[0]

    def p(x, y):
        return fitz.Point((X0 + x) * PT, (Y0 + y) * PT)

    for i in range(int(XMIN), int(XMAX) + 1):
        page.draw_line(p(i, YMIN), p(i, YMAX), color=(0.6, 0.6, 0.6) if i % 5 else (0.2, 0.6, 0.2), width=0.05)
        if i % 5 == 0:
            page.insert_text(p(i + 0.1, YMIN + 0.8), str(i), fontsize=2, color=(0.1, 0.5, 0.1))
    for j in range(int(YMIN), int(YMAX) + 1):
        page.draw_line(p(XMIN, j), p(XMAX, j), color=(0.6, 0.6, 0.6) if j % 5 else (0.2, 0.6, 0.2), width=0.05)
        if j % 5 == 0:
            page.insert_text(p(XMIN + 0.1, j - 0.1), str(j), fontsize=2, color=(0.1, 0.5, 0.1))
    clip = fitz.Rect(p(XMIN, YMIN), p(XMAX, YMAX))
    page.get_pixmap(dpi=dpi, clip=clip).save(out)
    print('saved', out)


if __name__ == '__main__':
    main()

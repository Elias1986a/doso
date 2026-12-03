#!/usr/bin/env python3
"""Print the track widths of the power nets on the routed board: narrowest, and how much of the length is
at least 0.5 mm wide. Run with KiCad's Python."""
import os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import gen_pcb as P
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(P.BOARD_DIR, 'doso-main-board.kicad_pcb')
board = pcbnew.LoadBoard(path)
tot = collections.defaultdict(float); wide = collections.defaultdict(float); mn = {}; mx = {}
for t in board.GetTracks():
    n = t.GetNetname()
    if t.Type() != pcbnew.PCB_TRACE_T or n not in P.RULES['power_nets']: continue
    w = round(pcbnew.ToMM(t.GetWidth()), 3); L = pcbnew.ToMM(t.GetLength())
    tot[n] += L; mn[n] = min(w, mn.get(n, 9)); mx[n] = max(w, mx.get(n, 0))
    if w >= 0.5: wide[n] += L
print('net          narrowest  widest  length  share at 0.5 mm or more')
for n in sorted(tot): print(f'{n:<12} {mn[n]:>8.2f} {mx[n]:>7.2f} {tot[n]:>6.0f}mm {100 * wide[n] / tot[n]:>5.0f}%')

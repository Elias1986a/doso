#!/usr/bin/env python3
"""Tidy the routed Doso main board: remove track stubs that lead nowhere (escape stubs of pins whose
connection was never completed), then refill the zones. Run with KiCad's Python."""
import os, sys
import pcbnew
path = sys.argv[1] if len(sys.argv) > 1 else os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'doso-main-board.kicad_pcb'))
removed = 0
for _ in range(12):                       # a stub can be several segments long: peel from the free end, one layer per pass
    board = pcbnew.LoadBoard(path)        # a fresh copy each pass: removing items upsets the live connectivity data
    board.BuildConnectivity()
    conn = board.GetConnectivity()
    dead = [t for t in board.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T and conn.TestTrackEndpointDangling(t, True)]
    if not dead: break
    for t in dead: board.Delete(t)
    removed += len(dead)
    pcbnew.SaveBoard(path, board)
board = pcbnew.LoadBoard(path)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(path, board)
print('dangling track segments removed:', removed)

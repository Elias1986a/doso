#!/usr/bin/env python3
"""Hand the board to Freerouting for everything the staged router has not locked, and take the result back.

  freeroute.py export   write ../doso-main-board.dsn (Specctra design) from the board
  freeroute.py import   read ../doso-main-board.ses (Specctra session) into the board

Run with KiCad's Python. build_pcb.sh runs Freerouting itself between the two calls.
Tracks and vias laid by route.py --stage power are locked, so they go out as fixed wiring.
"""
import os, sys
import pcbnew
base = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'doso-main-board'))
board = pcbnew.LoadBoard(base + '.kicad_pcb')
if sys.argv[1] == 'export':
    ok = pcbnew.ExportSpecctraDSN(board, base + '.dsn')
    print('DSN exported:', ok)
else:
    before = len(board.GetTracks())
    ok = pcbnew.ImportSpecctraSES(board, base + '.ses')
    pcbnew.SaveBoard(base + '.kicad_pcb', board)
    print('SES imported:', ok, '- tracks and vias', before, '->', len(board.GetTracks()))

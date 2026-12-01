#!/usr/bin/env python3
"""Refill every copper zone of the Doso main board and save it. Run with KiCad's Python."""
import os, sys
import pcbnew
path = sys.argv[1] if len(sys.argv) > 1 else os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'doso-main-board.kicad_pcb'))
board = pcbnew.LoadBoard(path)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(path, board)
print('zones filled:', len(board.Zones()))

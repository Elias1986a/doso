#!/bin/bash
# Renders and placement drawings of the Doso main board, into ../drawings.
set -e
cd "$(dirname "$0")"
KICAD_CLI="${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}"
command -v "$KICAD_CLI" >/dev/null || KICAD_CLI=kicad-cli
B=../doso-main-board.kicad_pcb
mkdir -p ../drawings
"$KICAD_CLI" pcb render --side top --width 1600 --height 1440 -o ../drawings/render-front.png $B 2>&1 | tail -1
"$KICAD_CLI" pcb render --side bottom --width 1600 --height 1440 -o ../drawings/render-rear.png $B 2>&1 | tail -1
# placement: rear seen from the rear (mirrored), and front
"$KICAD_CLI" pcb export pdf --layers "B.Fab,B.SilkS,Edge.Cuts" --mirror --mode-single --black-and-white -o ../drawings/placement-rear.pdf $B 2>&1 | tail -1
"$KICAD_CLI" pcb export pdf --layers "F.Fab,F.SilkS,Dwgs.User,Edge.Cuts" --mode-single --black-and-white -o ../drawings/placement-front.pdf $B 2>&1 | tail -1
"$KICAD_CLI" pcb export pdf --layers "F.Cu,B.Cu,Edge.Cuts" --mode-single -o ../drawings/copper-outer.pdf $B 2>&1 | tail -1
"$KICAD_CLI" pcb export pdf --layers "In2.Cu,In3.Cu,Edge.Cuts" --mode-single -o ../drawings/copper-inner.pdf $B 2>&1 | tail -1

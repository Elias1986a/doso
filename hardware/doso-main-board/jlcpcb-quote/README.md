# Doso main board: JLCPCB comparison (not submitted)

A second opinion on price, prepared 2026-12-01. Nothing here has been uploaded to JLCPCB. The PCBWay
request in `../pcbway-order/` is the live one.

## What JLCPCB's site showed

- Bare boards, 94 x 90 mm, 4 layers, 5 pieces, ENIG: **25.60 USD** (8.00 special offer + 17.60 for ENIG), plus
  25.51 USD UPS shipping with duties prepaid. PCBWay's page showed 62.04 USD for the same boards.
  The size and layer count were passed in the page address; the price is consistent with a 4-layer offer but
  the layer selection was not re-read from the form.
- Assembly was not priced: that needs the files uploaded from a signed-in account.

## Parts: 59 BOM lines checked against JLCPCB's parts catalogue

- 34 lines: the exact part number, in stock.
- 12 lines: the exact part number is in the catalogue but with no stock today (pre-order, or a variant to check).
- 13 lines: not found, only a different part offered, or the search could not be read. These need a decision.

The per-line result is the last column of `doso-main-board-v1.0-jlc-bom.csv`.

## Files

- `doso-main-board-v1.0-jlc-bom.csv`: JLCPCB's BOM layout (Comment, Designator, Footprint, LCSC Part #) plus
  the maker's part number and the catalogue result.
- `doso-main-board-v1.0-jlc-cpl.csv`: placement file in JLCPCB's layout. Rotations are KiCad's and have NOT
  been corrected for JLCPCB's own rotation conventions; their preview has to be checked part by part.
- The Gerber zip is the same one as in `../pcbway-order/`.

## Before using this

- Parts are on both sides plus through-hole, which is JLCPCB's "Standard" assembly, not the cheaper "Economic" one.
- Every item in ../pcbway-order/ORDER-PCBWAY.md section 3 applies here too.

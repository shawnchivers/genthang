# GenThang L3-S7 case, revision 7 (S7-BIO-7-DB9-SUPPORT)

A two-part screw-fastened biomechanical case for the **68 x 60 mm L3-S7**
dual-DB9 line-out carrier with a bare Tang Nano 20K. It does not fit the older
100 x 70 mm L3, O1, S6 or L4 boards.

**Download:** [L3-S7-case-rev7-print-pack.zip](L3-S7-case-rev7-print-pack.zip)
(7.1 MB; verify with [SHA256SUMS](SHA256SUMS))

![Revision 7 CAD preview](preview.png)

## What is in the pack

- Base and cover STL files for printing, plus STEP files for CAD.
- A four-case layout for a 256 mm print bed.
- A cropped M3 screw-fit test piece. Print it first.
- An assembly STEP file, the fit report, CAD previews, the full README,
  the generator and tests, and checksums.

## Hardware

| Qty | Part | Use |
|---:|---|---|
| 4 | M2.5 x 6 mm pan/button-head machine screw (head max 4.8 mm dia x 1.8 mm) | PCB to base |
| 4 | M3 x 16 mm pan/button-head machine screw (head max 6.0 mm dia x 2.4 mm) | Base to cover, from underneath |
| 4 | Optional 10 mm round adhesive rubber foot, about 2 mm thick | Underside, covering the M3 screw recesses |

No nuts, heat-set inserts or glue are needed. The screws form threads in
printed pilot holes; use ordinary metric machine screws, not countersunk or
coarse self-tapping screws.

## Features

- Raised rear lettering: **Gen Thang**, with **Charlotte, NC** beneath.
- Chamfered locating lips align the halves.
- Each DB9 port is supported in every loading direction: a D-shaped shield seat
  and close-fitting post holes split at the connector centre line, plus a
  full-width rib under the PCB front edge.

## Print

PETG, 0.4 mm nozzle, 0.20 mm layers, 4 walls, 5 top/bottom layers and
15-20% infill are a good starting point. Print at 100% scale in the supplied
orientations, with supports off. See the README inside the pack for full
print, assembly and fit details.

**Status:** CAD-checked prototype. Physical fit, screw strength and
closed-case temperature have not been tested. Print one complete case before
printing a batch.

Source: `shawnchivers/genthang-hw` commit `1730435`,
`dual-db9-lineout-s7-pcb/case-v7`.

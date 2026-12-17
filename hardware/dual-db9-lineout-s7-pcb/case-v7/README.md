# L3-S7 branded screw-fastened biomechanical case, revision 7

**S7-BIO-7-DB9-SHIELD-CLEARANCE retains the screw closure with screws into printed
blind pilot holes. No captive nuts, heat-set inserts, glue or snap hooks.**
The carrier is independently screwed to the base; removing the cover does not
release the PCB.

For the [68 x 60 mm L3-S7 board](../README.md), specified Ckmtw DB9 connectors,
Kinghelm 8.5 mm sockets, SJ1-3523N jack and bare Tang Nano 20K. Not the older
100 x 70 mm L3, O1, S6 or L4. No PCB drilling or board revision is required.

This revision is **CAD-checked, not physically fit- or torque-qualified**.
The previous shield-seat version is preserved in [case-v6](https://github.com/shawnchivers/genthang-hw/tree/main/dual-db9-lineout-s7-pcb/case-v6). Print the
screw-fit coupon and one complete case before producing a batch.

![Actual CAD preview](preview.png)

## DB9 support

Each controller port is now held in every direction it is normally loaded:

| Load | What resists it |
|---|---|
| Plug pulled out (forward) | DB9 flange against the 1.15 mm front backing wall |
| Cable pushed down / nose levered down | New full-width rib under the PCB front edge, plus the lower half of the shield seat and post openings |
| Cable pushed up | Upper half of the shield seat and post openings in the cover |
| Cable pushed sideways | The two steel hex posts in close round openings (0.2 mm worst-case radial play) |
| Plug pushed in (rearward) | Connector solder joints and boardlocks into the screwed PCB, rated for the connector's 25 N maximum insertion force |

The front PCB mounting holes are **15.5 mm behind the DB9 edge**, so previously
the connectors sat on an unsupported PCB overhang. The new **4 mm tall rib**
runs under the PCB from the front wall to y = 6.5 mm, across x = 1 to 67 mm.
It contacts the PCB underside and stops **1 mm in front of the first solder
tails** (y = 7.53 mm). It prints as part of the base floor, without supports.

No roof caps or rear stops are used; the case interior above the board is
unchanged from revision 6.

### Shield clearance correction

The front opening now clears a **19 x 9.4 mm rectangular envelope** around
each trapezoidal metal shield, through the full front wall and decorative
flare. This replaces the tight tapered seat, which could interfere with a
flared shield when lowering the cover. The mounting-post openings, PCB
support rib, screws and flange backing wall remain unchanged. Regenerate
and use the corrected matching base and cover; do not scale the old parts.
The regression checks an independent **18.4 x 8.8 mm** shield envelope
through board insertion and cover removal. Physical fit still needs checking.

![Bare front wall showing the shield and mounting-post openings](db9-preview.png)

This revision removes the added internal roof caps and rear stops. It follows
the [original biomech case](../../dual-db9-biomech-case/README.md): the metal
shield passes through a straight-sided front opening and its flange stops
against the thin backing wall. Unlike that case, no forward board slide is
required. The **front seam steps up to the DB9 centre line, 14.275 mm above
the bed**, splitting the shield and round mounting-post openings between the
two halves. Elsewhere the existing low seam and locating lips are retained.
There are still only two printed parts.

- Backing wall: **1.15 mm thick**, with **0.2 mm nominal flange clearance**.
  The wall limits forward movement at the flange; this is not a rear body clamp.
- Shield aperture: **19 x 9.4 mm**, without tapered walls or rounded corners
  encroaching on the metal shield. Sideways location comes from the hex posts.
- The nominal electronics model reuses the original generator's
  **10-degree taper**. The Ckmtw drawing confirms the overall dimensions but
  does not specify that taper or corner radius; these remain fit assumptions,
  not manufacturer-certified exact geometry. The additional regression uses
  an independent rectangular envelope rather than relying on that silhouette.
- **6.3 mm round post openings** (reduced from 7.4 mm) fit any rotation of the
  installed 4.75 mm hex posts with **0.2 mm worst-case radial play**, including
  the drawing's pitch tolerance. Printed holes often come out undersized; if a
  post binds, ream the opening slightly rather than forcing the cover.
- The front seam and its return step retain **0.3 mm clearance**. Board insertion
  and cover removal are checked vertically; do not force a tight shield fit.

## Locating lip

![Enlarged seam cutaway: orange base lip inside dark cover recess](alignment-preview.png)

The orange feature in the cutaway is part of the base, not an extra printed
piece. Four locating rails run along both side walls and the two rear wall
sections beside the audio opening. They stop short of the screw posts and
front DB9 openings. No exterior dimensions or screw lengths change.

- Rails are **1.2 mm thick**, projecting **2.3 mm above the base seam** for
  **2.0 mm engagement** above the cover seam.
- Matching open-bottom cover recesses have **0.3 mm clearance per side** and
  **0.3 mm clearance above the tips**. The tips have a **0.3 mm lead-in chamfer**.
- The rail roots flare inward at a printable slope; receiver walls retain
  **1.7 mm minimum thickness**. Both parts keep their existing print orientations.
- The side recess ends register fore/aft movement as well as the side walls
  registering left/right movement. The screws still provide closure force.
  There are no snaps or undercuts; the cover lifts straight up.
- The original **0.3 mm exterior seam gap** and screw-post hard stops remain.
  Do not force the seam fully shut or clamp the lip tips against the recess roofs.

Use the matching revision 7 base and cover together. Print one set first:
clearance is CAD-checked, not qualified for every printer, filament or shrinkage.
Remove seam burrs and elephant's foot; the halves should locate without force.
The existing screw-test coupon only checks the screws, not the new lip fit.

## Files

- [Complete print pack](L3-S7-biomech-print-pack.zip): individual STL/STEP parts,
  assembly STEP, four-case layout, preview, report, checksums and generator/tests.
- [Base STL](L3-S7-biomech-base.stl) and
  [cover STL](L3-S7-biomech-cover.stl): print one of each.
- [Screw-test base](L3-S7-biomech-screw-test-base.stl) and
  [screw-test cover](L3-S7-biomech-screw-test-cover.stl): cropped sections of
  an actual M3 closure post; print these first to check thread-forming fit.
- [Base STEP](L3-S7-biomech-base.step) /
  [cover STEP](L3-S7-biomech-cover.step).
- [Assembly STEP](L3-S7-biomech-assembly.step): nominal electronics and all
  eight screws; inspection only, not a printable assembly.
- [Four-case 256 mm layout](L3-S7-biomech-4-cases-256mm.stl): four complete
  sets, eight disconnected printable bodies.
- [Fit/mesh report](fit-report.json) and [checksums](SHA256SUMS).

Use both halves from this revision; verify the report revision is
`S7-BIO-7-DB9-SHIELD-CLEARANCE`. Filenames match the previous version but live in this
separate directory. The exterior styling, board mounts and screw dimensions
are retained.

## Retained revision 4 features

- Raised rear lettering: **Gen Thang**, with smaller **Charlotte, NC** beneath,
  above the audio opening. Letters project 0.4 mm from the rear wall.
- Keep the original threaded DB9 posts installed; the revision 4/5 roof caps
  and rear stops have been removed in favour of front shield seats.
- Four **10 mm diameter, approximately 2 mm thick adhesive rubber feet** fit
  on the existing flat underside over the M3 screw recesses. Centres are
  1.7 mm inward from the screw axes; this keeps the entire foot inside the
  existing outline while covering the 6.4 mm head pocket. There are no foot
  recesses: the flat adhesive land is approximately 46 mm2 per foot.
  Install feet after tightening screws; peel them off for screw access.
  Feet are purchased separately and not part of the printable mesh.

## Hardware

| Qty | Hardware | Purpose |
|---:|---|---|
| 4 | M2.5 x 6 mm pan/button-head screws, head no larger than 4.8 mm diameter x 1.8 mm tall | PCB into base, from above |
| 4 | M3 x 16 mm pan/button-head screws, head no larger than 6.0 mm diameter x 2.4 mm tall | Base into cover, from underneath |

Lengths are measured **under the head**. These dimensions refer to ordinary
metric machine screws forming threads in plastic; do not substitute a coarse
self-tapper just because its nominal diameter is similar. No countersunk screws.
Tall socket-cap heads may not fit. Do not use longer screws without checking
tip clearance.

- PCB pilots: **2.1 mm diameter**, blind bottom 1.2 mm above the bed.
  M2.5 x 6 gives **4.4 mm** engagement and **0.8 mm** tip clearance.
- Cover pilots: **2.5 mm diameter**, 10.3 mm deep.
  M3 x 16 gives **8.3 mm** engagement and **2.0 mm** tip clearance.
- Base M3 clearance holes: **3.4 mm**. Underside head pockets:
  **6.4 mm diameter x 2.6 mm deep**.
- The four M3 post pairs meet at the seam and act as hard stops, so tightening
  the case does not clamp the Nano or rely on the PCB as a spacer.

Pilot diameters are starting points, not guaranteed fits for every printer,
filament and screw. Try the cropped M3 test first. If excessively tight, adjust
the pilot parameter and regenerate; do not force a screw until a boss splits.
Avoid power drivers and frequent disassembly: plastic threads wear.

## Print

- Millimetres, **100% scale**. Assembled envelope: **84 x 69 x 34 mm**.
  Raised rear text adds 0.4 mm to the depth. The base is 14.275 mm high at the
  front seam, 12.3 mm at the lips and 10.3 mm at the closure posts. The cover is exported upside
  down, roof on the bed; its screw posts point up.
- PETG, 0.4 mm nozzle, 0.20 mm layers, 4 walls, 5 top/bottom layers and 15-20%
  infill are a starting point. Keep the small screw bosses solid in the slicer.
- Supports are intended to be off for the shell. Rear lettering has a deliberate
  0.4 mm cantilever; inspect its layer preview and test your printer's ability
  to resolve the smaller 3 mm text. The mesh report separately budgets the
  measured steep overhang area of these letters, not other shell geometry.
  The underside head pockets leave a short
  **1.5 mm radial annular bridge** where they meet the M3 clearance bore.
  Inspect layer preview and the mesh report; support-free printing is not yet
  physically qualified.
- Do not auto-orient, mirror, globally scale or print the assembly STEP.
  Remove elephant's foot from screw bores and the seam.
- Retains the alien-mouth DB9 surrounds, recessed spine and open roof/side
  ventilation. No cosmetic geometry substitutes for actual air openings.

### Four cases on a 256 mm bed

The batch STL uses **two columns of three parts plus a rotated column of two**.
This accommodates the wider screw bosses while retaining at least **3 mm part
spacing** and **5 mm bed-edge clearance**. It contains four bases and four
covers, all on the bed and already in their printing orientation.

Keep the supplied arrangement, 100% scale, normal layer-by-layer printing.
Do not use sequential/by-object printing: the 3 mm spacing is not printhead
clearance. Recheck skirt/brim, purge lines, exclusion zones and slicer preview.

## Assembly

1. Disconnect power, pads and all cables. Put the microSD in the Nano before
   assembling; it is on the underside.
2. Seat the populated carrier on the four base standoffs. Keep the DB9 factory
   threaded mounting posts installed. Their lower halves and the shields settle
   into the open-topped front seats; the cover completes the openings.
3. Fit the four **M2.5 x 6** screws through the existing 2.7 mm PCB holes into
   the base. Start all four loosely, then tighten gently by hand. Ensure the
   screw heads clear components and the PCB is flat.
4. Fit the cover vertically over the USB-C, HDMI, DB9 and audio openings.
   Guide the chamfered lip tips into their matching recesses without forcing.
   There are no hooks to flex and no tall posts bearing on the PCB.
5. Hold the halves together, turn the case over, and fit four **M3 x 16**
   screws from the recessed underside holes into the cover's blind pilots.
   Start all four before gently snugging them in a diagonal pattern. Stop at
   seating; no torque value has been physically established.
6. Confirm the seams remain even, nothing rattles, and the screws do not
   protrude. Test actual cable engagement, both controllers and both audio
   channels, then check closed-case temperature during sustained use.
7. Clean the four underside adhesive lands and apply the 10 mm rubber feet,
    slightly inward from the screw axes as described above.

To open, disconnect everything, remove the four underside M3 screws, and lift
the cover straight up. The PCB remains secured by its four separate M2.5 screws.
Back a screw gently until it finds the old thread when reassembling; repeatedly
cutting a new thread weakens the plastic. Never pry through vents or against PCB.

## Fit limits and validation

- DB9 centres 34 mm; nominal straight boots up to 32 x 16 mm leave 2 mm between
  boots. The front backing leaves 4.65 mm of the nominal DB9 nose exposed.
- The factory hex posts are modeled at 24.99 +/-0.3 mm pitch, maximum 4.85 mm
  across flats and 4.9 mm projection, with 0.15 mm radial fitting clearance.
  The 6.3 mm round openings split at the raised front seam for vertical assembly.
- Nominal cable boots: USB-C 13 x 7.5 mm, HDMI 21 x 11.5 mm, audio 10 mm diameter.
  Oversized/right-angle cables and altered connector parts are not qualified.
- Nano underside 11.04 mm above carrier component face; bare Nano only.
  Solder tails have 0.8 mm nominal floor clearance. MicroSD/buttons/test contacts
  require opening the case.
- Audio is line-out, not headphone drive. Connect/disconnect controllers only
  while unpowered.

The report checks native PCB/parts, screw envelopes and access, engagement and
blind-hole tip clearance, support/closure contacts, DB9 posts, all five cable
paths, sampled board insertion/cover removal, airflow and valid exported meshes.
Intentional thread-forming engagement is not treated as an unwanted collision.
The tests also independently probe actual blind bores and reject insufficient
engagement, blocked drivers or overlong screws.

These are geometric checks, not physical thread strength, fit, torque, fatigue
or thermal certification. The M3 coupon does not qualify the M2.5 PCB threads.

## Rebuild

Requires the full hardware checkout, native KiCad Python environment, CadQuery,
numpy, trimesh, VTK and Pillow. Existing component envelopes/helpers are reused;
the print ZIP alone is not a standalone CAD development environment.

From the hardware checkout root:

```sh
PYTHONPATH="$HOME/.local/share/genthang-cad-pylib" \
  bash cad-python dual-db9-lineout-s7-pcb/case-v7/build_case.py
cd dual-db9-lineout-s7-pcb/case-v7
PYTHONPATH="$HOME/.local/share/genthang-cad-pylib" \
  bash ../../cad-python -m unittest -v test_case
sha256sum --quiet -c SHA256SUMS
```

Changing the PCB, connector stack, screw dimensions or shell requires regenerating
and revalidating all outputs. The report hashes its input geometry and native PCB.

# MesoShatter 3U mechanical placement — 2026-12-13

This is an editable KiCad placement and mechanical proposal. It is **unrouted**,
and must not be sent for PCB fabrication or faceplate machining yet.

## Geometry and mounting

| Item | Proposed geometry |
| --- | --- |
| Carrier PCB | 168 × 108 × 1.6 mm |
| Faceplate | 34 HP; 172.38 × 128.5 × 3 mm |
| PCB position behind panel | Centred; 2.19 mm side margins, 10.25 mm top/bottom margins |
| PCB front to faceplate rear | 10 mm nominal, established by pot/jack shoulders |
| Faceplate front | 13 mm above PCB front |
| Front components | Eight pots, fifteen jacks, two LEDs, two buttons, two toggles |
| Rear components | Seed module, sockets, power connector, USB, microSD, all support circuitry |

Doepfer specifies a 128.5 mm faceplate height and a 5.08 mm HP grid. A 108 mm
carrier leaves space for typical Eurorack rails; the target case's rail profile
and rear depth still need physical confirmation. The PCB's four relocated corner
slots are optional support points, not the rail mounting holes. Pots and jacks
secure the board to the faceplate with nuts; four independent panel holes secure
the module to the rails.

## Parts and the 3 mm faceplate

The supplied source BOM lists **RV09AF-40-25K-B10K-0085** pots. Their unthreaded
plastic shaft does not provide the requested nut mounting. The draft instead
uses **Alpha RD901F-40-15F-B10K-00D**, a threaded M7, 10k linear vertical pot.
All eight PCB footprints and schematic component values/footprint assignments
were updated. Signal pins 1/2/3 retain their original nets; the unused chassis
pads on the original footprint were replaced by the new pot's mounting slots.
The original custom symbol library identifiers remain for electrical continuity.
Confirm the exact shaft/knob variant and nut dimensions before ordering.

The BOM's **WQP-WQP518MA** mono and **WQP-WQP419GR** stereo jacks remain. The
mono jack's documented shoulder height is 10 mm and thread length is 4.5 mm;
the stereo model is represented by the same nominal mounting envelope, pending
confirmation against its vendor drawing or a physical sample.

A plain 3 mm panel leaves only 1.5 mm of exposed jack thread. The proposed panel
therefore has **front-side Ø12 mm × 1 mm deep counterbores** at all jack holes,
with Ø6.2 mm through holes. This leaves a 2 mm web and nominally 2.5 mm of thread
above the nut seating surface. Use thin M6 hex nuts without additional washers;
verify the actual thread, nut thickness and driver diameter before machining.
Rear-side counterbores alone would not increase exposed thread with the PCB
spacing held at 10 mm. Pots use Ø7.2 mm holes; their nominal 5 mm bushing leaves
2 mm of exposed thread through the unrecessed panel. Confirm washer/nut stack.

The front has no support ICs, electrolytic capacitors, power header or Seed that
can hit the panel. Control shafts and actuators are intended to pass through
their own apertures. SW1/SW2 are changed to **E-Switch TL1105KF250Q**, the same
6 × 6 mm electrical/terminal pattern with a 13.5 mm actuator height and 0.25 mm
travel. It projects nominally 0.5 mm beyond the panel, within the jack thread
height. The existing footprint/electrical connections are retained. Confirm
finger access and travel on a physical sample; Ø6.2 mm panel holes are proposed.
The LED footprint origins were offset so that their actual lens axes, rather
than their first pins, align with the panel holes. Mount LED lens tips flush
with the panel front using appropriate lead spacers; the 3D model elevation is
nominal and the spacer lengths need confirmation. The front render shows the
underlying board and controls, without a faceplate, knobs or mounting nuts.

## Seed placement and 3D models

The complete A1 footprint was flipped to B.Cu, including pad numbering and
silkscreen, rather than merely moving its graphic. The forty pad nets are
unchanged. A roughly 51 × 18 mm area is reserved around the module, and the
placement avoids front-control drill pads. Nominal rear socket height is 8.5 mm;
select and verify actual headers/socket engagement and module-to-carrier clearance.

The Seed render uses Daisy's actual **ES_Daisy_Seed3_Rev5.step** model, downloaded
from its hardware documentation, with a mounting transform to the existing
40-pin carrier footprint and a separate simplified socket model. Daisy documents
Seed3 as pin-compatible with the original Seed footprint. Verify USB orientation,
pin-1 marking and connector access on the actual assembly before release.
Pots, jacks, power header and switches use locally generated **simplified
mechanical envelopes**; they are not certified vendor models. Existing library
models are retained for the support electronics. USB and SD are on the rear and
require access from inside the case; no front-panel USB/SD apertures are proposed.

## Validation and remaining work

- 139 component footprints retained: 29 front controls and 110 rear components.
- Every originally connected footprint pad retains the same net name.
- KiCad schematic parity: **0 issues** after the pot and button substitutions.
- KiCad DRC: **no pad shorts, pad clearance errors, hole collisions, copper-edge
  clearance errors, or overlapping courtyards** in this placement.
- Eight library warnings remain: five inherited references to the missing
  `shnsly` library (mounting slots / QR footprint) and three inherited fiducial
  differences from the installed library. Their embedded board geometry exists.
- **296 unconnected items remain.** The original 1,119 track/via objects and two
  copper zones were removed because the moved/flipped footprints invalidate them.
  Rebuild routing and planes, then perform full DRC, ERC, electrical review,
  silkscreen cleanup and mechanical fit checks before fabrication.

The checks apply to this placement, not to a finished electrically connected
board. Rear component placement is preliminary; refine analog/digital routing,
decoupling and connector access during routing.

## Review files

- `MesoShatter-3U-front.png`: front board render.
- `MesoShatter-3U-rear.png`: rear board render.
- `MesoShatter-3U-angle.png`: oblique front view showing the control heights.
- `faceplate-front.svg`: proposed panel face and hole pattern, in millimetres.
- `mechanical-drawing.svg`: panel/PCB relationship and jack mounting section.
- `faceplate-draft.dxf`: panel outline, through cuts and front counterbore layer.
- `faceplate-hole-schedule.csv`: hole centres measured right/down from panel top left.
- `placement.csv`: KiCad component positions; `drc.json`: full check results.

`scripts/layout_3u.py` reproduces the placement from the preserved original board
using KiCad's bundled Python. It overwrites the PCB and deliberately removes all
routing. **Do not run it after starting manual layout/routing work.**
`scripts/draw_3u_panel.py` regenerates the panel drawings from the control centres.

## Sources

- [User-supplied original BOM](https://daisy.nyc3.cdn.digitaloceanspaces.com/products/seed-3-euro/Seed3-DevKit-Eurorack_Rev3-bom.csv)
- [Doepfer construction dimensions](https://doepfer.de/a100_man/a100m_e.htm)
- [Alpha RV09 family drawing, showing original unthreaded and threaded variants](https://www.limpulsion.fr/upload/docs/ALPHA_RV09.PDF)
- [Alpha RD901F datasheet](https://www.mouser.com/datasheet/3/140/1/RD901F.pdf)
- [E-Switch TL1105 family dimensions, K = 13.5 mm](https://www.mouser.com/datasheet/2/140/TL1105-1710019.pdf)
- [QingPu jack mounting dimensions](https://www.exploding-shed.com/electronic-mechanical-parts/?p=7)
- [Daisy Seed3 hardware documentation, footprint compatibility and model source](https://docs.daisy.audio/hardware/Seed3/)
- [Original Seed3 STEP download](https://daisy.nyc3.cdn.digitaloceanspaces.com/products/seed3/Seed3-models.zip)

The STEP asset is supplied by Daisy. Generated envelope models and mechanical
drawings are part of this project; no vendor certification is implied.

# MesoShatter THT — narrower placement studies

These are alternatives to the [22 HP THT-A board](../../../through-hole/), **not fabrication files**. The PCB stays 108 mm high. The faceplate stays 128.5 mm high.

- [Same-scale panels, front and rear KiCad renders](width-comparison.pdf)
- [Full-size spacing test](fit-18-20.pdf) — print US Letter landscape at 100%, verify the 50 mm bar, then try actual knobs and patch cables. Not a drill template.
- [Footprint positions](placements.csv) — all 104 references, including DNP positions. Values are KiCad footprint origins, **not shaft centres**, viewed from the front, in mm from the upper left of the PCB, right/down positive. Angles are KiCad footprint orientations in degrees. Keep original layers and footprints. Add (40, 20) mm for the THT-A drawing origin. For the pots, shaft centres are (+2.5, −7.5) mm from the listed origins.

| Layout | Panel width | PCB width | Knob pitch (X × Y) | Jack pitch (X × Y) |
|---|---:|---:|---:|---:|
| 22 HP, routed reference | 111.42 | 108 | 16 × 18 | 16 × 18 |
| 20 HP | 101.26 | 99 | 16 × 18 | 16 × 18 |
| 18 HP | 91.10 | 88.5 | 16.5 × 16 | 21.5 × 16 |

All dimensions in mm. For panel coordinates, add half the panel/PCB width difference and 10.25 mm vertically to the board-local control centres. The proposed OLED window centre is 14.7 mm below the J8 origin.

**20 HP** retains two rows of four controls and the Seed behind the first jack column. The modeled OLED-to-pot gap is only 0.9 mm. Check the rightmost knobs next to an adjacent module.

**18 HP** groups pots 1–3, 4–6 and 7–8. This breaks the visual grouping of the two four-control firmware banks. The jacks span the full panel, with the Seed behind the second column. Check access to the encoder and pots 7–8 with the CV inputs patched. The OLED-to-pot gap is about 1.65 mm.

## Selected 20 HP layout: two push encoders and two buttons

[Front panel](20hp-dual.png) · [1:1 print and KiCad views](20hp-dual-fit.pdf) · [Placement coordinates](20hp-dual.csv)

Use this version for the next layout iteration instead of the single- or three-encoder studies. The original 20 HP OLED, eight pots and twelve jacks stay put. The encoders are 18 mm apart, with separate buttons 25 mm below. NAV, EDIT, A and B are provisional labels. No extra macro pots. The CSV has board-local footprint origins and panel-local control centres, both measured from the front upper left of the respective part. J8's panel coordinate is the window centre.

The Seed moves behind the second jack column. This study adds ENC2, SW2 and two horizontal 1 kΩ phase resistors (R85/R86). Proposed GPIOs: D1/D2 for ENC2 phases, D3 for its push switch and D4 for SW2. Nine GPIOs remain free, including A5 and A11.

All 209 support leads passed the modeled clearance checks. Minimum front pad to rear support box clearance: 0.62 mm. **Unrouted:** 108 footprints, 242 unconnected items and nine silkscreen warnings under project rules. No corresponding schematic or firmware changes yet. Recheck physical fit, especially EDIT and B with CV IN 1 and CV OUT 1 patched.

## Checks and limits for the original single-encoder studies

Both placements preserve the 22 HP board's footprint, pad-number and net assignments (350 pad records). Both passed the modeled front-body, rear keepout, solder access and 205 support-lead checks. Minimum rear support bounding-box clearance to a front part's solder pad was about 0.66 mm at 18 HP and 0.62 mm at 20 HP. These are nominal model clearances, not verified assembly tolerances.

KiCad 10, project rules: zero schematic parity issues; 3 silkscreen clipping warnings at 18 HP, 6 at 20 HP. Board-level legends, tracks, vias and zones were removed for the studies. Each has **229 unconnected items**. Do not reuse the original routing or Gerbers. Revisit bypass and feedback paths, route, redo legends and panel, and run fabrication checks on the chosen design. Verify real OLED dimensions, socket height, trimmed jack leads under the Seed, USB and power access, and hand-soldering clearance before ordering.

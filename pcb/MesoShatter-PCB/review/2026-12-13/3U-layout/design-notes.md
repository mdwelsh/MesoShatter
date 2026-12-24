# MesoShatter 3U mechanical placement — compact 22 HP revision

**Only the display and new navigation section are routed.** This is an editable
KiCad draft. Do not send it for PCB fabrication or faceplate machining yet.

## Geometry and mounting

| Item | Proposed geometry |
| --- | --- |
| Carrier PCB | 108 × 108 × 1.6 mm |
| Faceplate | 22 HP; 111.42 × 128.5 × 3 mm |
| PCB position behind panel | Centred; 1.71 mm side margins, 10.25 mm top/bottom margins |
| PCB front to faceplate rear | 10 mm nominal, established by pot/jack shoulders |
| Faceplate front | 13 mm above PCB front |
| Front components | SH1106 OLED, push encoder, FUNCTION button, eight pots, twelve jacks |
| Pot and jack spacing | 16 mm between columns; 18 mm between like rows; 22 mm from lower pots to top jacks |
| Rear components | Seed module, sockets, power connector and support circuitry |

Doepfer specifies a 128.5 mm faceplate height and a 5.08 mm HP grid. A 108 mm
carrier leaves space for typical Eurorack rails; the target case's rail profile
and rear depth still need physical confirmation. The PCB's four relocated corner
slots are optional support points, not the rail mounting holes. Pots and jacks
secure the board to the faceplate with nuts; four independent panel holes secure
the module to the rails.

## OLED module (J8)

The [project photo](../../../../../oled-front.jpg) of the [four-pin module](https://www.amazon.com/dp/B0H8RG78ND)
shows **GND, VCC, SCK, SDA** left to right, looking at the screen with the header
at the top. SCK is I²C SCL here. Check the actual silkscreen before applying power;
some similar modules swap GND and VCC. The square carrier pad is pin 1.

| J8 | Signal | Seed A1 | Optional rear pull-up |
| --- | --- | --- | --- |
| 1 | GND | 40 | — |
| 2 | VCC, digital +3.3 V | 38 | — |
| 3 | OLED_SCL | 12 / D11 | R81 |
| 4 | OLED_SDA | 13 / D12 | R82 |

LED2, R43 and SW4 are removed. The display is the only bus device. The firmware
already probes 0x3C and 0x3D at 400 kHz. R81 and R82 are 0603, 4.7 kΩ to
+3.3 V, marked **DNP** by default. Check for pull-ups on the module; fit or
adjust the resistors if needed to meet the 300 ns Fast-mode rise-time limit.
Do not pull the bus up to 5 V. All four J8 pins route directly to the Seed on
F.Cu, with B.Cu branches to the pull-up pads. Revisit the return path when
adding the ground plane. The original Dev Kit flying-wire instructions do not
apply to this carrier.

**Provisional dimensions, not verified for the Amazon SKU.** The [HS13L01W2C01
reference drawing, p. 6](https://atta.szlcsc.com/upload/public/pdf/source/20230720/8731A47396DED074CDCD72E9ACEFB46F.pdf#page=6)
is for a similar module. Print [oled-fit.svg](oled-fit.svg) at actual size, check
the 50 mm bar, then compare the header, four holes and lit area with the module.

- J8 origin: midpoint of the top edge, KiCad (64, 31.5) mm. Board envelope
  35.4 × 33.5 mm; carrier holes Ø3.2 mm NPTH on 30.4 × 28.5 mm centres.
  These are **not** faceplate holes. Rear courtyards reserve Ø6 mm for hardware.
- 1×4 row on 2.54 mm pitch, Ø1.0 mm finished holes. The 3.5 mm top-edge
  offset is estimated from the project photo, **not** the 2 mm offset in the
  reference drawing. Measure this first. The model assumes a centred row.
- Active area 29.42 × 14.7 mm, centre 14.7 mm down from the module top.
  The faceplate through-window is 32 × 18 mm, centred 25.71 mm from the
  left and 36.45 mm down from the panel top. Verify viewing angle and centring.
- The simplified 3D model assumes 5.5 mm insulating spacers, 1.2 mm module PCB
  and 2 mm glass stack (z ≈ 8.7, leaving ≈ 1.3 mm to the panel rear). Use
  low-profile insulated hardware and direct-solder pins, not a standard tall
  socket. Check pin length through the 1.6 mm carrier, screw heads, trimmed
  leads, flex tail and rear component clearances before assembly.

## Navigation controls

The MIDI circuitry, both LEDs, toggle, extra switches and key expander are absent.
SW1 is now FUNCTION, not audition. Both CV outputs remain. There is no expansion
header. Thirteen GPIOs are unconnected: D1–D6, D8, D9, D20/A5, D27, D28/A11,
D29 and D30.

| Control | Connection | Compact firmware |
| --- | --- | --- |
| ENC1 A / B | R83 / R84 (1 kΩ series) → A1 pins 14 / 15 (D13 / D14) | Turn through Voice, Tone and Mod |
| ENC1 push | A1 pin 8 (D7) | Toggle L/R editing |
| SW1 FUNCTION | A1 pin 1 (D0) | Debounced, action unassigned |

All four inputs use Seed pull-ups and close to ground. `make BOARD=compact`
uses a separate initializer that does not enable USART1, LEDs or Dev Kit switches.

Use [Bourns PEC11R-4220F-S0024](https://www.bourns.com/docs/Product-Datasheets/PEC11R.pdf),
24 detents / 24 pulses, with a 6 mm flatted shaft. The local footprint places
the A/C/B row below the shaft and the switch above. Check the two plated
1.9 × 2.7 mm oval slots on 13.2 mm centres with an actual part before ordering.
The 6.5 mm body and 7 mm bushing reach z ≈ 13.5 mm. The Ø8.2 mm hole is a
clearance hole, **not a nut mount**: solder both retention tabs, and do not
pull the board towards the panel with the nut. Allow the full 0.5 mm push
travel under a 6 mm D-shaft knob; check panel flex and shaft clearance.

On the bench, verify clockwise rotation advances one page per detent, pressing
selects the other channel once, and FUNCTION does not gate audio. Check that the
OLED tracks edits and that Gate 1 still controls both voices.

## Parts and the 3 mm faceplate

The supplied source BOM lists **RV09AF-40-25K-B10K-0085** pots. Their unthreaded
plastic shaft does not provide the requested nut mounting. The draft instead
uses **Alpha RD901F-40-15F-B10K-00D**, a threaded M7, 10k linear vertical pot.
All eight PCB footprints and schematic component values/footprint assignments
were updated. Signal pins 1/2/3 retain their original nets; the unused chassis
pads on the original footprint were replaced by the new pot's mounting slots.
The original custom symbol library identifiers remain for electrical continuity.
Use knobs no larger than Ø12 mm for 4 mm between knobs. Check finger access
with plugs inserted and confirm the shaft and nut dimensions before ordering.

The twelve remaining jacks use the **WQP-WQP518MA** mono part. Its documented
shoulder height is 10 mm and thread length is 4.5 mm.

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
their own apertures. SW1 uses **E-Switch TL1105KF250Q**, a 6 × 6 mm switch
with a 13.5 mm actuator height and 0.25 mm travel. It projects nominally 0.5 mm
beyond the panel. Verify finger access and travel through the Ø6.2 mm hole.
The front render shows the
underlying board and controls, without a faceplate, knobs or mounting nuts.

## Seed placement and 3D models

The complete A1 footprint was flipped to B.Cu, including pad numbering and
silkscreen, rather than merely moving its graphic. The pin numbering is
unchanged. The socket rows are 15.24 mm apart, centred behind CV IN 1,
CV OUT 1 and GATE IN 1. Their jack leads land between the two rows. Solder and
trim the leads before inserting the Seed. Nominal socket height is 8.5 mm;
verify lead and solder clearance to the actual module underside, socket engagement,
and USB plug access. The PCB clearance check cannot verify this vertical fit.

The Seed render uses Daisy's actual **ES_Daisy_Seed3_Rev5.step** model, downloaded
from its hardware documentation, with a mounting transform to the existing
40-pin carrier footprint and a separate simplified socket model. Daisy documents
Seed3 as pin-compatible with the original Seed footprint. Verify USB orientation,
pin-1 marking and connector access on the actual assembly before release.
Pots, jacks, power header and switches use locally generated **simplified
mechanical envelopes**; they are not certified vendor models. Existing library
models are retained for the support electronics. Use the **Seed3's own USB-C**
port for DFU programming. The carrier has no second USB port (J7, U14, R1, R2)
or microSD socket (U7, R50–R54). The rear silkscreen keeps the assembly markings
and power polarity, without the logo, QR code, dimensions or draft caption.

## Validation and remaining work

- 111 footprints: 23 front and 88 rear, including two DNP pull-ups.
- KiCad connectivity checks cover the display, both pull-ups, encoder, FUNCTION
  and their local returns.
- KiCad schematic parity: **0 issues**. ERC: 0 errors, 12 library warnings.
- KiCad DRC: **no pad shorts, pad clearance errors, hole collisions, copper-edge
  clearance errors, or overlapping courtyards** in this placement.
- Seven library warnings remain: four inherited references to the missing
  `shnsly` library (mounting slots) and three inherited fiducial
  differences from the installed library. Their embedded board geometry exists.
- **208 unconnected items remain.** There are 64 track segments, one via and no
  copper zones. Complete routing and planes, then perform full DRC, ERC, electrical review,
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
- `faceplate-hole-schedule.csv`: hole and window centres measured right/down from panel top left.
- `oled-fit.svg`: 1:1 front-view template for checking the module against the draft.
- `placement.csv`: KiCad component positions; `drc.json`: full check results.

`scripts/layout_3u.py` reproduces the placement from the preserved original board
using KiCad's bundled Python and CLI. It imports the new components from the
current schematic, overwrites the PCB and rebuilds only the display and navigation
traces. **Do not run it after starting manual layout/routing work.**
`scripts/oled.py` defines the module geometry, footprint, model and fit template.
`scripts/geometry.py` defines the shared board and panel geometry.
`scripts/draw_3u_panel.py` regenerates the drawings and template. If geometry
changes, recheck the trace waypoints, clearances and panel dimensions.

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

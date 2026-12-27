# MesoShatter HEX-A · 24 HP

**Routed hardware prototype.** [Verified prototype Gerbers and drills](fabrication/MesoShatter-HEX-A-Gerbers.zip) · [Fit, signal and power review](prototype-review.md). **Check physical fit before ordering.** Open [MesoShatter.kicad_pro](MesoShatter.kicad_pro) in KiCad 10. Keep the adjacent `../libs/` directory. This is a separate design, not an overlay on the 22 HP THT-A Gerbers. No physical build or firmware bring-up yet.

[Front fit sheet (1:1 PDF)](panel-fit.pdf) · [Panel DXF](faceplate.dxf) · [Cut schedule](panel-cuts.csv) · [BOM](bom.csv) · [PCB front](pcb-front.png) · [PCB rear](pcb-rear.png)

[Front render](faceplate-front.png) · [Angled render](faceplate-angle.png) · [Flat layout](panel-preview.svg)

![HEX-A assembled faceplate, front view](faceplate-front.png)

These are visual studies using the cut schedule, not production artwork. The finish, legends, Ø10 mm potentiometer knobs, Ø16 mm encoder knob, and TFT interface are illustrative. The Trill mounts **on the faceplate**, so only its socket appears on the bare board. The PCB renders use simplified envelopes, not dimensionally qualified component models.

## What changed

- Carrier: 118 × 108 × 1.6 mm, four layers, signal / ground / ground / signal. The extra 10 mm is on the left. The pots, jacks, Seed and power header retain their THT-A board coordinates. On the 22 HP panel the leftmost jack counterbores start at x = 45.71 mm, less than the 46.48 mm width of the Hex itself. 24 HP keeps all twelve jacks and eight pots, with about 5.3 mm between the Hex and the nearest counterbore.
- Panel: 121.58 × 128.5 × 3 mm, carrier centered, nominal 10 mm from carrier front to panel rear. Coordinates below and in the CSV are from the **front upper left**, in mm, Y down. DXF is front view, origin lower left, Y up. Only the `FRONT_DEPTH_1MM` layer is a partial-depth cut. Don't machine the dashed projections on the fit sheet.
- Top: J9 color display. Middle: ENC1 at (15.29, 61.75), SW1 at (39.29, 61.75). Bottom: adhesive-mounted Hex centered at (27.29, 94.25). Keep the encoder knob at Ø16 mm or smaller for this layout; Ø10–12 mm on the pots. Check access with actual knobs and patch cables.

## J8 · Trill Hex, supplied cable (Option A)

Use a **front-mounted right-angle 1×4 female socket, 2.54 mm pitch** with the mating face pointing toward the top of the panel. The supplied cable's male pins insert parallel to the PCB. Pin 1 is the square pad on the **right** in front view. This socket is not keyed; follow the silkscreen, not the previous OLED pin order.

| J8 | Supplied wire | Signal | Seed A1 |
|---|---|---|---|
| 1 | Black | GND | 40 |
| 2 | Red | +3.3 V digital | 38 |
| 3 | Blue | HEX_SDA | 13 / D12 |
| 4 | Yellow | HEX_SCL | 12 / D11 |

Fit **R81 and R82**, 4.7 kΩ to 3.3 V. The sensor has no bus pull-ups. Check rise time with the supplied cable before using 400 kHz. Default address 0x40. No interrupt or reset wire is required for polling.

1. Print the fit sheet at 100% and check the 50 mm bar. Compare your Hex with the dashed outline. Use a Rev C Qwiic board, not the older Grove version. Plug the cable into the sensor **before** adhering it. With the sensor's rear lettering upright when viewed from behind, the cable exits toward the player's right.
2. The proposed **37.5 × 18 mm through-opening** is offset 2.25 mm to the right of center to clear the rear electronics, horizontal plug and wire bend. It is not the sensor outline. Deburr and insulate the aluminum edges. Test-fit the mated plug and bend first; check that solder pads cannot touch metal. Leave the entire sensing face above the panel. Apply thin nonconductive adhesive to supported areas only, not across the connector or components.
3. Feed the free pins through the opening. With the panel still loose, loop the cable back to J8 at lower left and plug in the four leads. The layout reserves 15 mm of straight approach in front of the socket. Secure slack away from solder tails and control bodies, leaving enough to lift the panel. Inspect for pinching, then verify alignment and polarity before applying power. Check the touch baseline and edges after installation on the grounded panel.

[Bela mounting guide](https://learn.bela.io/using-trill/mounting-trill/) · [Rev C drawing, p. 27](https://bela.io/datasheets/trill_datasheet.pdf#page=27) · [Hex PCB](https://github.com/BelaPlatform/Trill/tree/main/hardware/hex/REV_C3)

## J9 · Adafruit 4313, ST7789 240 × 240

The custom footprint is for the **EYESPI revision**, viewed from the display side, with the 11-pin row at the top and **VIN on the right**. It follows the [EAGLE board](https://github.com/adafruit/Adafruit-1.3-inch-240x240-TFT-PCB), not the nominal square envelope on the [store page](https://www.adafruit.com/product/4313). Confirm your actual breakout against the fit sheet before ordering. The tab envelope in this orientation is 38.10 × 35.56 mm. The 26 × 26 mm window follows the 23.4 mm active square, not the breakout center.

| J9 pin / label | Connection |
|---|---|
| 1 VIN | Seed digital +3.3 V, A1.38 |
| 3 GND | GND |
| 4 SCK | SPI3 clock, A1.3 / D2 / PC10 |
| 6 SI | SPI3 MOSI, A1.7 / D6 / PC12 |
| 7 TCS | Software CS, A1.4 / D3 / PC9 |
| 9 D/C | Data/command, A1.5 / D4 / PC8 |
| 2 3Vo, 5 SO, 8 RST, 10 CCS, 11 Lite | NC: regulator **output**, SD unused, onboard power-on reset and default backlight on |

The four Ø2.7 mm holes on 33.02 × 30.48 mm centers are **carrier only**. Trial-fit insulated M2 hardware and a nominal 5 mm board-to-board gap with extended straight pins soldered to both boards, not a full-height stackable socket. Trim and insulate rear-component leads, especially P1 tails, before fitting J9. Verify clearance below the microSD and FPC hardware, above the glass, and at the screw heads. Fit spacers before soldering. Check viewing angle through the panel and adjust the window or rear bevel if needed. Do not fit an SD card.

## Bring-up and review

The [THT-A assembly precautions](../through-hole/README.md#parts-and-assembly) for rail polarity, rear parts, Seed clearance and current-limited bring-up still apply. Do not reuse its placement map, DNP list or fabrication files. Use thin jack nuts in the Ø12 × 1 mm front recesses. The pots and jacks secure the carrier. Solder both encoder tabs; do not tighten a nut against the clearance hole. Verify push travel and SW1 projection (nominal 0.5 mm). Dry-fit the panel before soldering all controls.

**Firmware:** run `make -j4 BOARD=hex` from the repository root, not `BOARD=compact` (SH1106). See [HEX-A controls and bring-up](../../../README.md#hex-a-performance-controls) for the SPI3 TFT, Trill Hex, audition, DAC outputs and ring modulation. The new image has not been bench-tested. Do not initialize SDMMC on those SPI3/control pins. Gate 1 retains D10. Start with a conservative SPI clock; scope edges on the assembled carrier, check the extra load on the Seed's 3.3 V rail, VIN and R5/R9 temperatures with the backlight on, and test audio noise and timing under simultaneous touch and display traffic.

KiCad 10.0.9: [ERC](erc.json) and [DRC with schematic parity](drc.json) clean, no exclusions or unconnected items. 105 footprints, 80 connected nets including 66 ground pads. The geometry checks are 2D, not proof of stack height, cable fit or electrical performance. See the [prototype review](prototype-review.md) for the independent Gerber and drill checks and remaining bench tests.

To check the saved project and regenerate the panel drawings on macOS (KiCad 10 and `rsvg-convert`), from this directory:

```sh
K=/Applications/KiCad/KiCad.app/Contents
"$K/MacOS/kicad-cli" sch erc --format json --exit-code-violations -o erc.json MesoShatter.kicad_sch
"$K/MacOS/kicad-cli" pcb drc --schematic-parity --all-track-errors --refill-zones --format json --exit-code-violations -o drc.json MesoShatter.kicad_pcb
"$K/Frameworks/Python.framework/Versions/Current/bin/python3" -B ../scripts/hex_panel.py
```

To rerender the populated panel from `panel-cuts.csv` with the [Blender script](../scripts/render_hex.py) (tested with 3.5 and `rsvg-convert`), from this directory:

```sh
B=/Applications/Blender.app/Contents/MacOS/Blender
for view in front angle; do
  "$B" -b --factory-startup --python-exit-code 1 -P ../scripts/render_hex.py -- 1920 18 "$view"
done
```

The KiCad files here are the editable sources. The parent `through_hole.py` generator and its fixed route file are for THT-A only.

# HEX-A prototype review

**Status: fabrication data verified, not cleared for a production order.** This is
a file-based review of the 24 HP design. No parts have been fitted, no rails or
signals measured, and no fabricator DFM completed. Do not substitute the
22 HP THT-A files or OLED firmware.

## Fabrication data

[Gerbers + drills](fabrication/MesoShatter-HEX-A-Gerbers.zip) ·
[Checksum](fabrication/SHA256SUMS) · [Drill report](fabrication/drills.txt) ·
[IPC-D-356A netlist](fabrication/MesoShatter-HEX-A.d356)

- 118 × 108 mm, 1.6 mm FR-4. Top to bottom: **.gtl / .g1 / .g2 / .gbl**.
  Both inner GND plots are positive. Do not invert or omit either.
  .gts/.gbs are masks, .gto/.gbo legends, .gm1 the closed outline.
  No paste or panel machining data in the ZIP.
- Use the separate **metric PTH and NPTH** files. 442 plated features
  including 85 tented 0.35 mm via drills and **18 plated routed slots**
  (16 × 1.2 × 1.8 mm and 2 × 1.9 × 2.7 mm); four Ø2.7 mm non-plated
  TFT mounts. Check the slot plating, drill sizes and layers in the fab viewer.
  VR1–VR8 use **TT Electronics P0915N-FC15BR10K** (10 kΩ linear, 15 mm D shaft).
  The project footprint uses plated slots on 9.50 mm centres per the
  [P0915N drawing, p. 8](https://www.ttelectronics.com/TTElectronics/media/ProductFiles/Datasheet/P09x.pdf),
  not the stock KiCad footprint's round tab holes. Confirm finished slot tolerance
  with the fabricator and dry-fit the pots against the panel before soldering.
  Request electrical test. Use a standard four-layer stack with ground close
  to both outer signal layers; confirm copper weights and dielectric spacing.
- Fresh KiCad ERC, zone-refilled DRC and parity check passed. The verifier
  re-read the plots and drills, checked the profile, apertures, mask positions,
  rings and copper edge margin, reconstructed copper connectivity through
  plated barrels, and matched **339 schematic pins**. No shorts, opens or
  isolated copper detected. Both inner plots contain ~11,079 mm² of contiguous
  ground each before drilling. Gerbonara warns about KiCad's G90 after the
  Excellon header; absolute hole coordinates matched the pad flashes.
- Rebuild from `pcb/MesoShatter-PCB/` with KiCad 10 on PATH or set
  `KICAD_CLI`. This command replaces the prototype package after verification:

```sh
uv run --no-project --with gerbonara==1.5.0 --with shapely==2.2.0 python scripts/prototype_fab.py --hex
(cd trill-hex/fabrication && shasum -a 256 -c SHA256SUMS)
```

## Fit review

The [panel checks](../scripts/hex_panel.py) passed on the saved board:
105 footprints, 80 continuous nets, original control grid, J8 approach,
TFT tab and mounting keep-outs, control envelopes and panel cuts. These
are nominal 2D bounds, not component tolerances. Dry-fit **before ordering**
against the [1:1 sheet](panel-fit.pdf) and the [assembly notes](README.md).

| Area | Nominal result | Check with parts |
|---|---|---|
| TFT | 26 mm window over 23.4 mm active square: 1.3 mm per edge. 10 mm gap less 5 mm standoff leaves 5 mm from breakout underside PCB datum to panel rear. | Verify the actual EYESPI pin order and holes. Measure PCB thickness plus glass, header tips and screw heads above that datum. The store's 5.3 mm overall thickness includes both sides, not a top-side dimension. Check viewing angle. |
| Under TFT | The 5 mm standoff is shared by underside components and carrier solder tails. P1 power pins are directly under the breakout. | Check P1, R5, FB2/3, C2, C39, C44 and C50 against the SD holder, FPC and other metal. Trim and insulate. Require positive clearance under flex; raising the standoff takes away front clearance. |
| Trill | Relief leaves ~2.24 mm of panel under the right edge at the sensor midline. About 5.3 mm separates sensor and nearest jack recess. J8 has 15 mm straight insertion space. | Test the mated Rev C cable bend and slack, insulating adhesive area, socket height and touch response on grounded aluminum. Do not cut the sensor outline. |
| Controls | 16 mm centers leave 4 mm between Ø12 mm pot knobs. Encoder Ø16 mm maximum for this check. Nominal switch projection 0.5 mm. | Check shaft flats, encoder push travel, switch height, nut recesses and cable access. Check jack tails below Seed and enclosure depth including ribbon bend. |

## Signal integrity

Lengths from the plotted outer copper (sum of segments, excluding barrels,
module traces and cables). Distances to ground are center-to-center from a
signal via to the nearest grounded plated hole, not trace clearances.

| Net | mm | Layer changes | Farthest change from GND hole, mm |
|---|---:|---:|---:|
| SCK | 103.27 | 1 | 6.02 |
| MOSI | 99.22 | 1 | 9.32 |
| CS | 105.90 | 3 | 13.14 |
| D/C | 107.23 | 3 | 11.68 |
| SCL | 91.05 | 5 | 14.34 |
| SDA | 85.07 | 4 | 15.34 |

- SPI3: at ~6 ps/mm, SCK and MOSI differ by ~24 ps in board flight time.
  The main concerns are edge rate and return paths, not length matching.
  Where signals change sides their reference changes between ground layers.
  No fitted source damping or dedicated adjacent return vias on SCK/MOSI.
  Start at 4 MHz, lowest usable GPIO slew; probe **at J9** with a short
  ground spring. Check monotonic clock crossings, ringing, setup/hold and
  coupled audio noise before increasing speed. A full RGB565 frame needs
  921,600 bits (~230 ms at 4 MHz without overhead); use partial updates.
  If needed test 22–47 Ω source damping and add ground stitches by SPI
  transitions in a revision. This is not an impedance or timing sign-off.
- I²C1: with 4.7 kΩ, 30–70% rise time ≈ 0.8473 RC. 1000 ns permits about
  251 pF; 300 ns only 75 pF including cable and pins. Start at 100 kHz.
  Measure both lines with the actual harness. If trying 400 kHz, verify
  rise time and low-level sink current; 2.2 kΩ would allow ~161 pF at
  300 ns and draw up to 1.5 mA per low line. Check for NACKs and touch
  drift while refreshing the TFT and monitoring quiet audio.

## Power budget and bench limits

Estimates below are **not a measured Eurorack current rating**. The
[Seed3 datasheet](https://daisy.nyc3.cdn.digitaloceanspaces.com/products/seed3/Daisy_Seed3_datasheet.pdf)
specifies VIN 4–17 V and output-only 3V3D/3V3A. It does not establish the
available external current under this DSP load. USB's 500 mA setting is
not a peripheral budget.

- **3V3D:** [Trill table 4](https://bela.io/datasheets/trill_datasheet.pdf)
  gives 4 mA. Both I²C lines low add 1.40 mA, both 10 kΩ gate pulls low
  another 0.66 mA. Allow **TFT VIN current + ~6.1 mA**, plus margin for
  dynamic loads and internal pull-ups. The [EYESPI schematic](https://github.com/adafruit/Adafruit-1.3-inch-240x240-TFT-PCB)
  has a 10 Ω backlight resistor. For illustration, 3.3 V minus 2.9 V LED
  drop across 10 Ω gives 40 mA before MOSFET and LDO losses. **Not a max.**
  A 60 mA total TFT scenario gives ~66 mA external digital load (~0.22 W).
  Measure J9.1 with backlight on and confirm Seed headroom before relying
  on it. Do not power via 3Vo. No SD card.
- **3V3A:** eight 10 kΩ pots draw 2.64 mA at nominal resistance, plus
  U2, U12 and signal loads. Keep the TFT and touch sensor off this rail.
- **±12 V:** the six [TL072](https://www.ti.com/lit/ds/symlink/tl072.pdf)
  amplifiers budget about 8.4 mA typical per rail unloaded (15 mA using
  the 2.5 mA/channel figure), plus output loads. R32 adds ~0.8 mA on the
  negative side for a −11.6 V internal rail and −10 V reference. Add the
  measured Seed VIN current to the positive side, not the 3.3 V load again.
  Use 50 V bypass caps across rails (C3/C5/C20), 25 V electrolytics;
  C44 positive to GND.
- **Seed power filter:** for 12 V input, 0.4 V diode drop and negligible
  bead loss, VIN ≈ 11.6 − 6.6 I. R5 and R9 each dissipate 3.3 I² W.
  I is current in this branch, not total rack current.

| Seed VIN current | VIN | Heat per resistor | +12 V with 15 mA analog allowance, no output loads |
|---:|---:|---:|---:|
| 100 mA | 10.94 V | 33 mW | 115 mA |
| 200 mA | 10.28 V | 132 mW | 215 mA |
| 300 mA | 9.62 V | 297 mW | 315 mA |

Use suitably pulse-rated 0.5 W parts that fit the footprints; 300 mA
already exceeds ¼ W. Check startup pulses, bead ratings and thermal
derating. With USB disconnected and current-limited rails, first verify
polarity, unloaded voltages and the −10 V reference. Add the Seed, TFT,
then Hex with power off between steps. Record inrush, both rail currents,
VIN and both 3.3 V minima, R5/R9 and regulator temperatures at thermal
equilibrium under simultaneous DSP, screen and touch loads. Stop on
brownouts, overheating, abnormal current or out-of-spec rails. A working
HEX-A firmware build and real components are needed to close these checks.

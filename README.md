# MesoSphere

MesoSphere is a **24 HP stereo Eurorack synthesizer** with eight pots, a Trill Hex touch surface and a 240 × 240 color TFT. This repository contains one custom PCB and its firmware. For the stock Seed3 Eurorack Dev Kit use [MesoSphereDaisy](https://github.com/mdwelsh/MesoSphereDaisy); the pinouts and images are not interchangeable.

[KiCad project, BOM, assembly notes and fabrication files](pcb/MesoSphere-PCB/README.md) · [Prototype verification and bench checklist](pcb/MesoSphere-PCB/prototype-review.md)

![MesoSphere front panel](pcb/MesoSphere-PCB/faceplate-front.png)

## Build and flash

```sh
git submodule update --init --recursive
make -j4
make test
# Only with the custom MesoSphere board connected in USB DFU mode:
make program-dfu
```

There is no board selector. The output is `build/mesosphere/MesoSphere.bin` (also `.hex` and `.elf`). Do not use binaries left in older build directories. Install ARM GNU tools on `PATH`, under `~/opt/arm-gnu-toolchain-*/bin`, or pass `GCC_PATH=/path/to/bin`. libDaisy builds automatically. USB flashing requires `dfu-util`; native tests do not require a connected board.

## Shared firmware

This repository owns the shared instrument (`src/instrument.h`), DSP and patch state (`src/dsp/`), display renderers (`src/ui/`) and Seed runtime (`src/seed_engine.h`, `src/seed_oled.h`). `src/main.cpp` is the custom board entry point. The only submodule here is the pinned `libDaisy/` SDK.

MesoSphereDaisy, MesoSphereVCV, and MesoSpherePlugin each pin **this repository** at `firmware/`; there is no dependency back on those repos. Change common behavior here, run `make test` and an ARM build, then publish the commit before updating and testing the consumer pins. Daisy also initializes `firmware/libDaisy`; desktop builds use just the firmware headers and do not need the SDK. When upgrading from the former SDK layout, run `make clean` once after submodule initialization to discard stale dependency paths.

## Performance controls

**Prototype firmware; not yet tested on a physical board.** Leave the Hex
untouched during startup and sensor reconnection so it can take a baseline.
Turn the encoder to change pages. Click it to browse presets. Tap **FUNCTION**
to cycle **L → R → BOTH**. In BOTH, pickup follows L and only the controls
you move are linked; ADSR is always shared. Hold FUNCTION for 350 ms to
audition instead of switching channels. Gate 1, audition and touch are
combined; releasing any one does not cut off another.

- Touch near the center for the base note, then slide toward a **side midpoint**
  to change one parameter on the selected voice(s). Opposite sides reverse the change:

  | Parameter | Decrease | Increase |
  | --- | --- | --- |
  | Shape | Left | Right |
  | Fold | Lower left | Upper right |
  | Chaos | Lower right | Upper left |

  Corners blend the two neighboring sides equally. Distance and contact size
  scale the change (not calibrated pressure). Use one finger. The inner 4%
  of the size-scaled radius is neutral. **Lift to keep the edit** relative to
  each selected voice. Let the meters settle at center before lifting to cancel. Offsets
  sum with the matrix before clipping; CV3/CV4 keep their own routes. For
  both directions to be audible, start the three Voice knobs near halfway.
  Rack uses the same mapping, with Shift for a lighter touch.
- During contact the TFT shows a moving hexagonal grid, stereo scope loops,
  and signed meters for Shape (mint), Fold (orange) and Chaos (violet).
  The crosshair tracks the smoothed, size-scaled gesture. Releasing the pad
  restores the current page even if Gate 1 or FUNCTION is still held.
- **CV OUT 1/2** send smoothed touch X/Y alone. The U13 output stage is
  unipolar: nominal 0–5 V with **2.5 V at center and after release**.
  Rack uses ±5 V centered at zero for the same normalized gesture.
- **Audio In L/R:** hold FUNCTION, then press the encoder to toggle stereo
  ring modulation without changing edit channel. Look for **RM**. It starts
  off because hardware has no jack-detect GPIO. With RM on, patch an audio
  source into L (normalled to R) or both inputs; silence at the inputs mutes
  the corresponding voices. Rack detects cables and enables each side
  automatically. The scope is pre-multiplier in both versions.

![MesoSphere color firmware pages](pcb/MesoSphere-PCB/firmware-pages.png)

Voice, Tone and Mod, rendered on the host with the firmware's RGB565 renderer.
Rack and Seed share the layout in `src/ui/color_panel.h`, performance math
in `src/dsp/performance.h`, and the instrument in `src/instrument.h`.
Only the hardware uses `src/hex_hardware.h` and the ST7789/Trill transports.

### Presets

Turn to highlight and click to select. Tap **FUNCTION** to go back one level
or close the browser at the top. Lists wrap; turn left from the first
item for Back or Exit. **Factory** has 18 sounds in six categories. Loading
a factory sound opens Voice in L. **User** recalls both voices, shared ADSR,
modulation routes, page and edit mode. Ring input enable stays independent.

**Save as new** starts on the first empty slot. Click a slot, then click
SAVE for a numbered sound, or turn right and click letters to append a name
(up to 12 characters). Turn left from SAVE for Cancel and Delete. Occupied
slots require a separate Replace confirmation. Save after lifting your finger;
live CV and temporary modulation are not recorded. Wait for SAVED before
powering off. Load a saved sound manually after power-up.

The standard internal-flash build reserves the last 256 KiB of Seed3 QSPI
(offsets 0x7C0000–0x7FFFFF) for 32 slots, each with two alternating,
checksummed copies. Flash operations run outside the audio callback but
can delay touch polling and display updates. Verify save, overwrite and
power-cycle recall on hardware. The TFT's SD socket is not wired; Rack file
dialogs are replaced by the slot browser. To refresh the compiled bank from
the sibling Rack checkout, run `python3 tools/hex_factory.py` before building.
The generated header is included so ordinary builds need no Rack checkout.

**Bring-up:** J9 uses write-only SPI3 on D2/D6 (SCK/MOSI), D3/D4 (CS/DC),
mode 0 at nominal 3.125 MHz. Do not enable SDMMC. J8 uses I²C1 on
D11/D12 (SCL/SDA), 100 kHz, address 0x40, 4.7 kΩ pull-ups.
The [Rev C Trill protocol](https://bela.io/datasheets/trill_datasheet.pdf)
requires firmware 3 or later here. The driver verifies type 5, selects
12-bit centroid mode and requests a report roughly every 10 ms. On a bus
error the touch gate drops and detection retries once a second. Duplicate
or missing frames expire after 60 audio blocks (60 ms). The main loop
sends at most one changed TFT row between checks, with interrupts enabled;
50 ms is a minimum frame interval, not a guaranteed refresh rate. Only
the snapshot, touch and preset-state transfers briefly mask interrupts.

Check screen orientation, colors and active window, Hex direction and
sensitivity, output bias and audio gain. Test under simultaneous touch,
display and audio load. See the [prototype review](pcb/MesoSphere-PCB/prototype-review.md)
for clearance, rail and signal checks before connecting hardware.

## Control pages

The firmware runs two independent instances of MesoTyphoon's Chaotic Pendulum
oscillator, one on each audio output, with separate timbre settings. Their
2x oversampling/decimators, DC blockers, and one shared ADSR run at the original
32 kHz. Both outputs play simultaneously with independent pitch CVs and a
shared gate. Animate detune can differ.

The ADSR is shared; the remaining sound controls are independent for L and R.

| Page | Pots 1–4 | Pots 5–8 |
| --- | --- | --- |
| Voice | Attack, decay, sustain, release | Chaos, shape, fold, animate |
| Tone | Interval, gravity, sub −1, sub −2 | Symmetry, wet mix, cutoff, resonance |
| Mod | LPG envelope, key tracking, LFO rate, wave | Slot, source, target, depth |

| Control | Function |
| --- | --- |
| CV 1 | Left pitch, nominal 1 V/oct; 0 V = C4, limited to C0–C8 |
| CV 2 | Right pitch, nominal 1 V/oct; 0 V = C4, limited to C0–C8 |
| CV 3–4 | Assignable bipolar sources; initially Shape and Fold on both channels |
| Gate 2 | Reset both LFO phases; repeated pulses synchronize them |
| Gate 1 | Hold the shared note gate |
| Channel selection | Tap FUNCTION (L/R/BOTH) |

L is selected at boot and follows the pots on Voice. On other
pages L starts with a clean sine and a preset ADSR. R starts with a
contrasting preset: Chaos 80%, Shape 70%, Fold 25%, Animate centered. Selecting a
channel does not mute, reset, or retrigger either voice. Settings are retained
in RAM until power-off, independently of the live CV inputs.

Paired ticks on the TFT mean pickup is pending. Move the upper tick (pot) through the lower
tick (stored value) to edit after changing pages, channels or slots. Meter fills
include modulation. Slot selection is absolute and does not need pickup.

**Voice:** Chaos blends a keyed sine with the driven pendulum. Shape changes
drive and harmonic balance. Fold drives the folder. Animate detunes only the
pendulum by ±100 cents, with zero at noon. For unison patch the same pitch
into CV1 and CV2.

**Tone:** Interval scales the chaotic drive by 1:4, 1:2, 2:3, 1:1, 6:5, 5:4,
4:3, 3:2, 2:1, 3:1 or 4:1. The drive is capped at 8 kHz for stability.
Gravity sets the restoring force, with the original response at noon. The
suboscillators follow the keyed pitch one and two octaves down, before the
folder. Symmetry offsets the wet path for even harmonics. Mix goes dry to wet.
Cutoff spans about 23 Hz–12 kHz before tracking and envelope modulation.
Resonance emphasizes the cutoff. Maximum cutoff with zero tracking and LPG
envelope depth bypasses filtering, preserving the original VCA.

**Mod:** Envelope depth sweeps the low-pass gate with the shared ADSR. At
full tracking the cutoff follows pitch at one octave per volt relative to C4.
Each channel has a bipolar 0.01–100 Hz LFO with sine, triangle, pulse, falling
saw and rising ramp. Two Gate 2 edges 10 ms–10 s apart set one cycle per
pulse; after two missed periods the LFO returns to its free rate.

Each channel has four routes, initially CV3 → Shape, CV4 → Fold, LFO → Cutoff
and ADSR → Chaos. The first two start at full positive depth; the last two
start at zero. Pick a slot with pot 5 and use pots 6–8 to choose:

- Source: CV3, CV4, LFO, shared ADSR or keyed pitch (−1 at C0 to +1 at C8).
- Target: Shape, Fold, Cutoff, Chaos, Animate, Gravity, Sub 1, Sub 2, Symmetry,
  Mix or Resonance.
- Depth: −100% to +100%, zero at noon. Routes sum before clamping.

Attack, decay, and release span 1 ms to 10 s with the original cubic taper.
Sustain spans silence to unity. CV modulation adds the normalized bipolar input
(-1 to +1) to its pot, then clamps the result to 0–1. Pitch scaling assumes the
Dev Kit's nominal [-5 V to +5 V CV input range](https://github.com/daisyaudio/Seed3-DevKit-Eurorack#specifications);
board tolerances may require pitch offset/scale calibration for accurate tuning.
The two CV outputs carry the touch axes.

To play, select Voice, set attack and decay low, sustain high, release low,
Chaos and Fold low, and Animate at noon. Patch pitch into CV1 for L and CV2
for R, and a sequencer's gate into Gate 1.

The ported DSP lives in `src/dsp/` and retains MesoTyphoon's MIT license in
`src/dsp/LICENSE.MesoTyphoon`.

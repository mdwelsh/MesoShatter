# MesoShatter



https://github.com/user-attachments/assets/916066d3-55ee-4650-920b-1290141d3f4a




Synthesis and effects for the Daisy.Audio Seed3 Eurorack Dev Kit module.

## Building

Initialize the dependencies, then build:

```sh
git submodule update --init --recursive
make -j4
```

The build requires the ARM GNU toolchain (`arm-none-eabi-gcc` and C++ tools).
It uses the compiler on `PATH`, or an installation under `~/opt/arm-gnu-toolchain-*`.
To use another installation, run `make GCC_PATH=/path/to/toolchain/bin`.
libDaisy is built automatically when its archive is missing.

Firmware outputs are written to `build/MesoShatter.elf`,
`build/MesoShatter.hex`, and `build/MesoShatter.bin`.

## Flashing

For this module, flash over USB DFU using:

```sh
make program-dfu
```

Use this command for future flashing, rather than ST-Link or `st-flash`.
Put the module into DFU mode before running it. The command requires
`dfu-util`.

## Pendulate

The firmware runs two independent instances of MesoTyphoon's Chaotic Pendulum
oscillator, one on each audio output, with separate timbre settings. Their
2x oversampling/decimators, DC blockers, and one shared ADSR run at the original
32 kHz. Both outputs play simultaneously with independent pitch CVs and a
shared gate. Animate detune can differ. Audio inputs are unused.

| Control | Function |
| --- | --- |
| Pot 1–4 | Attack, decay, sustain, release, shared by L and R |
| Pot 5 | Selected channel's Chaos Amount: sine to driven pendulum |
| Pot 6 | Selected channel's Shape: pendulum drive and harmonic balance |
| Pot 7 | Selected channel's Fold: wavefolding drive |
| Pot 8 | Selected channel's Animate: pendulum detune, -100 to +100 cents, zero at noon |
| CV 1 | Left pitch, nominal 1 V/oct; 0 V = C4, limited to C0–C8 |
| CV 2 | Right pitch, nominal 1 V/oct; 0 V = C4, limited to C0–C8 |
| CV 3–4 | Add bipolar modulation to both channels' Shape and Fold, respectively |
| Gate 1 / SW1 | Hold the note gate; SW1 auditions at the current pitch |
| SW2 | Toggle which channel's timbre settings the knobs edit: L or R |

L is selected at boot and initially follows the timbre knobs. R starts with a
contrasting preset: Chaos 80%, Shape 70%, Fold 25%, Animate centered. Tap SW2
to select R, then adjust its timbre; tap again to return to L. Selecting a
channel does not mute, reset, or retrigger either voice. Settings are retained
in RAM until power-off, independently of the live CV inputs.

After changing channels, each timbre knob uses pickup: move it to or through
the channel's stored base value before it edits that parameter. An asterisk
beside the OLED label means pickup is pending. The Chaos, Shape, and Fold
meters show the effective modulated value, and their ticks show the physical
knob positions. For Animate, noon is marked by the center tick. The ADSR knobs
always act immediately and affect both outputs. Chaos is knob-only; CV2 is
dedicated to right-channel pitch. An unpatched pitch input nominally plays C4;
patch the same pitch signal into CV1 and CV2 to play both at the same keyed pitch.

Attack, decay, and release span 1 ms to 10 s with the original cubic taper.
Sustain spans silence to unity. CV modulation adds the normalized bipolar input
(-1 to +1) to its pot, then clamps the result to 0–1. Pitch scaling assumes the
Dev Kit's nominal [-5 V to +5 V CV input range](https://github.com/daisyaudio/Seed3-DevKit-Eurorack#specifications);
board tolerances may require pitch offset/scale calibration for accurate tuning.
LED1 is green while gated and off otherwise, with no periodic blink. LED2 is no
longer driven by the firmware because D11 is used for the OLED clock.
The remaining switches, Gate 2, MIDI, and CV outputs are unused (CV outputs
are initialized to zero).

To audition, set attack and decay low, sustain high, release low, Chaos and Fold
low, and Animate at noon, then hold SW1. Patch pitch into CV1 for L and CV2
for R, and a sequencer's gate into Gate 1 to play notes on both outputs.

The ported DSP lives in `src/dsp/` and retains MesoTyphoon's MIT license in
`src/dsp/LICENSE.MesoTyphoon`.

## OLED panel installation

![OLED Panel Front](oled-front.jpg)

![OLED Panel Wiring - Back](oled-back.jpg)

The OLED panel is optional but makes it much easier to see what's happening live.
I used [these 1.3" OLED panels](https://www.amazon.com/dp/B0H8RG78ND) but any OLED
using the SH1106 driver should work.

To install the OLED panel:
1. Desolder SW2 and LED2 from the board. We are going to use these pins for the OLED I2C lines.
2. Solder wires to the Seed3 pins on the back of the Eurorack Dev Kit board:
  * Pin 38 -> OLED VCC
  * Pin 40 -> OLED GND
  * Pin 12 (D11) -> OLED SCL
  * Pin 13 (D12) -> OLED SDA
3. You can mount the board physically to the front of the Dev Kit using [adhesive standoffs like these](https://www.amazon.com/dp/B0D4D56G5D).

The OLED display shows a brief MesoShatter / Pendulate boot
message, followed by a live graphical panel. The firmware checks addresses 0x3C and 0x3D at
400 kHz and skips the screen if neither responds.

The panel refreshes at a target of 20 frames per second:

- Header: L/R selectors with the edited channel filled, nearest note and signed
  cents offset, a filled square while gated,
  and a live envelope level meter. Pitch is the selected channel's keyed pitch;
  SW2 switches the readout along with the waveform and timbre controls. Animate detunes
  only the pendulum, so it does not change this readout.
- Middle: a rolling 20 ms trace of the selected channel's actual audio output,
  alongside the shared ADSR
  silhouette. The silhouette summarizes the settings, with compressed stage
  widths to keep short times visible; it is not a time-scaled envelope plot.
- Bottom: eight meters in knob order, labeled ATK, DEC, SUS, REL, CHA, SHP,
  FLD, ANI. Chaos, Shape, and Fold show the effective value after CV modulation;
  a small tick above each meter marks its physical knob position. Animate fills
  left or right from its center mark to show the signed detune. The top row is
  shared ADSR; the bottom row belongs to the selected channel. An asterisk
  indicates a timbre knob waiting for pickup.

Drawing and page-batched I2C transfers run in the main loop, outside the audio
callback. Only a small state copy briefly masks interrupts. If a display
transfer fails, updates stop until reboot while the synthesizer keeps running.

On the Eurorack Dev Kit, D11 is also wired to LED2 and D12 to SW4. These
physical connections must be isolated for reliable I2C operation; disabling
them in software does not remove the LED load or the switch connection.
LED1 indicates the gate state. SW4 is unused by the synthesizer.

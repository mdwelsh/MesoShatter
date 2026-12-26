# MesoShatter PCB

**For the routed prototype, use [through-hole/](through-hole/README.md).** The 22 HP THT-A carrier is a four-layer, all-through-hole design for hand assembly. Check the [full-size fit sheet](through-hole/fit-1to1.pdf) before ordering the [prototype PCB](through-hole/fabrication/MesoShatter-THT-A-Gerbers.zip). It has not been built or bench-tested.

## Alternative: HEX-A · 24 HP

[HEX-A](trill-hex/README.md) is a separate routed through-hole design with an Adafruit 4313 color TFT, side-by-side push encoder and FUNCTION button, and an adhesive-mounted Bela Trill Hex. [Front render](trill-hex/faceplate-front.png) · [Angled render](trill-hex/faceplate-angle.png) · [1:1 fit check](trill-hex/panel-fit.pdf). Hardware review only: the THT-A Gerbers, OLED firmware and 22 HP faceplate do **not** apply.

## SMD source design (not for fabrication)

The project in this parent directory is the **partially routed SMD placement draft**.
Open `MesoShatter.kicad_pro`. The 108 × 108 mm carrier fits behind a 22 HP,
111.42 × 128.5 × 3 mm faceplate. Eight pots and twelve jacks form four columns
beside the SH1106 OLED, push encoder and FUNCTION button. The rear Seed sockets
straddle the first jack column. Check the trimmed jack leads against the underside
of the socketed Seed before assembly. Build with `make BOARD=compact` at the repo root.
Use the Seed3's own USB-C port for programming. The carrier has no extra USB-C
port or microSD socket.
Only the display and navigation section are routed. Check the printed
[1:1 fit template](review/2026-12-13/3U-layout/oled-fit.svg) against the actual
module before finalizing the PCB or faceplate.

See [the mechanical design notes](review/2026-12-13/3U-layout/design-notes.md)
for renders, panel drawings, assembly assumptions, validation and remaining work.

The original routed board is preserved in `review/2026-12-13/pre-3U/`.
The older `production/` files and June review exports belong to the original
Seed3 development kit and do not represent this revision.

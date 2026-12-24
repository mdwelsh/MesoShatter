# MesoShatter PCB

The active KiCad design is a **3U mechanical placement draft, not a fabrication release**.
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

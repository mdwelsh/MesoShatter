# MesoShatter THT-A · 22 HP prototype

**Use [this Gerber + drill ZIP](fabrication/MesoShatter-THT-A-Gerbers.zip) for the bare carrier**, not the SMD board one level up or the original Dev Kit production files. The board is fully routed; no prototype has been built or tested. Start with a small batch. The [faceplate](../review/2026-12-13/3U-layout/mechanical-drawing.svg) is separate and still provisional.

[1:1 fit check](fit-1to1.pdf) · [Assembly key](rear-assembly.pdf) · [BOM](bom.csv) · [Rear](MesoShatter-THT-rear.png) · [Front](MesoShatter-THT-front.png) · [Angle](MesoShatter-THT-angle.png)

## Shopping for one prototype

[Shopping workbook](bom-shopping.xlsx) · [Shopping CSV](bom-shopping.csv) · [DigiKey import CSV](bom-digikey.csv)

The workbook's **Order guide** covers shared Amazon packs, specialty suppliers, jack nuts and optional headers. “Search” links are not specific listings. The DigiKey import assumes individual components: remove any rows already covered by packs. It excludes the OLED, Seed3, pots, jacks, jack nuts, optional OLED pins and DNP pull-ups. Confirm stock, price, seller, mechanical fit and part numbers before checkout. The shopping files are a separate THT-A snapshot; regenerating `bom.csv` does not update them.

### Check DigiKey stock from this repo

From the **repository root**, install [uv](https://docs.astral.sh/uv/) and set `DIGIKEY_CLIENT_ID` and `DIGIKEY_CLIENT_SECRET` for an app subscribed to **production Product Search**. Export them or put literal `export NAME='value'` assignments in the ignored root `.envrc` (`chmod 600 .envrc`). The launcher reads just these two names without executing the file. No `direnv allow`, generic `CLIENT_SECRET`, extra `.env` or user login is required. Never commit credentials.

```sh
make digikey-check       # original 31 lines in bom-digikey.csv
make digikey-alternates  # separate check with three explicit alternate parts
```

The second command uses Yageo MFR-25FTE52-100K and MFR-25FTE52-1K (cut tape instead of bulk) and TI TL072IP (industrial-temperature PDIP-8 instead of TL072CP). Review these choices before ordering. Neither command changes the BOM. Results appear in `build/digikey/bom-check.csv` or `bom-check-alternates.csv`. A corresponding `bom-upload*.csv` with exact DigiKey SKUs is generated **only when every line is priced and available**. The project [DigiKey skill](../../../.agents/skills/digikey/SKILL.md) uses that file to check the intended [MyLists](https://www.digikey.com/en/mylists/) changes. These local files disappear on a clean build. Prices are US standard price breaks, not a quote; they exclude taxes, shipping, optional parts and other suppliers. Marketplace offers and Digi-Reel fees are not used. Check stock again at checkout.

Pi reads `.pi/mcp.json` from its starting directory. The repository root and `pcb/` each have a DigiKey configuration. Start Pi in either directory, review the project trust prompt, then use `/mcp` to check the connection. After saving trust, `pi mcp list` also works from that directory. Use `/reload` after configuration changes. For other clients, including shell-based agents, use the same server directly from the repository root:

```sh
uv run --script pcb/MesoShatter-PCB/scripts/digikey.py tools
uv run --script pcb/MesoShatter-PCB/scripts/digikey.py call keyword_search '{"keywords":"TL072IP","limit":3}'
uv run --script pcb/MesoShatter-PCB/scripts/digikey.py call get_product_pricing '{"product_number":"TL072IP","requested_quantity":3}'
```

The [launcher](../scripts/digikey.py) caches a [pinned upstream server](https://github.com/bengineer19/digikey_mcp/tree/b2e26b95a06c288c4ed7842ae77b97413e535058) in `build/digikey/`, verifies its SHA-256 before loading, and adapts its sandbox switch, ID logging, token renewal, slash-containing part numbers and pricing URL. Its nine tools use app-only OAuth for the catalog. They cannot modify lists, carts or orders.

### Private MyLists sync through Pi

Ask Pi to check or sync the **MesoShatter THT-A** list, saved as **meso-shatter.csv**. Use the API first; desktop browser editing is a separate fallback only on request. The [MyLists client](../scripts/digikey_lists.py) is separate from catalog MCP. DigiKey requires a production [MyLists subscription](https://developer.digikey.com/products/mylists/mylists) and [user consent](https://developer.digikey.com/tutorials-and-resources/oauth-20-3-legged-flow), not just app credentials. With permission, Pi runs [login](../scripts/digikey_auth.py) using the default browser on macOS. Approve access on DigiKey. A temporary HTTPS listener on 127.0.0.1 and ::1 receives the response, checks OAuth state, and closes automatically. No copying or pasting. Do not bypass certificate warnings or share callback addresses. Register exactly `https://localhost:18443/` including the slash (or configure a matching HTTPS localhost address with a non-privileged port using `DIGIKEY_REDIRECT_URI`). Rotating tokens live in macOS Keychain, not in the repo. Revoked or expired grants require renewed consent.

**Mac setup:** Only when approved by the user, install `mkcert` and issue a localhost certificate outside the repository. The commands below use a dedicated CA and restrict user Keychain trust to TLS for localhost. Do not run `mkcert -install` in addition to this or share private keys. macOS may ask for confirmation. Only proceed if certificate verification succeeds.

```sh
brew install mkcert
(
  set -eu
  umask 077
  tls="$HOME/Library/Application Support/MesoShatter/DigiKey"
  export CAROOT="$tls/ca"
  mkdir -p "$CAROOT"
  mkcert -cert-file "$tls/localhost.pem" -key-file "$tls/localhost-key.pem" localhost
  security add-trusted-cert -r trustRoot -p ssl -s localhost -k "$HOME/Library/Keychains/login.keychain-db" "$CAROOT/rootCA.pem"
  security verify-cert -L -p ssl -s localhost -c "$tls/localhost.pem"
)
```

Run `uv run --script pcb/MesoShatter-PCB/scripts/digikey_auth.py login` from the repo root for consent, then `uv run --script pcb/MesoShatter-PCB/scripts/digikey_lists.py status` for a read-only check. To withdraw local certificate trust, run `security remove-trusted-cert "$HOME/Library/Application Support/MesoShatter/DigiKey/ca/rootCA.pem"`. This does not revoke the DigiKey user grant.

The skill checks a recent (under 15 minutes) complete alternate quote, previews changes and writes only when requested. It verifies exact selected packaging SKUs, quantities and customer references on readback, not just parent SKUs. The plan can inspect non-private lists but writes require an editable private list. Unexpected lines and ambiguous matches block syncing. Review inactive quantities separately before checkout, even if part numbers match. It does not delete rows or place orders. MyLists writes are not atomic; rerun the read-only plan after an interruption.

## Before ordering

1. Print **fit-1to1.pdf at 100%**, not “fit to page”. Check the 50 mm bar and both 108 mm edges. Compare real parts against the drill centres, particularly the encoder tabs, pots, jack lugs and header rows. Verify the [OLED template](../review/2026-12-13/3U-layout/oled-fit.svg): the actual Amazon board's dimensions are not confirmed. The layout assumes a centred header **3.5 mm down**, GND–3V3–SCL–SDA from the front, and mounting centres **30.4 × 28.5 mm**. Stop if they differ.
2. Check that low-profile insulated OLED hardware leaves space for the P1 tails and rear components. Verify the panel gap (nominal 10 mm), display height, Seed sockets, trimmed jack tails, USB plug access, Eurorack cable and rail clearance. The panel uses front counterbores for jack nuts; see [mounting notes](../review/2026-12-13/3U-layout/design-notes.md). No PCB corner slots or fiducials remain. Pots and jacks secure the PCB. The four rail holes are on the **panel**, not the PCB.
3. Confirm package dimensions and lead diameters for parts you can buy. The BOM groups all 104 locations and adds the five DIP sockets and module headers; it is not a qualified sourcing list. Allow for knobs, nuts, spacers, cable and supplied module headers separately.

## Fabrication settings

| Selection | Specification |
| --- | --- |
| PCB | One rectangular 108 × 108 mm, FR-4, 1.6 mm finished; no panel or stencil |
| Layers, top to bottom | **4**: `.gtl` signals/power, `.g1` GND, `.g2` GND, `.gbl` signals/power. Both inner layers are **positive** copper and intentionally alike. Do not drop or invert either. |
| Copper | 1 oz outer, 0.5 oz inner. Standard symmetric four-layer stack; no controlled impedance. |
| Finish | ENIG, solder mask on both sides, white legends. Renders use black mask; green is fine. Tent vias on both sides. |
| Features | 0.22 mm minimum routed trace, 0.20 mm clearance rule, 0.70/0.35 mm vias. Through vias only. |
| Drill files | Separate metric plated and non-plated Excellon. 401 plated features **including** 55 vias, 16 pot slots (1.1 × 1.8 mm) and 2 encoder slots (1.9 × 2.7 mm). Four Ø3.2 mm non-plated holes are for the OLED. |

Upload the ZIP unchanged. Check the fabricator preview for all four copper layers, the outline, both mask and legend layers, **18 plated slots** and the four OLED holes. Request electrical testing and review the fabricator's DFM results. [Drill report](fabrication/drills.txt), [IPC-D-356 test netlist](fabrication/MesoShatter-THT-A.d356) and [ZIP checksum](fabrication/SHA256SUMS) are separate; they are not extra layers.

## Parts and assembly

[Rear placement CSV](assembly.csv) covers the 79 support positions only, measured from the rear upper left, USB down. The [key](rear-assembly.pdf) marks pin 1 in gold; use it where the silk is hidden, especially C44. Renders show empty IC sockets and generic component bodies.

- **Resistors:** flat DIN 0207, 10.16 mm pitch. Prefer 1% metal film. R81/R82 are 4.7 kΩ OLED pull-ups, normally **not fitted**; check module pull-ups before covering them. R5 and R9 each dissipate `3.3 × I²` watts at Seed input current I in amps. Check startup pulse, steady current and temperature. A compact 0.5 W candidate is [Yageo FMF50SFRF52-3R3](https://www.digikey.com/en/products/detail/yageo/FMF50SFRF52-3R3/9103707).
- **Small capacitors:** 5 mm pitch; 5 × 2.5 mm body. Prefer C0G for the pF and 1 nF signal caps. Use 50 V for the 100 nF bypass caps; C3, C5 and C20 span both rails. C50/C51 are nonpolar 10 µF, 5 mm pitch, 7.2 × 3.5 mm envelope; check [TDK FA26X7R1E106KRU00](https://www.newark.com/tdk/fa26x7r1e106kru00/cap-aec-q200-10uf-25v-mlcc-radial/dp/24AJ0370) and DC-bias derating.
- **C39/C44/C46/C49:** 100 µF, 25 V radial, Ø6.3 mm, 2.5 mm pitch, e.g. [Panasonic EEUFR1E101](https://industrial.panasonic.com/ww/products/pt/aluminum-cap-lead/models/eeufr1e101). Pin 1 is positive; **C44 positive goes to ground**.
- **D1/D2:** 1N5819 DO-41, band to pin 1. FB2/FB3: axial suppression beads, not the generic inductor shown. A [Murata BL01RN1A1D2B](https://www.murata.com/en-us/products/productdetail?partno=BL01RN1A1D2B) candidate has 0.65 mm leads in 0.8 mm holes on 10.16 mm centres. The larger Ø3.75 × 5.3 mm maximum body was checked separately: about 0.63 mm to the assumed P1 cable envelope at FB2. Verify the cable and filter performance.
- **ICs:** U1/U13/U15 TL072CP, U2 MCP6004-I/P, U12 CD4051BE. Use narrow 7.62 mm DIP sockets. Q1/Q2: 2N3904 pins 1/2/3 = E/B/C. U3: [TI LM4040DIZ-10.0, LP package, table 4-1](https://www.ti.com/lit/ds/symlink/lm4040-n.pdf), 1 floating, 2 cathode to GND, 3 anode to −10 V. Form the TO-92 leads to 2.54 mm pitch; check the exact manufacturer pinouts.

1. Solder the rear parts low to high, leaving ICs and modules out. Trim and inspect front leads before fitting controls. P1 takes a **straight unshrouded** 2×5 header on a regular 2.54 mm grid, not the staggered locking pattern of the parent board. **Red stripe / −12 V toward the bottom**, as marked on the rear.
2. Dry-fit controls against the panel, then solder. Trim all nine jack leads between the Seed socket rows. Solder both encoder tabs; its panel hole is clearance only. Fit the display last, after checking polarity and underside clearance.
3. With power off, check for shorts and confirm ribbon orientation at both ends. Use a current-limited ±12 V bench supply. Before fitting ICs or modules, verify both rails past the series diodes, U3 pin 3 near −10 V, and positive VIN at A1 pin 39 relative to 40. Power down and discharge before inserting parts. Verify 3.3 V rails after fitting the Seed; they come from the module. Check current and R5/R9 temperature under load.
4. Use `make BOARD=compact` and `make BOARD=compact program-dfu` from the repository root. Check OLED, navigation, pots, gates, CV scaling, audio gain, crosstalk and noise on the bench. FUNCTION is currently unassigned; CV outputs are not driven with modulation.

## Validation and source

- KiCad 10.0.9: [DRC](drc.json) and [ERC](erc.json) clean under project rules, no DRC exclusions, no schematic/PCB mismatches or unconnected items. 631 routed segments, 55 vias, two thermal-relief GND pours. All 76 connected nets, including 65 GND pads, checked in the saved board. No surface-mount pads. Front positions and Seed socket positions are unchanged.
- All 328 schematic pins checked against the parent by function. A separate Gerber/Excellon check reconstructs copper after drilling, joins plated barrels and compares plotted connections to the schematic. This does not validate analog performance or physical fit.
- Additional optional checks: 34 pads under the raised OLED, nine under the raised Seed. The twelve jacks, SW1 and P1 lack library courtyards; the placement check uses body and cable envelopes instead. J8 and ENC1 custom footprints do not match the generic symbols' name filters. The 205 support leads were checked against front housings; minimum rear solder-pad to support-body box spacing is about 0.9 mm. Verify iron access and vertical stacking with real hardware.

Open `MesoShatter.kicad_pro` here; the project shares `../libs`. **Do not regenerate over manual edits.** From `MesoShatter-PCB/` on macOS, using KiCad's bundled Python and `rsvg-convert`:

```sh
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
# Only to rebuild the entire variant from the parent, positions CSV and fixed routes:
"$KPY" -B scripts/through_hole.py --overwrite
"$KPY" -B scripts/prototype_assembly.py
# To recheck and package the existing routed board, use a separate Python environment
# with gerbonara==1.5.0 and shapely==2.2.0:
python3 -B scripts/prototype_fab.py
```

The fixed route file is not an autorouter. Revisit traces, checks, assembly key, renders and fabrication ZIP after any design change. Gerbonara may warn about the position of KiCad's `G90` statement; drill positions are cross-checked against the copper and both masks.

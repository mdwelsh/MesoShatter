---
name: digikey
description: Check DigiKey catalog stock and the MesoSphere board's purchasing BOM. Use for DigiKey or parts purchasing requests in this repository.
---

# MesoSphere DigiKey assistant

Run from the repository root. `pcb/MesoSphere-PCB/bom.csv` is the design BOM; `pcb/MesoSphere-PCB/bom-digikey.csv` is the purchasing subset. Do not imply that subset covers the entire module.

Use `make digikey-check` for a read-only stock and price check, or `uv run --script pcb/MesoSphere-PCB/scripts/digikey.py call` for individual catalog queries. Report exact MPN, SKU, quantity, availability, MOQ and unresolved issues. Never print credentials or automatically substitute components. Reports are local under `build/digikey/mesosphere/`. Do not use old quotes or uploads from other boards. No live list is configured for this board: do not reuse, rename or edit another list, add to cart, or order.

# Cyber City: Water Storage and Distribution (OT/ICS demo)

Water station for the Cyber City tabletop model town, used for OT/ICS security demonstrations:
a main reservoir, a 12 V pump and two sector tanks, run by a Python/Modbus controller with an HMI.

## Layout

| Path | What it is |
|---|---|
| `water-station/` | Controller, process simulator, HMI and tests (v0.1, single tank). See `water-station/README.md` |
| `docs/` | Design notes and placement images |
| `scan/cyber-city-scan.stl` | Phone 3D scan of the current physical city (units: meters, about 1-2 cm accuracy). All builds must fit around the railroad loop |
| `docs/cyber-city-concept.md` | Original Cyber City concept: physical model town, parts list ideas, demo scenarios |

## Design documents (living docs)

These are Claude Docs owned by Greg. Ask him for access if a link doesn't open for you.

- Water System v0.2: Main Reservoir and Sector Tanks: https://claude.ai/artifact/6jyzf9PagHUtuUWWeVxS4s
- Wiring plan and parts list v1: https://claude.ai/artifact/E1hU19cAxLFsuHw7FxH3TT
- Presenter script and scenario design: https://claude.ai/artifact/7qxQYhgh94QBykQCRzXGaV
- Earlier reservoir draft: `docs/reservoir-design-v0.1.md`

## Safety

Everything near water runs at 12 V DC. Keep electronics above the water, use drip trays and a GFCI strip.
The software is deliberately insecure (no authentication) for the demos: only run it on an isolated network.

## Not in this repo

- The legacy Cyber City PDF: it contains lab credentials, so it stays out of version control. Never commit passwords, keys or `.env` files.

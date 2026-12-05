# Cyber City: Water Storage and Distribution (OT/ICS demo)

Water station for the Cyber City tabletop model town, used for OT/ICS security demonstrations:
a main reservoir, a 12 V pump and two sector tanks, run by a Python/Modbus controller with an HMI.

## Layout

| Path | What it is |
|---|---|
| `water-station/` | Controller, process simulator, HMI and tests (v0.1, single tank). See `water-station/README.md` |
| `docs/` | Design notes and placement images |

## Design documents (living docs)

- Water System v0.2: Main Reservoir and Sector Tanks: https://claude.ai/artifact/6jyzf9PagHUtuUWWeVxS4s
- Wiring plan and parts list v1: https://claude.ai/artifact/E1hU19cAxLFsuHw7FxH3TT
- Presenter script and scenario design: https://claude.ai/artifact/7qxQYhgh94QBykQCRzXGaV
- Earlier reservoir draft: `docs/reservoir-design-v0.1.md`

## Safety

Everything near water runs at 12 V DC. Keep electronics above the water, use drip trays and a GFCI strip.
The software is deliberately insecure (no authentication) for the demos: only run it on an isolated network.

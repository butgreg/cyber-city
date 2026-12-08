# Water Storage and Distribution

Water station for the Cyber City tabletop model town, used for OT/ICS security demonstrations:
a main reservoir beside the board feeding two elevated sector tanks, one in each half of the
city (west and east), through a 12 V pump. It is run by three AutomationDirect CLICK PLUS PLCs (one per site) with a
Python web HMI.

## Layout

| Path | What it is |
|---|---|
| `plc/` | Tag map (`TAG_MAP.md`) and the CLICK ladder programs (`plc/click/`) |
| `software/` | Emulated PLCs, process simulator, HMI and tests. See `software/README.md` |
| `docs/` | Design notes and placement images |

The city scan and the original concept are in [`../city/`](../city/).

## Design documents (living docs)

These are Claude Docs. Request access from the repository owner if a link does not open.

- Water System v0.5: Main Reservoir and Sector Tanks: https://claude.ai/artifact/6jyzf9PagHUtuUWWeVxS4s
  (Markdown snapshot: `docs/water-system-v0.5.md`, placement image: `docs/water-system-v0.3-placement.png`)
- Wiring plan and parts list v2 (three tanks): https://claude.ai/artifact/E1hU19cAxLFsuHw7FxH3TT
  (Markdown snapshot: `docs/wiring-plan-v2.md`; controller side replaced by `docs/click-wiring-v0.1.md`)
- Presenter script and scenario design: https://claude.ai/artifact/7qxQYhgh94QBykQCRzXGaV
  (Markdown snapshot: `docs/demo-scenarios.md`, two-tower CLICK build; the 8 Dec scenario-review
  edits are in the snapshot but not yet in the living doc)
- Earlier reservoir draft: `docs/reservoir-design-v0.1.md`
- Scenario review v0.1 (the five scenarios checked against the code, hardware and network plans,
  with fixes): `docs/scenario-review-v0.1.md`

## Safety

Everything near water runs at 12 V DC. Keep electronics above the water, use drip trays and a GFCI strip.
The software is deliberately insecure (no authentication) for the demos: only run it on an isolated network.

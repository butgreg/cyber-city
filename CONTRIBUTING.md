# Contributing to Cyber City

## Workflow

1. Create a branch from `main` named after your work, e.g. `power/relay-wiring` or `water/fix-hmi-trend`.
2. Keep changes inside your sector's folder where possible. Changes to `network/` or `city/` affect everyone, so mention them in the pull request.
3. Open a pull request and ask a teammate to review it before merging.

## Each sector folder should have

- `README.md`: what the sector does, how to run it, current status.
- `docs/`: design notes, wiring plans, parts lists, placement images.
- `software/` (if any): controller, simulator, HMI code, with a `requirements.txt` and tests.

## Never commit

- Passwords, API keys, tokens, Wi-Fi keys or `.env` files. Use placeholders like `CHANGE_ME` and keep real values local.
- The legacy CyberRange PDF (it contains lab credentials).

## Shared conventions

- Modbus TCP for controller traffic, ISA-style tag names (e.g. `LT-101`, `P-101`).
- Coordinate IP addresses and VLANs in `network/` before using them.
- Large files (scans, CAD) are fine as normal files up to about 50 MB. Ask before adding anything bigger.

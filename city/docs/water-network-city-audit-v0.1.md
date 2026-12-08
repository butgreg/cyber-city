# Water, Network, and City Audit (v0.1)

Status: **report-only audit against `main` commit `39b3186` (7 Dec 2026).** No code, ladder, or
wiring files were modified by this PR. Every finding carries file/line evidence or official
AutomationDirect hardware specifications; items requiring physical bench measurement are separated
under Potential Risks.

---

## Scope, baseline, and coverage

- **Target reviewed:** `water/`, `network/`, `city/`, and cross-references in root `README.md`
  (plus IP/register cross-checks against `emergency/docs/eas-proposal-v0.1.md`).
- **Context:** Post-migration check after commit `8ff4a1e` moved `water/` from OpenPLC + ESP32 RTUs
  to three donated CLICK PLUS kits (`C2-01CPU`, `C2-08DR-6V`, `C0-08CDR`, `C0-08SIM`) using `pyrung`.

### Baseline checks run

| Check | Command | Result |
|---|---|---|
| Python syntax check | `python3 -m py_compile water/plc/click/*.py water/software/*.py water/software/tests/*.py` | **Pass** (exit 0) |
| Exported CSV static check | Parsed `water/plc/click/export/{plc100,tower}/{main,nicknames}.csv` | **Pass** (`plc100`: 416 rungs / 574 CSV rows / 54 `math()` ops; `tower`: 13 rungs / 14 rows; all addresses inside `C2-01CPU` limits; all nicknames ≤24 chars; `Initial Value` / `Retentive` flags valid) |
| Unit test suite | `python3 -m unittest` / `pytest water/software/tests/test_click_program.py` | **Could not run** (`pytest`, `pymodbus`, `pyrung`, `pyclickplc` not installed on the audit host) |

### Coverage ledger

| Area | Status | Notes |
|---|---|---|
| `water/plc/click/` (`plc100.py`, `tower.py`, `alloc.py`, `export.py`, exported CSVs) | Reviewed | Full code & address-map inspection |
| `water/software/` (`tags.py`, `clickplc.py`, `click_station.py`, `hmi.py`, `hmi_static/index.html`, `process_sim.py`, `panel.py`, `modbus_image.py`, `tests/test_click_program.py`, `start_demo.bat`, `README.md`) | Reviewed | Full code inspection; static only (no runtime execution) |
| `water/docs/` (`click-wiring-v0.1.md`, `demo-scenarios.md`, `water-system-v0.5.md`, `wiring-plan-v2.md`, `drawings/interconnect.py`, `drawings/pid.py`, `drawings/schematics.py`) & `water/plc/TAG_MAP.md` | Reviewed | Full text/schematic-script cross-check |
| `network/` (`ip-plan-v0.1.md`, `README.md`) & `city/` (`click-plus-proposal-v0.1.md`, `concept.md`, `README.md`) & root `README.md` | Reviewed | Cross-sector consistency & IP/port check |

### What was NOT checked

1. **Runtime test execution:** `water/software/tests/test_click_program.py`, `export.py` strict
   validation, and live `process_sim.py` / `clickplc.py` / `hmi.py` runs were not executed because
   `pymodbus`, `pyrung`, and `pyclickplc` were not installed on the audit machine.
2. **Physical CLICK PLUS hardware & CLICK Programming Software import:** No `.ckp` build, step
   count check (against `C2-01CPU`'s 8,000-step ladder memory), scan-time measurement, or live
   Modbus TCP timeout test was run on real hardware.
3. **3D model and mechanical drawing scripts:** `city/cyber-city-scan.stl`,
   `water/docs/drawings/plan.py`, `water/docs/drawings/tower.py`, and
   `water/docs/reservoir-design-v0.1.md` were not audited for dimensional tolerances.
4. **Rendered PNG/SVG binary inspection:** `water/docs/drawings/*.png`, `*.svg`, and
   `water/software/hmi_screenshot.png` were audited through their generator scripts (`schematics.py`,
   `interconnect.py`, `pid.py`) and timestamps rather than pixel-by-pixel visual inspection.
5. **Other sectors:** `emergency/` internals, `power/`, and `transportation/` were outside scope
   except for verifying shared IP/register references.

---

## Confirmed defects

### F1 [Confirmed | S2 High] `C2-08DR-6V` has one shared relay common (`C2`), incompatible with dual-fuse `F3` + `F7` wiring

- **Where:** `water/docs/click-wiring-v0.1.md` lines 36, 54–57, 89–90.
- **Problem:** The wiring plan feeds PLC-100 `Y001` (`KP-101`) from fuse **`F7` (1 A)** and `Y002`
  (`XA-100` beacon) from fuse **`F3` (1 A)**. Per AutomationDirect's `C2-08DR-6V` datasheet, all
  four relay outputs (`Y001`–`Y004`) share **a single common terminal (`C2`)**—they are not
  individually isolated. Feeding two separate fuses upstream of `Y001` and `Y002` is physically
  impossible (paralleling `F3` and `F7` onto `C2` creates an unintended 2 A feed). In addition,
  `F7` (1 A) feeds all five interposing relays across the three PLCs (`KP-101`, `KV-201/202`,
  `KV-301/302` ≈ 0.75 A steady-state) plus `XA-100`/horn if consolidated, leaving thin headroom
  under `SHARE` mode and coil inrush.
- **Mitigation:** Feed `C2-08DR-6V` common `C2` from a single fuse (bump `F7` to **2 A**, or use
  one 1 A fuse per PLC) and either move `F3` downstream onto the `Y002` output wire / drop `F3`,
  **or** move `XA-100` to `C0-08CDR` `Y101` (which has its own separate relay common).
- **Owner decision needed:** Yes (fuse layout / output assignment).

### F2 [Confirmed | S2 High] Out-of-range write to `MODE_REQUEST` (`HR 1025`) glitches `mode` and stops a running pump before rollback

- **Where:** `water/plc/click/plc100.py` lines 272–321; `water/plc/click/export/plc100/main.csv`
  lines 72, 81–92.
- **Problem:** In `REMOTE` + `AUTO`, line 283 (`copy(H[MODE_REQ], mode)`) runs **before** the range
  check and rollback on lines 297–320. If any Modbus client writes an invalid value (e.g., `5`) to
  `HR 1025` while a fill is running:
  1. Line 283 sets `mode = 5`.
  2. Line 297 fails `H[MODE_REQ] <= 2` and line 319 restores `H[MODE_REQ]` to `1`, **but `mode`
     remains `5` for the rest of that scan**.
  3. `auto_m` and `man_m` both go FALSE (lines 361–364), lines 399–401 zero `target` and
     `fill_sec`, line 489–490 resets `cmd_pump` (stopping an active fill mid-cycle), line 523–524
     zeroes `since` (enforcing a 10 s `MIN_OFF_S` lockout), and line 609 publishes `5` to `S.Mode`
     (`DS2`).
  - `test_bad_setpoint_is_put_back` in `water/software/tests/test_click_program.py` (lines 253–259)
    only tests `MAX_FILL_S`, missing this scan-order bug.
- **Mitigation:** Compute `local` (`X201 OR ~X002`) first, move the `accept or refuse HMI writes`
  block (lines 293–320) **above** `mode` calculation (lines 272–291), re-run `export.py`, and add a
  regression test writing `Cmd.MODE_REQUEST = 5` while pumping in AUTO.

### F3 [Confirmed | S3 Medium] `hmi.py` writes setpoints one register at a time (`FC 6`), breaking valid float-height rescaling; `FT101_K` missing from HMI

- **Where:** `water/software/hmi.py` lines 36–39, 224–245; `water/software/hmi_static/index.html`
  lines 123–126; `water/plc/click/plc100.py` lines 306–320.
- **Problem:** `hmi.py` sends each setpoint in a separate `FC 6` (`write_register`) call. When an
  operator rescales jar float heights from the HMI (e.g., shifting `LSL_MM` `15 → 50` and
  `START_MM` `45 → 80` after measuring the jar per `water-system-v0.5.md` line 13), PLC-100 scans
  between writes, sees `LSL_MM (50) < START_MM (45)` fail on line 306, and rolls `LSL_MM` back to
  `15`, rejecting a valid batch with `"value out of range"`. Separately, `FT101_K` (`HR 1056`,
  added in `TAG_MAP.md` line 194 and `tags.py` line 144) is missing from `SETPOINTS` in `hmi.py`
  and `SP` in `index.html`, so it cannot be tuned from the HMI.
- **Mitigation:** Write the contiguous settings block (`Cmd.MIN_RUN_S`..`Cmd.FT101_K`) in a single
  atomic `FC 16` (`write_registers`) request and expose `ft101_k` in `hmi.py` and `index.html`.

### F4 [Confirmed | S3 Medium] Scenario 5 Recovery instructs HMI writes while `LOCAL` is active

- **Where:** `water/docs/demo-scenarios.md` lines 188, 197–201; `water/plc/click/plc100.py`
  lines 294–296.
- **Problem:** Step (2) flips SIM toggle 1 (`X201`) to `LOCAL`, making PLC-100 copy `Sh[1..39]`
  back over `H[1..39]` every scan. Step (3) then tells the presenter to *"write MODE_REQUEST = Auto
  and VENDOR_TEST = 0 from the HMI"* **before** step (5) returns the toggle to `REMOTE`. PLC-100
  will reject those writes (`hmi.py` displays `"station is in LOCAL"`), leaving `VENDOR_TEST = 1`
  frozen.
- **Mitigation:** Reorder Scenario 5 so the presenter verifies the vendor rule is revoked and
  returns the toggle to `REMOTE` *before* writing `MODE_REQUEST` / `VENDOR_TEST = 0` from the HMI,
  or clears `VENDOR_TEST` directly in CLICK Programming Software while in `LOCAL`.
- **Owner decision needed:** Yes (presenter script order).

### F5 [Confirmed | S3 Medium] Zeek detection sketch `Z3` (`Band_Frozen`) false-alarms during normal operation and assumes 1 Hz HMI polling

- **Where:** `water/docs/demo-scenarios.md` lines 25, 60, 117, 276–292; `water/software/hmi.py`
  line 34.
- **Problem:** `demo-scenarios.md` states 1 Hz HMI polling, but `hmi.py` line 34 polls at
  `POLL_S = 0.5` (2 Hz). `Z3` triggers `Band_Frozen` after `same_count == 30` identical `BAND_A`
  reads (**15 seconds** at 2 Hz), and—unlike the prose on line 117—never checks pump state or
  whether Tank A is calling. Because normal gravity draining across Band 2 takes ~2.6 minutes
  (`water-system-v0.5.md` line 19), `Z3` will fire repeated false alerts during Scenario 1 Normal
  Operation.
- **Mitigation:** Update `Z3` to compare PLC-100's HMI-facing `BAND_A`/`FLOATS` against PLC-200's
  raw `C11`–`C16` `FC 1` responses on the mirror port (no timing false positives), or align
  `POLL_S` and gate `Z3` on pump-off + calling state.

### F6 [Confirmed | S4 Low] `hmi.py` `command()` raises unhandled exceptions on malformed `/api/cmd` payloads

- **Where:** `water/software/hmi.py` lines 202–231.
- **Problem:** `Mode[v]` (line 203) and `int(v[k])` (line 227) run outside the `try:` block
  starting on line 231. Malformed payloads (e.g., `{"cmd":"mode","value":"BAD"}`) raise unhandled
  `KeyError`/`ValueError`/`TypeError` in `BaseHTTPRequestHandler` instead of returning a JSON error.
- **Mitigation:** Move `try:` above payload parsing/coercion and return `{"ok": False, "error": ...}`.

### F7 [Confirmed | S4 Low] Stale OpenPLC / Wi-Fi / RTU / port / load-budget references left across docs

- **Where:**
  - `water/docs/demo-scenarios.md` line 26 (mirrors *"Wi-Fi access point ports"*), line 68 (*"three
    field units"* instead of two tower PLCs), line 161 (*"After 3 missed polls"* vs. `hmi.py` lines
    80–85 marking lost on the 1st failed poll), line 197 (*"key switch to LOCAL"* vs. SIM toggle 1
    `X201`).
  - `README.md` (root) lines 11, 14–15 (still describes `water/` as *"Python/Modbus controller...
    Active, v0.1 software and v0.2 design"* and `network/` and `emergency/` as *"Not started"*).
  - `water/README.md` line 27 (still notes `demo-scenarios.md` as *"written for the single-tank
    v0.1 station"*).
  - `water/docs/water-system-v0.5.md` lines 206–236, 299–303 (old v0.3/v0.4 `RTU-100/200/300`
    tables with `A02YYUW` ultrasonics, `GPIO35/39`, and *"HMI on ICS VLAN 50"* remain directly under
    the updated CLICK paragraph).
  - `water/plc/TAG_MAP.md` lines 116, 118 (says `MASTER_BEAT`/`TOWER_BEAT` toggle *"every second"*,
    whereas `plc100.py:247` and `tower.py:80` use `rise(SC6)` = every **0.5 s**).
  - `water/docs/drawings/interconnect.py` line 72 (table lists PSU *"worst case ~5 A"* vs.
    `wiring-plan-v2.md` line 255 **~7.4 A**, now ~7.6–8.1 A with 5 interposing relays).
  - `city/docs/click-plus-proposal-v0.1.md` lines 7, 22, 26, 139 (still says *"Nothing in v1
    depends on this"* and *"alongside OpenPLC and ESP32s"* after Water moved to CLICK PLUS).
  - `network/docs/ip-plan-v0.1.md` lines 53, 55 (line 53 allows kiosk panel `.21` to PLC `.50`
    TCP 502 even though `.21` is a kiosk browser pointed at `hmi.py:8080`; line 55 leaves CLICK
    Programming Software port TBD — AutomationDirect's fixed Ethernet programming port is
    **UDP 25425**).
- **Mitigation:** Update the stale lines in one cleanup PR and document UDP 25425 in `ip-plan-v0.1.md`.

---

## Potential risks (verify on real CLICK PLUS hardware)

### R1 [Potential Risk | S2 High] Single-ring `Send`/`Receive` polling can let an offline `PLC-200` trip healthy `PLC-300` into failsafe

- **Where:** `water/plc/click/plc100.py` lines 224–245; `water/plc/click/export/plc100/main.csv`
  lines 37–48.
- **Risk:** `CommStep` cycles `0 (Recv PLC-200) → 1 (Send PLC-200) → 2 (Recv PLC-300) → 3 (Send
  PLC-300)`. When `PLC-200` is unplugged from the switch, `step 0` waits for CLICK's TCP connect
  timeout, and even after `step 0` errors (`C143`), `step 1` immediately runs a `Send` to the
  **same dead IP**—incurring two consecutive TCP timeouts before polling healthy `PLC-300`. If
  those timeouts exceed 3 s (`BeatStale`) / 5 s (`MasterLoss`), pulling Tank A's cable will raise a
  false COMMS alarm on Tank B and trip Tank B's failsafe. There is also no step-level watchdog timer
  if a CLICK `Send`/`Receive` stalls without setting `success`/`error`. Neither `VirtualNetwork`
  (0 ms failure) nor localhost `ClickServer` (`ECONNREFUSED`) models real dropped-SYN timeouts.
- **Unverified link:** Exact TCP connect timeout of `C2-01CPU` firmware to an unplugged switch port.
- **Mitigation:** On `Receive` error (`cstat[3]`/`cstat[11]`), skip that tower's `Send` step, add
  a per-tower retry backoff timer (e.g., 2–3 s), and add a step watchdog timer.

### R2 [Potential Risk | S2 High] 80 Hz `FT-101` ladder counting, `PC817` wiring polarity, and missing 5 V rail

- **Where:** `water/plc/click/plc100.py` lines 218–221; `water/docs/click-wiring-v0.1.md`
  lines 65, 131.
- **Risk:**
  1. `plc100` compiles to **416 rungs / 54 `math()` ops**. At ~80 Hz (`6.25 ms` half-period),
     ladder `rise(X003)` drops pulses if scan time exceeds ~5–6 ms, risking false `NO_FLOW` trips.
     Per the `C2-08DR-6V` datasheet, `X001`–`X004` are **100 kHz hardware High-Speed Counter inputs
     (`3 µs` response)**—configuring `X003` as a hardware HSC / Frequency Measurement input avoids
     scan-time pulse loss entirely.
  2. `click-wiring-v0.1.md` line 65 says *"Signal drives a PC817 input through 1k."* Because
     `YF-S401` is NPN open-collector, it must be wired **low-side** (`+V → 1 kΩ → PC817 LED+`,
     `PC817 LED− → YF-S401 signal`), not sourcing from the sensor output, or `X003` will read 0.
  3. All three 12 V→5 V buck converters were removed (`click-wiring-v0.1.md` line 131), so if the
     purchased `YF-S401` turns out to be 5 V-only (12 V is marked `GUESS`), no 5 V supply remains
     in the panel.
  4. `plc100.py:219` (`(CTD1 * DS1057 * 60) / 100 → DS3009`) uses integer literals into a 16-bit
     `DS`; confirm on hardware (or use `100.0` / clamp) so large `FT101_K` values cannot overflow.

### R3 [Potential Risk | S3 Medium] `C2-01CPU` hard limit of 3 simultaneous Modbus TCP server connections

- **Where:** `water/plc/TAG_MAP.md` lines 68–70; `network/docs/ip-plan-v0.1.md` line 53;
  `water/docs/demo-scenarios.md` line 305.
- **Risk:** Per AutomationDirect documentation, `C2-01CPU` Port 1 supports at most **3 simultaneous
  Modbus TCP server connections** (`SC92` turns ON when full) and **4 client connections**. In v2.x,
  `hmi.py` (persistent socket) + vendor attacker + `EAS` = **3/3 slots used**; any 4th client (e.g.,
  kiosk panel opening Modbus, an extra test script, or an unclosed socket) is rejected. Also note
  Modbus TCP Server is **disabled by default** on CLICK Port 1 and must be enabled in setup.
- **Mitigation:** Remove kiosk panel `.21` from TCP 502 in `ip-plan-v0.1.md` (HTTP to `hmi.py:8080`
  only), ensure scenario scripts close TCP sockets cleanly, and monitor `SC92`.

### R4 [Potential Risk | S4 Low] `AD1`/`AD2` divider loading (~5.33 V) and `C2-01CPU` 8,000-step memory check

- **Where:** `water/docs/click-wiring-v0.1.md` lines 66, 95–96;
  `water/plc/click/export/plc100/main.csv`.
- **Risk:** `C2-08DR-6V`'s `0–10 V` analog inputs have **40 kΩ** input impedance, loading a
  10 kΩ / 10 kΩ divider on 12.0 V down to **~5.33 V** (~5.19 V after 0.33 V drop on `W-B`) rather
  than ~6.0 V—still well above `3.0 V`, just expect ~5.2–5.3 V during bench checkout. Also confirm
  on first CLICK import that the 416-rung `plc100` ladder fits cleanly inside `C2-01CPU`'s
  **8,000-step** program memory budget.

---

## Recommendations for pictures, schematics, and drawings

| File(s) | Priority | Status & recommended update |
|---|---|---|
| `water/docs/drawings/pump-station-schematic.{png,svg}` & `tank-site-schematic.{png,svg}` (`schematics.py`) | **High — update before wiring** | Still depict the **retired ESP32 RTU build** (`RTU-100`/`RTU-200`, `Relay CH1/CH2`, `5V -> ESP32`, `PC817 IN1..IN4 -> GPIO13/32–39`, `33k/10k + 3.6V zener -> GPIO16`, and `F3 1A -> Relay CH2`). Redraw in `schematics.py` for CLICK PLUS (`KP-101`, `KV-x01/02`, `X001–X003`, `X101–X104`, `AD1/AD2` 10k/10k dividers, resolved single-common `C2` fuse wiring from F1, low-side `PC817` wiring for `YF-S401` from R2, and Cat5e `W-CA/W-CB` terminal labels) so nobody wires the real panel from the old ESP32 schematics. |
| `water/docs/drawings/interconnect-plan.png` (`interconnect.py`) | **Medium — update after F1** | Already updated for the three CLICK PLCs and Cat5e runs, except: (1) cable schedule row `PSU` (`interconnect.py:72`) says `worst case ~5 A` instead of ~7.6–8.1 A; (2) `W-CA/CB` (`interconnect.py:67`) lists `F7 1A` (update once F1 fuse sizing is chosen); (3) panel box is drawn at `20 × 15` (`interconnect.py:30`) vs. the `40 × 30 × 10 cm` panel estimate in `click-wiring-v0.1.md:43`. |
| `water/docs/drawings/water-v0.5-pid.png` (`pid.py`) | **Low — tag consistency** | `pid.py` lines 39 and 58 label the drip-tray floats **`LS-204`, `LS-304`, and `LS-105`**, whereas `wiring-plan-v2.md`, `click-wiring-v0.1.md`, `TAG_MAP.md`, and `interconnect.py` call them **`TF-A`, `TF-B`, and `TF-S`**. Align the tag names in `pid.py` and regenerate. |
| `water/software/hmi_screenshot.png` | **Low — refresh after F3** | Captured Dec 5 before the CLICK migration and `FT101_K`. Retake after adding `FT101_K` to the HMI Settings panel (F3) so `water/software/README.md` matches the live UI. |
| Older v0.2/v0.3/v0.4 placement & P&ID images (`water/docs/water-system-v0.2-placement.png`, `v0.3-placement.png`, `city-scan-water-station-placement*.png`, `drawings/water-v0.4-*.png`) | **Optional — tidy** | Fine to keep for design history, or move into an `archive/` subfolder (or note in `water/README.md`) so newcomers don't confuse v0.4 drawings with active v0.5/v0.6 docs. |

---

## Suggested next steps

1. **Decide owner items:** Resolve **F1** (`C2-08DR-6V` shared common / `F3` + `F7` fuse plan) and
   **F4** (Scenario 5 Recovery order while in `LOCAL`).
2. **Bench-test one CLICK PLUS kit:** Verify `C2-01CPU` program step count and scan time with
   `plc100` loaded, test `X003` hardware HSC mode for `FT-101` (**R2**), measure actual TCP timeout
   with an unplugged tower PLC (**R1**), confirm `AD1`/`AD2` divider readings (~5.3 V, **R4**), and
   confirm `C2-01CPU` Port 1 Modbus TCP Server enabled + 3-connection limit (**R3**).
3. **Code & doc follow-up PR:** Fix **F2**, **F3**, **F5**, **F6**, **F7** and add **R1**
   skip-on-error/backoff logic, re-run `export.py` and `test_click_program.py`, and regenerate the
   updated schematics (`schematics.py`, `interconnect.py`, `pid.py`).

---

## Implementation and verification notes (for follow-up PRs)

These notes capture the exact build/test commands, invariants, and wire addresses needed to
implement and verify fixes without introducing regressions:

1. **Required rebuild and test commands:**
   - After any edit to `water/plc/click/plc100.py` or `tower.py`, regenerate the exported CSVs so
     they stay in sync with the Python source:
     ```bash
     python water/plc/click/export.py
     ```
   - Run the full unit test suite from `water/software/` (requires `requirements.txt` installed):
     ```bash
     cd water/software && python -m unittest discover -s tests -v
     ```
   - Regenerate drawings from `water/docs/drawings/`:
     - `python schematics.py` (requires `schemdraw`) → updates `pump-station-schematic.{png,svg}`
       and `tank-site-schematic.{png,svg}`.
     - `python interconnect.py` and `python pid.py` (require `matplotlib`) → updates
       `interconnect-plan.png` and `water-v0.5-pid.png`.

2. **F2 rung-ordering invariant (`water/plc/click/plc100.py` lines 272–320):**
   - Keep `local` (`with rung(Or(local_sw, ~auto)): out(local)`) computed **before** the
     `accept or refuse HMI writes` block (lines 294–320).
   - Place the `fall(hmi_ok)` fallback (lines 286–291, dropping `H[MODE_REQ] == 2 → 1` in both `H`
     and `Sh`) **after** the rollback block and **before** `copy(H[MODE_REQ], mode)` (line 283), so
     an out-of-range write never leaks into `mode` and `fall(hmi_ok)` still works cleanly.
   - Regression test to add to `water/software/tests/test_click_program.py`: start a normal AUTO
     fill (`pump_running == True`), write `r.cmd(Cmd.MODE_REQUEST, 5)`, step `0.5 s`, and assert
     `r.mw(Cmd.MODE_REQUEST) == 1`, `r.st(Status.MODE) == 1`, and `r.plant.pump_running` stays True.

3. **F3 atomic `FC 16` setpoint write (`water/software/hmi.py`, `hmi_static/index.html`):**
   - In `water/software/tags.py` lines 132–144, `Cmd.MIN_RUN_S` (index `20`, `HR 1044`) through
     `Cmd.FT101_K` (index `32`, `HR 1056`) is a **contiguous 13-register block** (no overlap with
     the unused `13..19` gap).
   - Add `"ft101_k": Cmd.FT101_K` to `SETPOINTS` (`hmi.py:36–39`) and
     `["ft101_k", "FT-101 mL per 100 pulses"]` to `SP` (`hmi_static/index.html:123–126`).
   - For `cmd == "setpoints"`, build the 13-element list from current `mw[20:33]` overlaid with any
     keys supplied in `v`, send a single `client.write_registers(MW_BASE + Cmd.MIN_RUN_S, vals)`
     (`FC 16`), and keep the read-back verification (`hmi.py:239–244`). Suricata rule `W1` uses
     `modbus: access write`, which covers both `FC 6` and `FC 16`; keep the heartbeat at `HR 1024`
     as `FC 6` so Zeek `Z2` continues to match.

4. **F5 wire addresses for Zeek `Z3` (`water/docs/demo-scenarios.md` lines 276–292):**
   - `PLC-100` (`172.16.3.50`) polls `PLC-200` (`172.16.3.52`) status bits `C11`–`C16` using `FC 1`
     at 0-based wire coils **`16394`–`16399`** (`LSL_WET`, `FILL_POWERED`, `SUPPLY_POWERED`,
     `LSHH_HEALTHY`, `START_WET`, `STOP_WET`).
   - In `PLC-100`'s 27-register status read (`HR 0`–`26`) to the HMI (`172.16.3.20`), `PUMP_STATE`
     is `registers[3]`, `BAND_A` is `registers[10]`, and `FLOATS` is `registers[25]` (Tank A bits
     `0–5` in the same `C11`–`C16` order). Comparing `registers[25] & 0x3F` against `PLC-200`'s
     live `C11`–`C16` coils catches `VENDOR_TEST` immediately with zero polling-rate false alarms.

5. **R1 `CommStep` skip-on-error and backoff (`water/plc/click/plc100.py` lines 224–245):**
   - Replace the unconditional `Or(success, error) → next step` transition with:
     - `step == 0` (`Recv PLC-200`): on `cstat[2]` (success) → `copy(1, step)`; on `cstat[3]`
       (error) → `copy(2, step)` (skip `Send PLC-200`) and start a per-tower retry backoff timer
       (e.g., 2–3 s) so healthy `PLC-300` keeps getting polled well under 1 s.
     - `step == 2` (`Recv PLC-300`): symmetric (`cstat[10]` → `3`; `cstat[11]` → `0` + backoff).
   - Add a step-level watchdog timer (e.g., `step` unchanged while `receiving`/`sending` for >N s)
     that advances `step` so a hung transaction cannot freeze the ring permanently.


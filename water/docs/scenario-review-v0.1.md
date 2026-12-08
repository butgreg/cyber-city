# Water scenario review v0.1

Status: **review plus fixes, 8 Dec 2026, against `main` `39b3186`.** Read together with the audit
in PR #6 (`city/docs/water-network-city-audit-v0.1.md`), the execution risks in PR #7
(`water/docs/v1-execution-risks-v0.1.md`), the cross-sector links in PR #8 and the parts list in
PR #9. This review looks at the five presenter scenarios (`demo-scenarios.md`) end to end: does the
code, the hardware plan and the network plan let them run as scripted?

## How it was checked

| Check | Result |
|---|---|
| Unit tests on `main` (`python -m unittest discover -s tests`, pyrung 0.22.0, pyclickplc 0.13.1, pymodbus 3.x) | 30 of 30 pass (274 s). PR #6 could not run them |
| `python water/plc/click/export.py` | No findings for either program |
| Probe scripts against the repo's own test rig: attacks on the shadow block, out-of-range writes, the scenario 1 setup, the scenario 2 and 3 timeline, the XL lamp in normal running | Results below. The probes became the tests in `TestScenarioReview` |
| New tests against the old ladder | 5 of the 7 fail on `main` (one per fix) and pass with this change; the other 2 are scenario guards that pass on both |
| `vendor.py` and `baseline.py` against the one-PC simulator (`process_sim.py --speed 4`, `clickplc.py`) over Modbus TCP | Attack, LOCAL recovery, shadow-write rejection, baseline apply and check all behave as described |

Simulator numbers assume the GUESS flows (fill about 0.8 L/min, demand 150 mL/min). The real
numbers come from the wet bench gate (M1); re-time the scenarios after it.

## Findings

| ID | Severity | Finding | Status in this PR |
|---|---|---|---|
| S1 | High | Writes to PLC-100's shadow block bypass LOCAL and the range checks, and can lock the HMI out | **Fixed** in the ladder, tests added; residual noted |
| S2 | High | VENDOR_TEST and every other request survive a power cycle; VM snapshots and a CLICK project compare do not show or undo an attack | **Fixed** (cleared at power-up) and `baseline.py` added |
| S3 | Medium | The scenario 1 setup (`panel.py demand a 500`) false-trips the flow-mismatch leak trip | **Doc fix**: limit documented, setup changed to 300, test added |
| S4 | Medium | Scenarios 2 and 3 cannot run back to back as written; the 20-minute plan has no time for refills | **Doc fix**: running order 1, 4, 2+3, 5 proposed; `vendor.py attack` built for it |
| S5 | Low | In scenario 3 only Tank A lies; the rest of the screen shows an incident | **Doc fix**: wording, plus an optional quieter attack for the team to decide |
| S6 | High (schedule) | The scenario automation did not exist (attack scripts, reset to baseline, console, router toggle, detection configs) | **Partly built**: `vendor.py`, `baseline.py`, `golden.json`. Console, router toggle and Zeek/Suricata files still open |
| S7 | Medium | Scenario 4's cable pull conflicts with the hypervisor plan (HMI VM on a shared trunk) | **Doc fix**: injection options written into scenario 4 |
| S8 | Low | Smaller items: detection rule gaps, the mirror requirement, the lamp in normal running, visibility | **Doc fix**: W5 added, mirror note, presenter notes |

### S1. The shadow block bypasses LOCAL and the range checks

PLC-100 keeps the last accepted copy of the HMI requests in DS2025-DS2064. On a CLICK every DS
address is a holding register (HR n = DS n+1), so this block is HR 2024-2063 and any Modbus client
can write it.

Before this change (all reproduced in the test rig on `main`):

- **LOCAL.** In LOCAL the ladder copied the shadow block over the requests every scan. Writing
  HR 2034 = 1 and HR 2035 = 0 turned the vendor test mode on and closed Tank A's supply valve, and
  writing the shadow RESET (HR 2030) cleared a latched pump trip. A direct write to HR 1034 was
  correctly put back. Scenario 5's line "the station only takes orders from a person standing here" was not true.
- **REMOTE.** On a refused write the ladder copied the shadow block back without checking it.
  Writing shadow NO_FLOW = 0 and FILL_TIMEOUT_S = 30000, then any out-of-range request (PRIORITY = 7),
  put both values into effect. That disables the no-flow and fill-timeout leak trips.
- **HMI lockout.** After that, every HMI write was refused, including MODE = OFF, because the
  invalid values kept failing the check and `hmi.py` writes one register at a time.

The fix (`water/plc/click/plc100.py`):

- The shadow block is range-checked with the same limits as the request block. If it fails, it
  falls back to the defaults written in the program, so the HMI can always recover.
- In LOCAL (and whenever HOA is not in AUTO) the operating requests come from constants in the
  program (`LOCAL_REQUESTS`): AUTO, no manual requests, ACK and RESET ignored, both fills and
  supplies on, priority Tank B, test mode off. Program constants are the only values a Modbus
  write cannot reach. Settings (index 20-39: timers, float heights, FT101_K) keep their last
  accepted, range-checked values.

Behaviour change to know: turning LOCAL on, or HOA to OFF or HAND, now also puts the operating
requests back to those constants. A sector supply closed from the HMI reopens in LOCAL. In
scenario 5 this is what clears the test mode (S2, S4).

Residual: in LOCAL an attacker can still change a setting **within its valid range** by writing
the shadow block, for example NO_FLOW = 1500 to cause no-flow trips. The hardware protection is
unaffected. Detection rule W5 (below) alerts on any write outside HR 1024-1063. A real site would
back LOCAL with hardware, for example by cutting the remote link.

### S2. Attack state survives a restart; a project compare reports "no change"

The HMI request block is retentive (`nicknames.csv`: DS1025-DS1064 `Retentive = Yes`). The first
scan reloaded defaults only when INIT_MARK was missing and cleared only the manual requests, ACK and
RESET. So VENDOR_TEST = 1 left by an attack or a rehearsal came back after a power cycle, and the next
demo would start with Tank A frozen on screen. The test rig showed this with `PLC.reboot()`.

- The IP plan says VM snapshots mean "nothing from an earlier session or attack stays armed".
  That holds for the VMs, not for the PLCs.
- Scenario 5 planned a CLICK project compare against the golden copy. The attacks change data,
  not the program, so the compare would report a match: a misleading all-clear.

Fixed: the first scan also clears VENDOR_TEST (other settings stay retentive). Added
`water/software/baseline.py` with `golden.json`:

- `check` compares requests, settings and the shadow block with the known-good file and the
  station state (LOCAL, mode, latched trips). It prints a settings fingerprint for the scenario 5 line.
- `apply` writes the known-good values (settings in one FC 16 request, as audit F3 recommends for
  the HMI) and a RESET, then checks.
- `save` records the values after commissioning.

Run it from the HMI machine before every demo and rehearsal.

### S3. The scenario 1 setup false-trips the leak protection

`panel.py demand a 500` (the scenario 1 setup) raised the flow-mismatch leak trip (ALARMS2 bit 12)
about 85 s in. The pump latched off and both towers ran empty. 400 did the same; 300 ran clean.

The cause: the flow-mismatch check compares delivered water with the sector's demand estimate,
which is learned between floats and starts at 150 mL/min. After a sudden demand increase the
estimate lags, so water the town really used looks like a leak. The check trips when

    (fill flow - learned demand) / (fill flow - real demand) > 1.5

so a step is safe while the real demand stays below **fill − (fill − learned demand) / 1.5**. That
is about 368 mL/min in the simulator (fill 805 mL/min) and about 283 mL/min at the 0.55 L/min fill
the PR #9 valve estimate suggests. On the real board demand is the HV-x03 needle valve, turned by
hand, and PR #9 estimates the supply valve passes at most about 0.4 L/min under gravity.

Changed: scenario 1 uses 300 in the simulator, the limit is written into TAG_MAP (alarm bit 6), and
`test_scenario1_demand_setting_runs_without_trips` guards it. The leak logic is unchanged: it is
the damage-review C1 protection. Set the real demand from the M1 bench numbers.

### S4. Scenarios 2 and 3 back to back, and the running order

With the pump stopped at 150 mL/min per sector, Tank A goes from mid-band to the 45 mm float in
about 80 s and to the 15 mm floor in about 220 s (simulator). Scenario 2 lasts 4 minutes, so when it
ends Tank A is at the floor. Scenario 3's script waits for Tank A to be mid-band, which never
happens without a refill. Refilling both towers takes about 2-3 minutes, which the 20-minute plan
does not include, and scenario 4 starts "from baseline" after scenario 3 drained both towers.

Proposed running order: **1, 4, then 2 and 3 as one attack, then 5.**

- Scenario 4 runs while the towers are full.
- The attack freezes Tank A's display first, then stops the pump (`vendor.py attack a`, which
  waits for Tank A to finish a fill).
- Recovery follows directly and does the refill. No re-stage is needed.

Timeline of the combined attack (simulator, from Tank A 69 mm and Tank B 86 mm):

| Time after the attack | What happens |
|---|---|
| ~80 s | XL-203 (Tank A 45 mm float lamp) lights |
| ~125 s | XL-303 (Tank B) lights |
| ~170 s | Beacon on (the real Tank A LOW; VENDOR_TEST hides it only on the HMI) |
| ~215 s | Tank B LOW on the HMI |
| ~220 s | Tank A EMERGENCY on the HMI and the west lights go out (VENDOR_TEST hides only LOW) |

`test_combined_attack_lamp_lights_before_the_beacon` checks that the lamp comes first and the
display stays frozen.

### S5. Scenario 3: the screen is not "all is well"

During the attack the screen shows MANUAL, pump OFF, Tank B draining and then LOW, and the beacon
on. Only Tank A's band is false. The script says "the screen says this tower is fine", which is
accurate, but an operator would already see an incident.

Optional, for the team to decide (not built):

- **The quieter attack.** Stay in AUTO. Set VENDOR_TEST = 1 and FILL_ENABLE_A = 0. Tank A stops
  calling, so there is no LOW and no beacon. The pump keeps cycling Tank B normally. The float lamp
  is then the only sign until the west lights go out.
- **What it needs.** The test mode would also have to hide Tank A's fill-enable state, which the
  HMI shows as a button.
- **The trade.** The beacon no longer fires during the attack.

### S6. The scenario automation did not exist

None of these existed on `main`:

- `vendor_stop.py` and `vendor_freeze.py`
- the console buttons (Vendor login, Hide it, Revoke vendor, Re-stage, Reset to baseline)
- the EdgeRouter X #1 vendor-rule toggle
- a known-good restore and check
- Zeek and Suricata configuration files

Built here:

- `water/software/vendor.py`: `status`, `stop`, `freeze`, `attack`; FC 6 writes, closes its socket.
- `water/software/baseline.py`: `check`, `apply`, `save`.
- `water/software/golden.json`.

Still open:

- The presenter console.
- The router toggle: EdgeOS over SSH or its API, with credentials kept local per CONTRIBUTING.
- Zeek and Suricata files built from the appendix sketches and tested on captured traffic.

### S7. Scenario 4 and the hypervisor plan

In the IP plan the HMI is a VM whose VLAN 30 traffic shares the host's port 1 trunk with the vendor
VLAN and the management network. Pulling that cable, or disabling its switch port, also cuts the
vendor host and the path to the Zeek web UI.

The options are written into scenario 4:

- Take the HMI VM's link down from the console (Proxmox `link_down=1` on its NIC). The mirror NIC
  stays up, so detection Z2 still fires.
- Or run `hmi.py` on its own small box with its own cable, if the cable pull should stay visible.

### S8. Smaller items

- **Mirror.** One mirror of PLC-100's switch port carries every flow the scenarios use (HMI,
  vendor, PLC-100 to towers). Only W4 needs the tower PLC ports. This lowers the multi-port mirroring
  requirement in PR #7 for v1.
- **W2 and W1.** W2 keys on start address 1034, so a block write starting below it, or a write to
  the shadow copy (HR 2034), does not match. W1 still alerts on any non-HMI writer, but not on a
  compromised HMI.
- **W5 added.** Any write to PLC-100 outside HR 1024-1063, from any host.
- **XL lamps in normal running.** XL-203 and XL-303 light for a few seconds whenever a tower calls
  (1-2 % of the time, up to 8 s, in a 15-minute simulator run). Point this out in scenario 1 so the
  steady glow in scenario 3 means something.
- **Visibility.** 95 mm jars are hard to read from the back of a room; a camera on the towers to
  the projector helps.
- **Gateway.** PLC-100 must have its gateway set to 172.16.3.1 to answer the routed vendor host.
  The software README's loading steps already say so; scenario 2 now points to it.

## Relation to the audit (PR #6)

- **F2** (out-of-range MODE_REQUEST stops a fill) is fixed here, because the fix sits in the same
  rungs as S1. The mode is now decided after the write checks, and a regression test is added.
- **F4** (scenario 5 writes from the HMI while in LOCAL) no longer arises. LOCAL itself now clears
  the test mode and restores AUTO, and the scenario 5 steps are rewritten.
- **Unchanged here:**
  - F1 (shared relay common), F3 (atomic HMI setpoint writes; `baseline.py` already writes settings
    atomically), F5 (Z3 false alarms), F6, F7.
  - R1 to R4.
- **Step count.** The ladder grew from 575 to 627 CSV rows. The 8,000-step check on a real
  C2-01CPU (R4) still applies.

## Still open

Owner decisions:

- [ ] Adopt the running order 1, 4, 2+3, 5.
- [ ] The quieter scenario 3 attack (S5), or keep the current one.
- [ ] Scenario 4 injection: VM link down, or a separate HMI box.

Build and bench:

- [ ] Presenter console and the EdgeRouter vendor-rule toggle.
- [ ] Zeek and Suricata files from the appendix (W1 to W5, Z1 to Z4), tested on captured traffic.
- [ ] After M1: set the real demand inside the S3 limit, re-time the scenarios, then
      `baseline.py save` the commissioned settings.

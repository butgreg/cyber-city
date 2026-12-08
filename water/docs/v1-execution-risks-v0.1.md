# Water Station v1 — Execution Risks and Gatekeeper Checks (v0.1)

Status: **awareness and pre-build risk checklist (7 Dec 2026, against `main` `39b3186`).**
Complements the technical code/wiring audit in PR #6 (`city/docs/water-network-city-audit-v0.1.md`).

## Context

The v0.6 CLICK PLUS architecture (`water/plc/click/`, `water/docs/click-wiring-v0.1.md`,
`water/docs/water-system-v0.5.md`) is logically sound: hardware safety sits below software, moving
to float-only screw-lid jars and three wired CLICK PLUS PLCs removed the main demo-day failure
modes (glued tank leaks, ultrasonic blind zones/condensation, and venue Wi-Fi), and the `pyrung`
ladder + simulator workflow makes software changes fast to test.

At this stage, **the main risks to finishing v1 on time are physical and hardware bring-up, not
control software.** This document flags the four execution risks to clear early so build effort is
not wasted on rework.

---

## 1. Zero-pressure gravity valves and continuous-duty coil heat (highest physical risk)

- **Why it matters:** A ~140 mm jar produces only ~1–2 kPa (~0.2 psi) of gravity head. Budget
  "zero-pressure" 12 V NC solenoids often have small (~1.5 mm) orifices that choke gravity drain
  and fill rates, and the two supply valves (`XV-202`, `XV-302`) stay energized continuously for
  the entire demo—budget coils can heat up sharply at 100% duty, threatening nearby 3D-printed
  valve-house covers (even in ASA if clearance or ventilation is tight). In addition, the candidate
  Amazon valve in `wiring-plan-v2.md` is currently out of stock.
- **Gatekeeper check (review item M1):** Buy **1 pump + 1 candidate zero-pressure 100%-duty
  valve** first. Before ordering the other 3 valves or printing the ASA valve houses, confirm on
  the bench:
  - Gravity drain rate at ~70 mm head meets the ~0.15 L/min demand target (and full tower drain for
    `SAFE_TO_LIFT` finishes in an acceptable time).
  - Pump fill rate meets ~0.8 L/min without overheating or over-drawing the 12 V supply.
  - Coil and enclosure temperatures stay safely below ~60 °C after 30 minutes continuously
    energized.
- **Sourcing fallback:** If no verified 0 psi 100%-duty valve is in stock on Amazon, check real
  spec-sheet distributors (U.S. Solid continuous-duty lines, McMaster-Carr, or Tameson). Avoid
  pilot-operated plastic 12 V valves (e.g., standard ~3 psi minimum-differential valves), which
  will not open under gravity head.

---

## 2. First real CLICK PLUS hardware bring-up (emulator vs. firmware gap)

- **Why it matters:** All 30 tests so far have run in `pyrung` emulation, not on physical
  `C2-01CPU` + `C2-08DR-6V` hardware. Several hardware-only limits cannot be caught by the
  simulator:
  - **Ladder memory & scan time vs. 80 Hz `FT-101` pulses:** `plc100` exports to 416 rungs / 54
    `math()` instructions. Verify it fits cleanly inside `C2-01CPU`'s **8,000-step** memory limit
    and check real scan time. At ~80 Hz (`6.25 ms` half-period), ladder `rise(X003)` risks dropping
    pulses and causing false `NO_FLOW` pump trips; plan to use `C2-08DR-6V`'s built-in **100 kHz
    hardware High-Speed Counter** mode on `X003` instead.
  - **Real Ethernet TCP timeout cascade:** Pulling `PLC-200`'s cable on a real switch causes
    dropped SYNs (multi-second TCP timeouts), unlike localhost `ECONNREFUSED` or `VirtualNetwork`
    0 ms failures. Verify unplugging `PLC-200` does not starve healthy `PLC-300` past PLC-100's 3 s
    `BeatStale` alarm or `PLC-300`'s 5 s `MasterLoss` failsafe.
  - **Relay common & schematics mismatch:** `C2-08DR-6V` `Y001`–`Y004` share **one common (`C2`)**,
    which conflicts with feeding `Y001` from `F7` and `Y002` from `F3` in `click-wiring-v0.1.md`,
    and `pump-station-schematic` / `tank-site-schematic` still show the retired ESP32 wiring.
  - **Port 1 defaults & 3-connection limit:** Modbus TCP Server is disabled by default on
    `C2-01CPU` Port 1 and supports at most **3 simultaneous server connections** (`SC92`).
- **Gatekeeper check:** Bring up **one CLICK PLUS kit on the bench** (24 V supply, load `plc100`
  in CLICK Programming Software, enable Modbus TCP Server, test `X101–X104` at 12 V and `AD1`/`AD2`
  divider readings ~5.3 V, test unplugging a second CLICK on the switch) and redraw `schematics.py`
  for CLICK PLUS **before cutting panel wire**.

---

## 3. Physical assembly and commissioning time

- **Why it matters:** Even with donated PLCs (~$306 remaining parts estimate), the physical build
  is substantial:
  - Printing ASA towers, stands, roofs, pipe bridge, vented valve houses, and junction boxes
    (requires an enclosed, ventilated printer; ASA warps if rushed).
  - Wiring 3 CLICK PLCs, 11 automotive relays with flyback diodes, 12 inline fuses, 13 float
    switches, 4 solenoids, 10k/10k dividers, low-side `PC817` for `FT-101`, and Cat5e/18 AWG runs
    across a hinged 47-degree board with strain-relieved service loops.
  - Standing up EdgeRouter X #1/#2 firewall rules, switch mirroring, and Zeek + Suricata capture
    and validating the detection rules against real packet captures (none of the Suricata/Zeek
    sketches in `demo-scenarios.md` have been run on live traffic yet).
- **Mitigation:** Budget dedicated bench-wiring, 24-hour jar leak-test, and network-capture
  rehearsal days separately from coding; treat "dry-wired panel + live PLC Modbus + Zeek alerts" as
  an intermediate milestone before adding water.

---

## 4. Legacy network gear and host-machine unknowns

- **Why it matters:** Several v1 networking items in `network/docs/ip-plan-v0.1.md` are still
  unconfirmed:
  - **Legacy Ubiquiti switch:** Exact model, working port count (needs 7–8 ports with wired PLCs +
    hypervisor + mirror + optional kiosk), 802.1Q VLAN trunk support, and multi-port mirroring
    covering all three PLC ports + HMI port.
  - **Host architecture:** Whether v1 runs on a presenter laptop (needs 2 wired NICs: VLAN trunk +
    mirror port) or the proposed Proxmox host (32 GB RAM if Security Onion, 4–8 GB for plain Zeek +
    Suricata), and where Windows CLICK Programming Software runs (`172.16.99.30` VM vs. laptop).
  - **Existing lights Pi overlap:** Whether tank service-light LEDs share buildings with the
    existing lights Pi or use separate LEDs (`wiring-plan-v2.md` open item).
- **Mitigation:** Back up, inspect, and confirm the Ubiquiti switch and EdgeRouter X units early
  (before buying any extra NICs or switches), and settle the host machine + lights-Pi decision
  before finalizing the board layout.

---

## 5. Scope discipline (v1 vs. v2.x)

- Keep `power/`, `transportation/`, `emergency/`, and optional Proxmox/LLM jump-host automation
  strictly **parked for v2.x** until `water/` v1 completes a full, repeatable 20-minute wet
  rehearsal (all 5 scenarios in `demo-scenarios.md` plus hardware interlock checks).

---

## Pre-build Go / No-Go summary

- [ ] **Wet bench gate (M1):** 1 pump + 1 zero-pressure 100%-duty valve pass flow, gravity drain,
      and 30-min heat test.
- [ ] **CLICK bench gate:** `plc100` loads on a real `C2-01CPU` inside 8,000 steps; `FT-101` pulse
      path (HSC vs. ladder) verified; unplugged-tower TCP timeout tested (`R1`); `F1` fuse/common
      decision settled and `schematics.py` redrawn.
- [ ] **Network gear gate:** Legacy Ubiquiti switch model, port count (≥8), VLANs, and multi-port
      mirroring confirmed; presenter laptop vs. Proxmox host decided.
- [ ] **Dry rehearsal gate:** Panel wired dry, `hmi.py` + attack scripts + Zeek/Suricata rules
      verified on real mirrored traffic before filling the jars.

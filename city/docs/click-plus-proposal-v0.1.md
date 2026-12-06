# CLICK PLUS PLC and LLM-Assisted Controller Proposal v0.1

Status: **the water station moved to CLICK PLUS on 6 Dec 2026** (three donated kits, see the Water
row below and `water/plc/TAG_MAP.md`). The other sectors in this proposal are parked for Cyber City
v2.x. Marked **GUESS** where a number, price or choice still needs checking.

**Nothing in v1 depends on this.** Every address follows [`network/docs/ip-plan-v0.1.md`](../../network/docs/ip-plan-v0.1.md).

**Depends on proposals not yet adopted.** The Proxmox host, the LLM jump host (`172.16.99.11`) and the
engineering VM (`172.16.99.30`) are proposals in the IP plan's Hypervisor section, not decisions. Without
them, CLICK Programming Software runs on a Windows laptop and LLM tools draft files for a person to load;
nothing else in this proposal changes.

## Summary

This proposal evaluates adding real DIN-rail industrial PLCs — specifically **AutomationDirect CLICK
PLUS** — into future Cyber City sectors (`power/`, `transportation/`, `emergency/`), alongside a
companion set of software and hardware options (**OpenPLC**, **Arduino Opta**, **CLICK PLUS +
`C2-NRED`**, **AutomationDirect Productivity**, and **BRX / Do-more**) chosen to support
**LLM-assisted configuration, testing, and Git-tracked automation**.

Why add real industrial PLCs alongside OpenPLC and ESP32s:

- **Visible hardware realism:** Visitors see actual DIN-rail industrial controllers and I/O modules,
  not only Pis and dev boards.
- **Mixed-vendor OT network:** Running OpenPLC, ESP32 RTUs, and commercial PLCs on separate VLANs
  produces realistic, varied Modbus TCP traffic and asset fingerprints on the Zeek/Suricata mirror
  port.
- **Built-in hardening demos:** CLICK PLUS includes native IP allow-lists, port management, and
  encrypted project passwords, enabling a clean "unhardened vs. hardened" demonstration on real
  controller firmware.

---

## Sector-by-sector fit for CLICK PLUS

| Sector | Subnet / Controller IP | CLICK PLUS fit | Rationale |
|---|---|---|---|
| **Power / Substation** (`power/`) | VLAN 10, `172.16.1.50` (**GUESS**) | **Best fit** | Feeder breakers, neighborhood lighting zones, backup transfer, and the cross-sector dependency cutting power to the water pump (`city/concept.md`) are pure discrete ladder logic with interlocks. One CLICK PLUS + relay outputs + 12 V-tolerant inputs covers the whole substation over native Modbus TCP 502. |
| **Transportation / Railroad** (`transportation/`) | VLAN 20, `172.16.2.50` (**GUESS**) | **Great fit** | Track occupancy sensors, crossing gate/flashing-LED interlocks, and local-protection-over-bad-remote-commands (`city/concept.md`) are textbook ladder logic where a dedicated hardware PLC demonstrates availability when supervision drops. |
| **Emergency Alert System** (`emergency/`) | VLAN 40, `172.16.4.50` | **Good fit (hybrid)** | CLICK PLUS can run **Modbus TCP server** (to the HMI) and **Modbus TCP client** (read-only polls of Water `172.16.3.50` HR 0, 4, 5) simultaneously, while enforcing the two-step arm/confirm, 3 min siren timeout, and `HS-401` hardware disable (`emergency/docs/eas-proposal-v0.1.md`). Adding a **`C2-NRED`** option module recreates Scenario **E3** (unauthenticated Node-RED foothold) on real PLC hardware. Keep the salvaged touchscreen Pi for the operator UI and TTS audio. |
| **Water** (`water/`) | VLAN 30, `172.16.3.50`, `.52`, `.53` | **Moved to CLICK (6 Dec 2026)** | Three donated kits, one per site (C2-01CPU, C2-08DR-6V, C0-08CDR, C0-08SIM). PLC-100 is the controller and pump station I/O and polls PLC-200 and PLC-300 with round-robin Send/Receive, one request at a time. The ladder is written in Python with pyrung (`water/plc/click/`), tested against the simulator and exported as nickname and ladder CSVs. Holding register numbers are unchanged from the OpenPLC build (HR n = DS n+1). The OpenPLC program is kept at git tag `openplc-final`. No `C2-NRED`: the single option slot holds the C2-08DR-6V. |

---

## Electrical safety and I/O compatibility

Cyber City's top-level safety rule (`README.md`) keeps everything near water or within reach at
**12 V DC or lower**, with mains power restricted to wall adapters on a GFCI strip.

CLICK PLUS requires careful voltage planning to respect that rule:

1. **24 V DC CPU power:** CLICK PLUS CPUs (`C2-01CPU` / `C2-02CPU` / `C2-03CPU`) require **24 V DC**
   (20.0–28.0 V DC). Mount the PLC and its 24 V DC DIN/wall power supply in an **enclosed, off-board
   control panel** away from water and visitor hands.
2. **Avoid 24 V-only option-slot DC input cards for 12 V board signals:** Option-slot combo cards
   such as `C2-14D1` have 24 V DC inputs (ON > 19.0 V DC) and will **not** reliably read 12 V DC
   switches or sensors from the board.
3. **Use 12–24 V DC stackable inputs:** The stackable **`C0-08ND3`** (8-point DC input, sinking or
   sourcing, two isolated commons) accepts **10.8–26.4 V DC** (ON > 8.0 V DC, OFF < 3.0 V DC) and
   reads Cyber City's 12 V DC field signals directly without level shifting.
4. **Use dry-contact relay outputs for 12 V loads:** Stackable **`C0-08TR`** (8-point Form A, 1 A)
   or **`C0-04TRS`** (4-point Form C isolated, 7 A) modules switch the board's separate fused
   12 V DC bus cleanly while keeping the PLC's 24 V DC rail electrically isolated from the model.
5. **Inductive suppression:** Keep external **1N4007 flyback diodes** across every 12 V DC relay
   coil, solenoid, or motor load (matching `water/docs/wiring-plan-v2.md`) to protect relay contacts
   and prevent electrical noise from disrupting Ethernet/Modbus traffic.

---

## Networking, Modbus TCP, and demo considerations

- **Simultaneous Client + Server:** An Ethernet CLICK PLUS CPU serves Modbus TCP on port 502 while
  also issuing `Send` / `Receive` client polls to other PLCs or RTUs.
- **Connection limit:** CLICK PLUS Ethernet ports cap simultaneous TCP sessions at roughly **3–4
  concurrent connections** (**GUESS**: the CPU spec sheet does not state a number; check the user manual) (including HMIs, cross-sector polls, and the programming software). Keep
  polling clients disciplined so sockets are not exhausted during a demo.
- **Non-buffered client instructions:** `Send` and `Receive` instructions are non-buffered; ladder
  logic must sequence multiple polls round-robin using Busy/Done/Error interlock bits.
- **Fixed Modbus register map:** CLICK uses fixed memory-to-Modbus mappings (`DS`, `DD`, `DF`, `C`,
  `X`, `Y`) rather than OpenPLC's `%QW`/`%MW` layout. Each CLICK sector needs its own `TAG_MAP.md`
  as the single source of truth.
- **Static native MQTT:** Native CLICK PLUS MQTT topic strings are hardcoded in the `.ckp` project
  and cannot be changed at runtime from ladder logic. Use `C2-NRED` if dynamic topics or custom JSON
  payloads are needed.
- **OPC UA is server-only:** The `C2-OPCUA` option module serves tags to SCADA/historian clients but
  cannot initiate client reads/writes.
- **Security demo ("Before vs. Hardened"):** Run attack scenarios with Modbus TCP open (matching
  water's deliberately insecure setup), then demonstrate hardening by enabling CLICK PLUS's IP
  allow-list (permitting only the supervisory HMI and approved read-only peers) and disabling unused
  ports/protocols.

---

## LLM-assisted configuration and controller options

A major goal for Cyber City 2.0 is letting teammates and LLM tools (operating through the
proposed management-plane **LLM jump host** at `172.16.99.11` under human approval) help generate, review,
test, and iterate on sector configurations quickly.

### Where plain CLICK PLUS hits a wall for LLMs

AutomationDirect's **CLICK Programming Software** is free, **Windows-only**, and stores projects in
a proprietary binary **`.ckp`** format with no headless CLI compiler.

- **What an LLM *cannot* do on plain CLICK PLUS:** Directly emit a ready-to-flash `.ckp` binary or
  compile/download ladder logic from Linux without the Windows GUI.
- **What an LLM *can* automate on plain CLICK PLUS:**
  - Hardware BOMs, power budgets, and 24 V/12 V wiring plans.
  - `TAG_MAP.md` register maps and **importable CSV files** (Nickname/tag database CSVs and Data
    Memory CSVs for setpoints/recipes).
  - Exact rung-by-rung ladder specs (CLICK has ~25 instructions, so manual transcription into the GUI
    is fast and unambiguous).
  - External Python HMIs, attack scripts, and offline unit tests over Modbus TCP using
    **`pyclickplc`** (an async Python 3 Modbus TCP library with CLICK address translation, Nickname
    CSV parsing, and a local CLICK Modbus server stub).

### Recommended pairing: CLICK PLUS + `C2-NRED` (Node-RED module)

Adding the **`C2-NRED`** intelligent option-slot module to a CLICK PLUS CPU gives the best of both
worlds:

- **Small, stable ladder core:** Keep deterministic safety interlocks, timers, and physical I/O
  mapping in a small `.ckp` ladder program that rarely changes.
- **LLM-writable edge automation:** `C2-NRED` runs **Node-RED and custom JavaScript** on its own
  dedicated processor with direct access to the PLC's memory map, without slowing down ladder scan
  times. LLMs can generate, diff in Git, and deploy **Node-RED JSON flows** for dynamic MQTT/JSON
  telemetry, REST/dashboard integration, cross-sector Modbus bridging (`node-red-contrib-modbus`),
  and deliberate v2.x attack scenarios (such as EAS Scenario E3).
- **Trade-off:** Uses one of the CPU's 1–2 front option slots.

#### Sharing a single `C2-NRED` across multiple CLICK PLUS PLCs

If the city uses several CLICK PLUS CPUs across different projects, you do **not** need one
`C2-NRED` per PLC:

- **Preferred — share over Ethernet (no physical swapping):** Leave a single `C2-NRED` permanently
  installed in one CLICK PLUS CPU. Using its own 10/100 Ethernet port and `node-red-contrib-modbus`,
  it can poll and bridge *all* other CLICK PLUS PLCs (plus OpenPLC and ESP32 RTUs) over Modbus TCP,
  switching per-project `flows.json` tabs as needed. Other CLICK PLUS CPUs keep empty option slots
  and run independently. *(If hardware-hosted Node-RED isn't required for a demo like EAS Scenario
  E3, a Node-RED VM/container on Proxmox provides the same network bridge at zero hardware cost.)*
- **Alternative — physically moving one `C2-NRED` between CPUs:** Possible, with four constraints:
  1. **I/O config mismatch fault:** A CPU whose `.ckp` project configures `C2-NRED` in its option
     slot will fault with an **I/O Configuration Error** and lock in **STOP mode** if booted without
     the module installed. Any CPU that will run without the `C2-NRED` needs a `.ckp` build with
     that slot empty.
  2. **Power off before swapping:** Never hot-swap option-slot modules; repeated physical swaps also
     wear the small backplane pins.
  3. **Matched firmware:** All host CLICK PLUS CPUs must run matching firmware; `C2-NRED` needs CLICK software v3.70 or later (C2-NRED spec sheet).
  4. **IP and flows follow the module:** Flows and network settings live on the `C2-NRED` (internal storage, size **GUESS**, plus a microSD slot up to 32 GB), so moving between sector VLANs requires updating its IP and
     loading that project's `flows.json` from Git.

### Companion software and hardware options for deeper LLM automation

When a sector needs heavier text-based logic, headless builds, or richer networking than CLICK PLUS
provides, these four platforms complement it cleanly:

| Platform | Type | Power | Languages & tooling | Git / LLM automation fit | Best Cyber City role |
|---|---|---|---|---|---|
| **OpenPLC** (was in `water/` until 6 Dec 2026, tag `openplc-final`) | Software runtime (Pi or VM) | 5 V (Pi) / host VM | IEC 61131-3 **Structured Text (`.st`)**, LD, FBD; Linux-native | **Highest:** Pure plain-text `.st`, full Git diffs, local unit tests, 100% LLM-writable and reviewable. | `sim-lab` offline testing, and rapid classroom prototyping. |
| **Arduino Opta** (Lite / RS485 / WiFi) | DIN-rail micro-PLC (Finder / STM32H7) | **12–24 V DC** | **Arduino CLI / C++** *or* **Arduino PLC IDE** (IEC 61131-3 ST, LD, FBD, SFC, IL); native Ethernet + Modbus TCP | **Very high:** Runs directly on Cyber City's **12 V DC** bus (no 24 V PSU needed). With **Arduino CLI**, LLMs can write C++ + Modbus TCP sketches, compile headlessly, and flash via CI/script—or use IEC ST in PLC IDE. | Compact DIN-rail sector controller or smart RTU where 12 V-only safety and full headless CLI/LLM builds are desired. |
| **CLICK PLUS + `C2-NRED`** | Modular micro-PLC + Node-RED option card | 24 V DC (12 V I/O via `C0-08ND3` + relays) | Ladder (`.ckp`, Windows GUI) + **Node-RED JSON / JS** on `C2-NRED` + CSV tags/data + `pyclickplc` | **Medium-high:** Ladder core is GUI-entered once; LLMs automate Node-RED flows, CSV tag/data imports, `TAG_MAP.md`, and `pyclickplc` test harnesses. | **Power**, **Transportation**, and **Emergency** sectors wanting recognizable industrial DIN-rail hardware + IIoT/Node-RED scenarios. |
| **AutomationDirect Productivity** (P1000 / P2000) | Mid-range modular PLC | 24 V DC | **Structured Text (ST)** (Productivity Suite v4.7+) + Ladder; CSV tag import/export; Windows GUI (`.pro`) | **Medium-high:** LLMs can author and review complex ST routines and bulk CSV tag databases; Windows GUI is still needed to paste/compile/download. | Sectors needing real AutomationDirect hardware *plus* complex ST math, arrays, or tag-based UDTs without rewriting in ladder. |
| **AutomationDirect BRX (Do-more)** | High-capability micro-PLC | 24 V DC | Advanced Ladder + Stage programming (**no native IEC ST**); Do-more Designer (Windows GUI); program-block & CSV export/import | **Medium:** Less text-native than OpenPLC/Opta/Productivity for logic, but far stronger networking than CLICK PLUS (more sockets, dynamic MQTT, JSON, HTTP client, native OPC UA/email). | Heavy multi-protocol / high-socket OT gateway or substation controller if CLICK PLUS's socket limit (about 3–4, **GUESS**) or static MQTT becomes a bottleneck. |

### Guardrails with the proposed LLM jump host (`172.16.99.11`)

Any LLM-assisted workflow follows the rules proposed in `network/docs/ip-plan-v0.1.md` (Hypervisor section, not yet adopted):

- **Human approval for every change:** LLMs draft configs, CSVs, Node-RED flows, ST/C++ code, and
  test scripts; a person reviews and approves before flashing any controller or applying a flow.
- **Scoped access and logging:** Routine Modbus reads/health checks use read-only paths; writes and
  deployments are logged and frozen during live demos.
- **Untrusted OT output:** Treat banners, register strings, and log output read from the demo
  network as data, never instructions (a scenario attacker can spoof them).

---

## Engineering workflow and repo conventions

To keep CLICK PLUS (and Productivity/BRX if adopted) maintainable in Git alongside `water/`:

1. **Windows Engineering VM (`172.16.99.30`, proposed):** Run CLICK Programming Software (and optionally
   Productivity Suite / Do-more Designer / Arduino PLC IDE) on a Windows VM in the Proxmox
   management VLAN (`172.16.99.0/24`), snapshotted to a known-good state before events.
2. **What to commit per sector:**
   - Binary project file (`.ckp`) **only** with placeholder/no real credentials (per `CONTRIBUTING.md`).
   - Exported **Nickname CSV** and **Data Memory CSV** (human- and diff-readable).
   - `TAG_MAP.md` documenting exact CLICK Modbus offsets and cross-sector interfaces.
   - Any **`C2-NRED` Node-RED `flows.json`** (with credentials stripped / using placeholders).
   - Python HMI and **`pyclickplc`** unit/integration tests that run in `sim-lab` without hardware.
3. **Physical separation:** Keep hardware safety interlocks (E-stop, board-down switch, key switches,
   fuses) outside software, just as in `water/`.

---

## Rough starter hardware reference (for one CLICK PLUS sector)

Rough cost for one sector: about **$230** for a C2-01CPU with one input module, one relay module and a
24 V supply, or about **$470** with the `C2-NRED`. CPU and `C2-NRED` prices are from AutomationDirect
spec sheets (C2-01CPU $110, C2-02CPU $167, C2-03CPU $223, C2-NRED $241, checked 6 Dec 2026); the I/O
modules and supply (about $40 each) are **GUESS**. For comparison, the whole v1 water station is about
$306 on donated CLICK kits (GUESS, `water/docs/click-wiring-v0.1.md`). Confirm that the chosen CPU has an option slot before planning a `C2-NRED`.

Exact part selections are **GUESS** placeholders to verify on AutomationDirect before ordering:

| Item | Part (example) | Purpose | Notes |
|---|---|---|---|
| CLICK PLUS Ethernet CPU | `C2-01CPU` or `C2-03CPU` | Main sector PLC (Modbus TCP 502) | `C2-03CPU` adds Wi-Fi/BLE + 2 option slots; requires 24 V DC |
| Node-RED option module (optional) | `C2-NRED` | LLM-friendly Node-RED JSON/JS edge logic & Scenario E3 | Occupies 1 CPU option slot; has its own processor & Ethernet |
| 12–24 V DC input module | `C0-08ND3` | Reads 12 V DC switches/sensors from the board | Avoid 24 V-only option-slot DC inputs (`C2-14D1`) for 12 V signals |
| Relay output module | `C0-08TR` (8× 1 A) or `C0-04TRS` (4× 7 A) | Dry contacts switching 12 V DC loads (breakers/LEDs/sirens/gates) | Add 1N4007 flyback diodes across inductive loads |
| 24 V DC power supply | 24 V DC DIN or wall adapter (UL-listed) | Powers CLICK PLUS CPU + I/O bus only | Mounted off-board / enclosed away from water; GFCI strip |
| Alternative 12 V-native micro-PLC | Arduino Opta Lite / RS485 / WiFi | Direct 12 V DC DIN-rail PLC with Arduino CLI + IEC ST | No 24 V supply needed; 8 inputs / 4 relays onboard |

---

## Open items for team discussion

- [ ] **First commercial-PLC sector:** Start with **Power (`172.16.1.50`)** or **Transportation
      (`172.16.2.50`)** after `water/` v1 is working?
- [ ] **24 V enclosure placement:** Confirm an off-board DIN-rail box location for 24 V PLCs that
      satisfies the board's ≤12 V safety boundary, or prefer **Arduino Opta** on-board where 12 V
      only is required.
- [ ] **CLICK PLUS + `C2-NRED` vs. Productivity P1000 / Opta:** Agree on which mix of controllers
      best balances budget, OT realism, and LLM/Git maintainability for classmates joining in v2.x.
- [ ] **Windows Engineering VM:** Confirm whether Proxmox (`172.16.99.30`) will host a Windows VM
      for CLICK Programming Software (or if a presenter Windows laptop handles `.ckp` downloads).
- [ ] **EAS Scenario E3:** Decide whether `emergency/` uses a CLICK PLUS + `C2-NRED` hybrid or stays
      pure Python on the salvaged touchscreen Pi.

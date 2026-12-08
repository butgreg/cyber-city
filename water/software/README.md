# Cyber City water station: CLICK PLUS ladder, simulator and HMI (v0.6)

Control software for the Cyber City **water storage and distribution** station: one reservoir
(T-100) and pump (P-101) fill two sector water towers (T-200 Tank A west, T-300 Tank B east),
one at a time. Each tower drains by gravity through its sector supply valve back to the reservoir.

The controllers are three **AutomationDirect CLICK PLUS** PLCs, one per site. PLC-100 at the
pump station is the controller; PLC-200 and PLC-300 run the two towers. The ladder is written in
Python with [pyrung](https://pypi.org/project/pyrung/) in `../plc/click/` and exported as CLICK
nickname and ladder CSV files. All addresses are in `../plc/TAG_MAP.md` (the single source of
truth). Hydraulics, floats and setpoints come from `../docs/water-system-v0.5.md`; wiring from
`../docs/click-wiring-v0.1.md` and `../docs/wiring-plan-v2.md`.

```
 Browser ─HTTP─► hmi.py ─Modbus :5020/502─► PLC-100 (pump station I/O) ─Send/Receive─► PLC-200 Tank A
                                             real CLICK at .50, or            └──────► PLC-300 Tank B
                                             clickplc.py on one PC (all three emulated)
                                                     ▲ field I/O (process_sim.py on one PC)
                                    panel.py ─Modbus :5029┘ presenter's hands
```

## Quick start on one PC (no hardware)

1. Python 3.11 or newer, then in this folder: `pip install -r requirements.txt`
2. Double-click `start_demo.bat` (or run these three, one terminal each):
   ```
   python process_sim.py     # the water and each PLC's field wiring; --speed 4 runs the water 4x faster
   python clickplc.py        # the three CLICK ladder programs, served on the CLICK Modbus map
   python hmi.py             # operator screen on http://127.0.0.1:8080
   ```
3. Use the presenter panel in another window: `python panel.py status`, `python panel.py --help`
4. Tests: `python -m unittest discover -s tests -v` (37 tests run the three ladder programs
   against the simulator, about 6 minutes).

`clickplc.py` runs the same pyrung programs that are exported to the real PLCs, inside pyrung's
scan engine, and serves each one with pyclickplc's CLICK Modbus server, so the HMI and attack
scripts see the same addresses as on the real CPUs. PLC-100 reaches the tower PLCs with its own
Send/Receive instructions over Modbus TCP on localhost. It is an emulator, not the CLICK
firmware: commissioning happens on the real PLCs.

![Operator screen](hmi_screenshot.png)

## Loading the real CLICK PLUS PLCs (172.16.3.50, .52, .53)

1. Install the current stable CLICK Programming Software on a Windows PC. Connect to each CPU's
   Ethernet port 1 through the atolla ZH-301 hub's Ethernet port (or the CPU's micro-USB port).
2. Export the programs: `python ../plc/click/export.py`. This validates both programs against
   the CLICK address rules and writes `../plc/click/export/plc100/` and `.../tower/`, each with
   `nicknames.csv` and `main.csv`.
3. New project per PLC, CPU C2-01CPU, modules C2-08DR-6V, C0-08CDR, C0-08SIM. Set AD1 (and AD2
   on the towers) to read volts into DF1/DF2, 0-10 V.
4. Import `nicknames.csv` into the Address Picker, then paste the ladder from `main.csv`
   (ClickNick format) into the main program. The same tower program goes into PLC-200 and PLC-300.
5. Set the IP address (172.16.3.50, .52, .53, mask 255.255.255.0, gateway 172.16.3.1) and Modbus
   TCP server on port 502. On PLC-100 check that the Send/Receive targets are .52 and .53.
6. Write the project, switch to RUN, and point the HMI at it:
   `python hmi.py --plc 172.16.3.50 --plc-port 502`.

## How the station is controlled

- **Float-only towers** in a screw-lid jar (v0.5). Each tower has four floats:
  LSL-x01 at 15 mm (sector lights, emergency floor), LSL-x02 at 45 mm (fill start), LSH-x01 at
  100 mm (fill stop) and LSHH-x01 at 115 mm (hard trip of the fill valve). The heights are settings
  for the estimates and the drawing; the floats themselves do the control. The screen shows which
  band the water is in.
  The reservoir has floats only: LSL-100 at 38 mm (alarm) and LSLL-100 at 32 mm (pump trip in K1).
- **AUTO.** A tower calls for water when its fill-start float goes dry and stops at the fill-stop
  float, even inside the minimum run time. One tower at a time, priority tower first (Tank B by
  default). If the waiting tower stays below fill start for 60 s, both fill together. A fill longer than
  180 s hands over to the waiting tower.
- **Valve before pump.** The pump starts only once a fill valve is proven open for 1 s; it stops
  first and the valve closes 1 s later. There is no bypass, so the pump trips if FT-101 does not
  see flow within 2 s, or if no fill valve has power (FD) for 2 s.
- **Modes.** The Hand-Off-Auto switch on the control panel and the LOCAL/REMOTE toggle (SIM toggle 1 on PLC-100). HAND is hard-wired: K1
  runs the pump and K-HAND opens both fill valves, still behind the LSHH relays. LOCAL makes the
  HMI view-only: the operating requests come from constants in the program (AUTO, fills and
  supplies on, test mode off), so remote writes, ACK and RESET are ignored; settings keep their last
  accepted values. In REMOTE the HMI picks OFF, AUTO or MANUAL.
- **Hard-wired protection** the software cannot override: LSHH relays cut the fill valves, the K1
  chain (E-stop, board-down switch ZS-001, LSLL-100) cuts the pump, and each sector's lights are
  wired through its low float.
- **Alarms.** The beacon stays on while any alarm is active. ACK only silences the horn.
- **Integrity checks.** Floats that disagree (a float wet above a dry one), water delivered
  without the next float changing, valve power not matching the command, a pump running without
  a command.

### When communications are lost

| What is lost | What happens |
|---|---|
| HMI | After 5 s the PLC raises *HMI communications lost*. AUTO carries on. A remote MANUAL drops to AUTO. The HMI shows a red banner |
| A tower PLC (cable pulled) | PLC-100 raises a COMMS alarm after 3 s and stops filling that tower. The tower PLC closes its fill valve 5 s after PLC-100's heartbeat stops and holds the supply valve |
| PLC-100 off the network | The HMI shows its lost banner. Both towers close their fill valves after 5 s, so FD drops and the pump stops |
| A PLC in STOP or without power | Every relay output of that PLC turns off: valves close, the pump stops |

## Mapping to the five presenter scenarios

Proposed running order: 1, 4, then 2 and 3 as one attack, then 5 (`../docs/scenario-review-v0.1.md`).
Before each demo or rehearsal: `python baseline.py check` (`apply` to fix differences).

| Scenario | How to run it |
|---|---|
| 1. Normal operation | Just run it. `python panel.py demand a 300` makes the west sector use more water (keep demand steps inside the limit in TAG_MAP, alarm bit 6) |
| 2. Unauthorized control | `python vendor.py stop --sim`: writes HR 1025 (`MODE_REQUEST`) = 2 and HR 1026 (`MANUAL_PUMP`) = 0. Modbus has no authentication |
| 3. Misleading display | `python vendor.py attack a --sim` (scenarios 2 and 3 as one attack) or `python vendor.py freeze a --sim`: HR 1034 (`VENDOR_TEST`) = 1 freezes Tank A's level and float lamps on the HMI and hides its LOW alarm there, while control carries on. The beacon and the tower's float-wired lights still tell the truth |
| 4. Loss of supervision | Close the HMI. AUTO continues; `panel.py offline 200 on` pulls Tank A's PLC network cable and shows its failsafe |
| 5. Recovery | `panel.py local on` (LOCAL applies the program's operating settings: the test mode clears, and remote writes, ACK and RESET are refused), `python baseline.py check --sim`, then `panel.py local off` and `python baseline.py apply --sim` |

## Files

| File | What it is |
|---|---|
| `../plc/click/plc100.py` | PLC-100 ladder: controller and pump station I/O |
| `../plc/click/tower.py` | Tower ladder, loaded into PLC-200 and PLC-300 |
| `../plc/click/alloc.py` | Address allocation helper (X, Y, C, DS, DF, T, CT) |
| `../plc/click/export.py`, `../plc/click/export/` | Validates and exports nickname and ladder CSVs for the CLICK software |
| `../plc/TAG_MAP.md` | Every address, alarm bit, setting and default |
| `tags.py` | The same map for the Python tools |
| `click_station.py` | Runs the three programs together in pyrung, with an in-memory network for tests |
| `clickplc.py` | Serves the three emulated PLCs over Modbus for one-PC demos |
| `process_sim.py` | Water, pump, floats, valves and each PLC's field I/O |
| `hmi.py`, `hmi_static/index.html` | Operator screen: overview, control, alarms, trend, settings, event log |
| `panel.py` | Presenter's switches and fault injection |
| `vendor.py` | The vendor attacker for scenarios 2 and 3: status, stop, freeze, attack |
| `baseline.py`, `golden.json` | Put PLC-100 back to the known-good requests and settings, and check it (before each demo; scenario 5) |
| `modbus_image.py` | Thin wrapper so all pymodbus server code lives in one place |
| `tests/test_click_program.py` | Runs the ladder programs against the simulator |

The retired OpenPLC program (`water_station.st`, its Modbus master config, `softplc.py`,
`st_interp.py`) and the ESP32 firmware are at commit c7d78b9.

## Assumptions to confirm (marked GUESS in the code)

Jar size and float heights (95 mm ID, floats 15/45/100/115 mm, overflow 125 mm), pump 0.8 L/min,
demand 150 mL/min per sector, no-flow threshold 400 mL/min, 8.9 L in the loop, share after 60 s and
LOW after 90 s below fill start, the HMI and vendor host addresses, the 10k/10k divider threshold (3.0 V) and the FT-101 pulse
factor (HR 1056).

## Security note

Deliberately insecure, like the real thing: no authentication on Modbus or the HMI. Everything
binds to 127.0.0.1 by default. Use `--host 0.0.0.0` / `--bind 0.0.0.0` only on the isolated
demo network.

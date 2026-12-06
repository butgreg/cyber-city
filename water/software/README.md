# Cyber City water station: OpenPLC program, simulator and HMI (v0.5)

Control software for the Cyber City **water storage and distribution** station: one reservoir
(T-100) and pump (P-101) fill two sector water towers (T-200 Tank A west, T-300 Tank B east),
one at a time. Each tower drains by gravity through its sector supply valve back to the reservoir.

The controller is an **OpenPLC** program in Structured Text, `../plc/water_station.st`. All
addresses are in `../plc/TAG_MAP.md` (the single source of truth). Hydraulics, floats and
setpoints come from the design doc `../docs/water-system-v0.5.md`; wiring and pins from
`../docs/wiring-plan-v2.md`.

```
 Browser ─HTTP─► hmi.py ─Modbus :5020/502─► PLC: OpenPLC Runtime (Pi)  ─Modbus─► RTU-100 pump station
                                              or softplc.py on one PC         ├► RTU-200 Tank A
                                              (both run water_station.st)     └► RTU-300 Tank B
                                                                                  ▲ (process_sim.py on one PC)
                                                     panel.py ─Modbus :5029──────┘ presenter's hands
```

## Quick start on one PC (no hardware)

1. Python 3.11 or newer, then in this folder: `pip install -r requirements.txt`
2. Double-click `start_demo.bat` (or run these three, one terminal each):
   ```
   python process_sim.py     # three simulated RTUs + the water; --speed 4 runs the water 4x faster
   python softplc.py         # runs ../plc/water_station.st, polls the RTUs like OpenPLC would
   python hmi.py             # operator screen on http://127.0.0.1:8080
   ```
3. Use the presenter panel in another window: `python panel.py status`, `python panel.py --help`
4. Tests: `python -m unittest discover -s tests -v` (28 scenarios, run the .st program against the simulator; 7 cover the 6 Dec 2026 damage-review fixes)

The program also compiles cleanly with OpenPLC v4's own compiler, STruC++, and the generated C++
builds with g++ without warnings. `../plc/tests/test_water_station.st` holds 8 unit tests that STruC++
runs: `strucpp ../plc/water_station.st --test ../plc/tests/test_water_station.st` (9 of 9 pass).
That STruC++ run was before the 6 Dec damage-review changes; it has not been re-run since, so
re-run it before loading the program on the Pi.

`softplc.py` is a stand-in for OpenPLC so the demo runs anywhere. It uses `st_interp.py`, a small
Structured Text interpreter written for this project, and the same `modbus_master.json` OpenPLC
uses. It is not a certified runtime: commissioning happens on real OpenPLC.

![Operator screen](hmi_screenshot.png)

## Running it on the real OpenPLC (Pi 4 at 172.16.3.50)

1. Install OpenPLC Runtime v4 on the Pi and the OpenPLC Editor v4 on a PC. (v3 is end of life.)
2. In the Editor, create a project, add the program from `../plc/water_station.st` (the function
   blocks `HeartbeatMonitor` and `SectorTank`, the program `WaterStation` and the configuration
   with one 100 ms task) and build it.
3. Enable the Modbus master plugin and add the three RTUs from `../plc/modbus_master.json`,
   changing `host` to 172.16.3.51, .52, .53 and `port` to 502. Use "keep last value" on errors;
   the program's heartbeat checks catch a dead RTU.
4. Enable the Modbus slave (TCP 502) and download to the Pi.
5. Point the HMI at it: `python hmi.py --plc 172.16.3.50 --plc-port 502`.
6. Each ESP32 runs a small Arduino Modbus TCP sketch (not written yet) with the RTU register
   layout in `TAG_MAP.md` and the watchdog failsafe described there.

## How the station is controlled

- **Float-only towers** (Greg's call) in a screw-lid jar (v0.5). Each tower has four floats:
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
- **Modes.** Hand-Off-Auto and Local/Remote switches at the pump station. HAND is hard-wired: K1
  runs the pump and K-HAND opens both fill valves, still behind the LSHH relays. LOCAL makes the
  HMI view-only: the PLC puts back every remote write, including ACK and RESET. In REMOTE the HMI
  picks OFF, AUTO or MANUAL.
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
| A tank RTU | The PLC stops filling that tower. The RTU closes its fill valve after 5 s on its own and holds the supply valve |
| RTU-100 | The PLC holds everything. The RTU turns the pump off after 2 s on its own |
| The PLC | All three RTU failsafes above |

## Mapping to the five presenter scenarios

| Scenario | How to run it |
|---|---|
| 1. Normal operation | Just run it. `python panel.py demand a 500` makes the west sector use more water |
| 2. Unauthorized control | From another machine, write HR 1025 (`MODE_REQUEST`) = 0 or 2, or HR 1026 (`MANUAL_PUMP`) on the PLC's port. Modbus has no authentication |
| 3. Misleading display | Write HR 1034 (`VENDOR_TEST`) = 1: Tank A's level and float lamps freeze on the HMI and its LOW alarm is hidden there, while control carries on. The beacon and the tower's float-wired lights still tell the truth |
| 4. Loss of supervision | Close the HMI. AUTO continues; `panel.py offline 200 on` shows an RTU failsafe |
| 5. Recovery | `panel.py local on` (remote writes, ACK and RESET are refused), then fix, RESET, `panel.py clear` |

## Files

| File | What it is |
|---|---|
| `../plc/water_station.st` | The OpenPLC program |
| `../plc/modbus_master.json` | OpenPLC v4 Modbus master config for the three RTUs (simulator addresses) |
| `../plc/TAG_MAP.md` | Every address, alarm bit, setting and default |
| `tags.py` | The same map for the Python tools |
| `softplc.py`, `st_interp.py` | Soft PLC for one-PC demos and tests |
| `process_sim.py` | Water, pump, floats, valves and the three RTUs with their failsafes |
| `hmi.py`, `hmi_static/index.html` | Operator screen: overview, control, alarms, trend, settings, event log |
| `panel.py` | Presenter's switches and fault injection |
| `modbus_image.py` | Thin wrapper so all pymodbus server code lives in one place |
| `tests/test_plc_program.py` | Runs the .st program against the simulator |

## Assumptions to confirm (marked GUESS in the code)

Jar size and float heights (95 mm ID, floats 15/45/100/115 mm, overflow 125 mm), pump 0.8 L/min,
demand 150 mL/min per sector, no-flow threshold 400 mL/min, 8.9 L in the loop, share after 60 s and
LOW after 90 s below fill start, the HMI and vendor host addresses, and the RTU failsafe times.

## Security note

Deliberately insecure, like the real thing: no authentication on Modbus or the HMI. Everything
binds to 127.0.0.1 by default. Use `--host 0.0.0.0` / `--bind 0.0.0.0` only on the isolated
demo network.

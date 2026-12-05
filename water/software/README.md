# Cyber City water station: controller, simulator and HMI (v0.1)

First working version of the control software for the Cyber City **water storage and
distribution** station. It runs entirely on one PC with no hardware: a simulated tank
stands in for the physical model until the ESP32 and pump are wired up.

```
 Browser  ──HTTP──►  hmi.py  ──Modbus TCP :5020──►  controller.py  ──Modbus TCP :5021──►  process_sim.py
 (operator screen)   (HMI)                           (software PLC)                        (field I/O board + tank)
                                                                                                ▲
                                                              panel.py ──Modbus TCP :5029───────┘
                                                              (presenter: switches, demand, faults)
```

The HMI and the controller are separate programs. Closing the HMI does not stop the plant.

## Quick start (Windows)

1. Install Python 3.11 or newer, then in this folder: `pip install -r requirements.txt`
2. Double-click `start_demo.bat`. It opens three console windows and the operator screen at
   http://127.0.0.1:8080
3. In a fourth window, use the presenter panel, for example `python panel.py status`

Manual start (any OS), one terminal each:

```
python process_sim.py            # add --speed 4 to make the tank fill/drain 4x faster
python controller.py
python hmi.py
```

Tests for the control logic: `python -m unittest discover -s tests -v`

## Files

| File | What it is |
|---|---|
| `tags.py` | Register maps (tag database) for all three Modbus devices, alarm list, default setpoints |
| `control_logic.py` | The PLC program: one scan = inputs → logic → outputs. No networking, unit-tested |
| `controller.py` | Runs the scan every 200 ms, polls the field I/O, serves Modbus to the HMI, logs and checks every write |
| `process_sim.py` | Simulated tank, pump, floats, ultrasonic sensor, panel switches, and the I/O board's failsafe |
| `hmi.py` + `hmi_static/index.html` | Operator screen: level, pump, mode, alarms with ACK, 10-minute trend, setpoints, event log |
| `panel.py` | Presenter's command line for the simulator: demand, Local/Remote, Hand-Off-Auto, fault injection |
| `modbus_image.py` | Thin wrapper so all pymodbus server code lives in one place |

## How the station is controlled

**Normal operation (AUTO).** Pump starts when the level falls to the start setpoint (30 %) and
stops at the stop setpoint (80 %). The level comes from the ultrasonic sensor (LT-101).

**Two switches on the model's panel** (simulated with `panel.py`):

| Hand-Off-Auto | Local/Remote | Result |
|---|---|---|
| OFF | any | Pump cannot run (hard-wired). Mode shows OFF |
| HAND | any | Pump runs directly, bypassing the controller (hard-wired). Mode shows MANUAL |
| AUTO | LOCAL | Controller runs automatic level control. The HMI is view-only: its commands are refused |
| AUTO | REMOTE | Controller follows the HMI's mode: OFF, AUTO or MANUAL (Start/Stop buttons) |

**Interlocks** (force the pump off immediately, in any mode the controller handles):
high-high level, supply reservoir low (dry-run protection), pump failed to start (latched until
Reset), and loss of the field I/O.

**Hard-wired backstop.** The high-high float opens a relay in the pump's enable circuit, in series
with HAND and AUTO. It stops the pump even if the software is wrong or compromised.

**Timers.** Minimum off time (10 s) before a restart and minimum run time (10 s) before an automatic
stop, to stop the pump short-cycling. Interlocks and operator stops ignore the timers. Fail-to-start
alarm after 5 s with no run feedback. Uncommanded-run alarm after 5 s of running without a command.

**Level sensor checking.** The controller compares the ultrasonic reading with the float switches.
A reading out of range, a disagreement for 3 s, or a reading that does not change at all for 15 s
while pumping raises *Level sensor fault*. The controller then controls on the floats alone
(start when the low float is dry, stop when the high float is wet) until an operator presses Reset.

**Alarms.** Each alarm is active/cleared and acknowledged/unacknowledged. A new alarm sounds the
beacon until acknowledged; the HMI shows cleared-but-unacknowledged alarms until ACK.

### Defined behaviour when communications are lost

| What is lost | What happens |
|---|---|
| HMI ↔ controller | Controller raises *HMI communications lost* after 5 s without the HMI heartbeat. AUTO carries on unchanged. A remote MANUAL run is dropped back to AUTO, because nobody is watching it. OFF stays OFF. The HMI shows a red "no data" banner and greys out stale values |
| Controller ↔ field I/O | Controller raises *Field I/O communications lost* after 1 s and treats it as an interlock. The I/O board notices the controller's watchdog stopped changing after 2 s and applies its own failsafe: **local float control** (default) or **pump off** (`process_sim.py --failsafe off`). Valve holds its position, beacon on |
| Controller crashes | Same as above for the I/O board. The HMI shows "no data from controller" |

### Command checking (good for packet-capture demos)

Every write to the controller is logged (`--log-file` keeps an audit file). While the station is in
LOCAL, remote writes are refused with Modbus exception 7. Setpoints outside limits, or a start level
not at least 5 % below the stop level, are refused with exception 3. A plain write of `MODE_REQUEST=0`
in REMOTE is accepted, which is the point of the "unauthorized control" scenario: Modbus has no
authentication.

## Mapping to the five presenter scenarios

| Scenario | How to run it with this software |
|---|---|
| 1. Normal operation | Just run it. `python panel.py demand 70` makes the town use more water |
| 2. Unauthorized control | From another machine or script, write holding register 1 (`MODE_REQUEST`) = 0 on port 5020. Pump stops; the HMI event log shows the mode change; the controller log shows the write |
| 3. Misleading display | Write holding register 10 (`VENDOR_TEST`) = 1 on port 5020: an undocumented "vendor test mode" freezes the level the HMI sees while control carries on with the real level. Compare the screen with the clear tank (or `panel.py status`). Sensor-side versions: `panel.py fault offset -80` or `fault freeze on`; the float cross-check catches those once the level passes a float |
| 4. Loss of supervision | Close the HMI window. Automatic control continues; the controller raises *HMI communications lost*. `fault io on` shows the I/O board's own failsafe |
| 5. Recovery | `python panel.py local on` (revoke remote control), then the HMI's commands are refused, Reset/ACK, `panel.py clear`, confirm the tank against the screen |

The vendor test mode is a deliberate, planted weakness for the demo (it matches the scenario
script's draft). A network man-in-the-middle version of scenario 3 is not built yet.

## Assumptions to confirm (marked GUESS in the code)

- Tank geometry (sized to the wiring plan's ~15 cm square, ~20 cm tall upper tank and A02YYUW sensor):
  120 mm of water depth, sensor 40 mm above full; floats at 20 %, 85 % and 95 %.
- Flows: tank 2.3 L, pump 1.5 L/min, demand up to 2 L/min, 4.5 L of water in the loop
  (reservoir on the table about 15 cm below the board).
- Setpoints 30/80 % start/stop, alarms 15/90 %, 10 s minimum run and minimum off times.
- HAND is hard-wired around the controller (through the HH relay), as on a real motor starter.
- The I/O board's default failsafe is local float control rather than pump off.
- ACK and Reset are accepted from the HMI even in LOCAL, because the model has no physical reset button.
- Field I/O over Modbus TCP. The plan has the ESP32 on USB; Modbus TCP over Wi-Fi/Ethernet keeps
  the traffic visible to the monitoring station. Modbus RTU over USB would also work with a small change in `controller.py`.

## Security note

This is deliberately insecure, like the real thing: no authentication on Modbus or the HMI.
Everything binds to 127.0.0.1 by default. Only use `--host 0.0.0.0` / `--bind 0.0.0.0` on the
isolated demo network, never on a network connected to the internet.

## Not built yet

Presenter console with one-click scenarios, a man-in-the-middle display attack, a Raspberry Pi GPIO back end for direct I/O (the hardware plan uses a Pi wired straight to the I/O), the substation
dependency (feeder loss stops the pump), the ESP32 firmware, and an OpenPLC Structured Text version
of `control_logic.py`.

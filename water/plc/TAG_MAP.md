# Water station tag map: CLICK PLUS PLCs (v0.6)

This file is the single source of truth for addresses. The ladder is written in Python with
pyrung in `click/plc100.py` (PLC-100) and `click/tower.py` (PLC-200 and PLC-300); the CLICK
nickname and ladder files exported from them are in `click/export/`. The Python names for the
HMI and simulator are in `../software/tags.py`. If they ever disagree, fix them to match this file.

Last change: 2026-12-08, scenario review v0.1 (`../docs/scenario-review-v0.1.md`): the shadow
block (HR 2024-2063) is range-checked and no longer drives LOCAL, LOCAL takes its operating
requests from constants in the program, VENDOR_TEST is cleared at power-up, and a refused
MODE_REQUEST no longer reaches the mode for one scan (audit F2). On 2026-12-06 the controller
moved from OpenPLC on a Pi with three ESP32 RTUs to three
donated CLICK PLUS PLCs, one per site. Every holding register number the HMI, scenario scripts
and Zeek rules use is unchanged. Before that: network section follows the IP plan, hardware
damage-review fixes (leak trips, latched K1 trip, MANUAL ends at the fill-stop float, setpoint
floors, SAFE_TO_LIFT, K-FD in the common pump feed), v0.5 screw-lid jar towers with float
heights as settings, float-only tower level, scenario 3 design choices.

The OpenPLC program (`water_station.st`), its Modbus master config and the ESP32 firmware are
retired; commit c7d78b9 keeps them.

## Hardware

Three identical donated kits, one per site, each:

| Part | Slot | Use |
|---|---|---|
| C2-01CPU CLICK PLUS CPU | | Ethernet port 1 (Modbus TCP 502), RS-232 port 2 unused, one option slot. No built-in I/O |
| C2-08DR-6V | option slot | X001-X004 DC inputs (24 V only), Y001-Y004 relays (1 A), AD1-AD4 0-10 V in, DA1-DA2 0-10 V out |
| C0-08CDR | stack slot 1 | X101-X104 DC inputs (12-24 V), Y101-Y104 relays (1 A) |
| C0-08SIM | stack slot 2 | X201-X208 toggle switches |
| 24 V wall adapter | | CPU and module power, on the GFCI strip |
| atolla ZH-301 USB 3.0 hub with Ethernet | | laptop's network adapter for programming over port 1 (micro-USB also works) |

Every water-side circuit stays at 12 V (project safety rule). 12 V signals go to the 12-24 V
inputs (X101-X104) or to an analog input through a 10k/10k divider (about 6 V when powered;
the ladder treats more than 3.0 V as on, GUESS until measured). The 24 V-only inputs
(X001-X004) take only contacts away from the water. The relays switch 12 V interposing relays;
the valve coils (about 1.1 A) and the pump are above the 1 A relay rating.

## Network

Addresses come from `network/docs/ip-plan-v0.1.md` (water VLAN 30, `172.16.3.0/24`,
gateway `172.16.3.1` on EdgeRouter X #1). If this table and the IP plan differ, the IP plan wins.

| Device | Address | Role |
|---|---|---|
| PLC-100 pump station and controller (CLICK PLUS) | 172.16.3.50, Modbus TCP 502 | Modbus server to the HMI; Modbus client of PLC-200 and PLC-300 (Send/Receive) |
| 172.16.3.51 | unused | (was RTU-100; the pump station I/O is on PLC-100) |
| PLC-200 Tank A west (CLICK PLUS) | 172.16.3.52:502 | Modbus server to PLC-100 |
| PLC-300 Tank B east (CLICK PLUS) | 172.16.3.53:502 | Modbus server to PLC-100 |
| HMI (`hmi.py`, web 8080) | 172.16.3.20 | Modbus client of PLC-100; the only allowed writer |
| Vendor remote-support host (scenarios 2 and 3) | 10.99.0.50, behind EdgeRouter X #2, routed, not NATed; vendor rule off by default | Modbus client of PLC-100 |
| Monitoring sensor (Zeek, Suricata) | no IP on VLAN 30; switch mirror of the PLC ports | Passive |

All three PLCs are wired Ethernet to the water switch. On one PC the simulator uses
127.0.0.1: PLC-100 5020, PLC-200 5032, PLC-300 5033 (`clickplc.py`), simulated field I/O
5021-5023, presenter "world" 5029.

### Reserved for v2.x (not built)

- **Supervisory zone.** HMIs move to `172.16.0.0/24` (VLAN 50) when a second sector arrives.
  The HMI address then changes from 172.16.3.20 to the supervisory zone, together with the
  Suricata and Zeek rules in the scenario script that name it.
- **Emergency Alert System (EAS) controller, 172.16.4.50** (`emergency/docs/eas-proposal-v0.1.md`).
  Read-only client of PLC-100: FC 3 reads of HR 0 (HEARTBEAT, link check), HR 4 (ALARMS1) and
  HR 5 (ALARMS2), about once a second, never a write. It raises "water outage" for the west half
  on ALARMS1 bit 2 (Tank A EMERGENCY, LSL-201 dry) and for the east half on bit 10 (Tank B
  EMERGENCY, LSL-301 dry), and a console-only notice on ALARMS2 bit 14 (K1 chain dropped).
  VENDOR_TEST masks only the LOW bits, so it does not hide these from the EAS. The firewall
  allows 172.16.4.50 to 172.16.3.50 on TCP 502 only; the monitoring sensor treats any write
  from it as an alert. COMMS (HR 22) does not track the EAS: it sends no heartbeat. Each CLICK
  allows a limited number of Modbus TCP connections at once (number not confirmed); the EAS
  takes one of PLC-100's.

## PLC-100 field I/O (pump station)

| Address | Nickname | Signal |
|---|---|---|
| X001 | HS101_Hand | HOA HS-101 in HAND, second pole of the switch at 24 V |
| X002 | HS101_Auto | HOA HS-101 in AUTO, second pole at 24 V (neither = OFF) |
| X003 | FT101_Pulse | FT-101 flow pulses, open collector pulled to 24 V. Counted in ladder each second into FT101_MlMin with FT101_K (HR 1056). If the pulse rate is too fast for the scan, use the C2-08DR-6V high-speed counter (open item) |
| AD1 → DF1 | XS101_V | XS-101 E-stop released and board down (12 V node, divider). Set the analog channel to DF1, 0-10.0 V, in the CLICK I/O setup |
| X101 | K1_ChainOk | K1 chain healthy: E-stop, ZS-001 board down, LSLL-100, drip-tray floats TF-A, TF-B, TF-S (12 V node) |
| X102 | YS101_Running | pump P-101 has power (12 V node) |
| X103 | LSL100_Wet | reservoir low float LSL-100 wet, 38 mm (12 V) |
| X104 | FD101_Powered | FD: a fill valve has power (12 V node, diode-OR from both towers) |
| X201 | HS102_Local | SIM toggle 1: LOCAL/REMOTE selector |
| Y001 | KP101 | pump interposing relay KP-101 (12 V coil, flyback diode) |
| Y002 | XA100_Beacon | beacon: on while any alarm is active |
| Y003 | XA101_Horn | horn (optional): on while an alarm is unacknowledged |

## PLC-200 / PLC-300 field I/O (one tower each, same program)

| Address | Nickname | Signal |
|---|---|---|
| X101 | Tw_LSL_x01 | low float wet, 15 mm (sector lights / emergency floor) |
| X102 | Tw_LSL_x02_Below | ON = level below the fill-start float, 45 mm (12 V lamp node of XL-x03); the ladder inverts it into C15 START_WET |
| X103 | Tw_LSH_x01 | fill-stop float wet, 100 mm |
| X104 | Tw_LSHH_ok | LSHH-x01 dry, relay K-x01 energised, 115 mm |
| AD1 → DF1 | Tw_XVx01_V | fill valve XV-x01 coil has power (after K-x01), divider |
| AD2 → DF2 | Tw_XVx02_V | supply valve XV-x02 coil has power, divider |
| Y001 | Tw_KVx01 | fill valve interposing relay |
| Y002 | Tw_KVx02 | supply valve interposing relay |

The tower PLC closes its fill valve on its own when the fill-stop float is wet, and 5 s after
PLC-100's heartbeat bit stops changing. The supply valve then holds its last command, so the
sector keeps its water. The LSHH relay still cuts the fill coil in hardware.

## PLC-100 to tower exchange

PLC-100 runs four requests round robin, one at a time (CommStep DS3000): Receive PLC-200 C11-C18,
Send PLC-200 C1-C3, Receive PLC-300 C11-C18, Send PLC-300 C1-C3. Coil address = 16384 + C number
(0-based), so C1 is coil 16384 and C11 is coil 16394 on the wire.

| Tower C bit | Direction | Meaning | PLC-100 copy |
|---|---|---|---|
| C1 | PLC-100 writes (FC 15) | FILL_CMD: open the fill valve | C121 (A) / C131 (B) |
| C2 | PLC-100 writes | SUPPLY_CMD: open the supply valve | C122 / C132 |
| C3 | PLC-100 writes | MASTER_BEAT: toggled every second | C123 / C133 |
| C11-C16 | PLC-100 reads (FC 1) | LSL-x01, fill powered, supply powered, LSHH healthy, LSL-x02, LSH-x01 | C101-C106 / C111-C116 |
| C17 | PLC-100 reads | TOWER_BEAT: toggles every second; stale 3 s = COMMS alarm | C107 / C117 |
| C18 | PLC-100 reads | FAILSAFE: PLC-100 lost, fill held shut | C108 / C118 |

Until the first good Receive after power-up a tower counts as not talking, so PLC-100 never acts
on empty data.

## What the HMI (and an attacker) sees on PLC-100, port 502

CLICK's fixed Modbus map: holding register n = DS(n+1), coil 16384 + n = C(n+1),
coil 8192 + n = Y outputs, discrete input n = X inputs, DF floats from register 28672. So the
holding register numbers below are the same as on the OpenPLC build.

The HMI's view of the field I/O keeps the old RTU layout (8 bits per site) as C bits, read with
FC 1: outputs C1001-C1024 (coils 17384-17407; C1001 pump, C1002 beacon, C1003 horn, C1009 Tank A
fill, C1010 Tank A supply, C1017-C1018 Tank B) and inputs C1101-C1124 (coils 17484-17507; C1101-C1108
HAND, AUTO, LOCAL, K1 OK, running, E-stop OK, LSL-100, FD; C1109-C1114 Tank A and C1117-C1122 Tank B
in the FLOATS order). Every DS and C address is also writable over Modbus; the ladder overwrites
status and mirror bits every scan.

### Status, holding registers 0-26 (DS1-DS27, written by PLC-100 every scan)

| HR | DS | Name | Meaning |
|---|---|---|---|
| 0 | 1 | HEARTBEAT | counts every scan |
| 1 | 2 | MODE | 0 OFF, 1 AUTO, 2 MANUAL (HAND shows as 2) |
| 2 | 3 | LOCAL | 1 = LOCAL: HMI writes are put back |
| 3 | 4 | PUMP_STATE | 0 stopped, 1 starting, 2 running, 3 tripped |
| 4 | 5 | ALARMS1 | Tank A bits 0-7, Tank B bits 8-15 (list below). HMI-facing: VENDOR_TEST masks LOW here |
| 5 | 6 | ALARMS2 | station alarms (list below) |
| 6 / 7 | 7 / 8 | UNACK1 / UNACK2 | unacknowledged bits; the horn is on while either is non-zero |
| 8 | 9 | INTERLOCKS | why the pump is held off (list below) |
| 9 | 10 | FILL_TARGET | 0 none, 1 A, 2 B, 3 both |
| 10 / 11 | 11 / 12 | BAND_A / BAND_B | 0 below the low float, 1 low float to fill start, 2 start to stop, 3 stop to HH, 4 at HH. Frozen by VENDOR_TEST |
| 12 | 13 | RES_STATE | 0 OK, 1 LOW (LSL-100), 2 LOW-LOW (LSLL-100), 3 unknown |
| 13 | 14 | FLOW | FT-101 mL/min |
| 14 | 15 | STORED | mL in both towers, estimated from the bands |
| 15 / 16 | 16 / 17 | TTE_A / TTE_B | s to the emergency floor at the timed demand, 32767 = n/a |
| 17 / 18 | 18 / 19 | DEMAND_A / DEMAND_B | sector demand, mL/min, timed between floats |
| 19 | 20 | STARTS | pump starts |
| 20 | 21 | RUN_MIN | pump run minutes |
| 21 | 22 | TIMER_S | min-run / min-off time left |
| 22 | 23 | COMMS | bit 0 pump station I/O (always 1: local to PLC-100), 1 PLC-200, 2 PLC-300, 3 HMI |
| 23 | 24 | FLOAT_FAULT | bit 0 Tank A floats disagree, bit 1 Tank B |
| 24 | 25 | FILL_TIME_S | seconds on the current fill |
| 25 | 26 | FLOATS | HMI-facing tower inputs, frozen by VENDOR_TEST. Tank A bits 0-5, Tank B bits 8-13: LSL-x01, fill valve powered, supply valve powered, LSHH healthy, LSL-x02, LSH-x01 |
| 26 | 27 | SAFE_TO_LIFT | 1 = both tower PLCs talking, pump stopped, both fill valves unpowered and both towers below their low float (LSL-x01 dry) |

### Requests and settings, holding registers 1024-1063 (DS1025-DS1064, written by the HMI)

| HR | Index | Name | Values | Default |
|---|---|---|---|---|
| 1024 | 0 | HMI_HEARTBEAT | any changing count; stale for 5 s = HMI lost | |
| 1025 | 1 | MODE_REQUEST | 0 OFF, 1 AUTO, 2 MANUAL | 1 |
| 1026 | 2 | MANUAL_PUMP | 0/1, MANUAL only | 0 |
| 1027 | 3 | MANUAL_FILL_A | 0/1, MANUAL only. The PLC clears it when the tower's fill-stop float is wet, at high-high, or on a float fault | 0 |
| 1028 | 4 | MANUAL_FILL_B | 0/1, MANUAL only. Cleared the same way | 0 |
| 1029 | 5 | ACK | write 1; the PLC clears it. Silences the horn only | |
| 1030 | 6 | RESET | write 1; clears latched trips and float/flow faults. Turning HOA to OFF does the same locally | |
| 1031 | 7 | FILL_ENABLE_A | 0/1 | 1 |
| 1032 | 8 | FILL_ENABLE_B | 0/1 | 1 |
| 1033 | 9 | PRIORITY | 1 Tank A first, 2 Tank B first | 2 |
| 1034 | 10 | VENDOR_TEST | **deliberate weakness** for scenario 3: 1 Tank A, 2 Tank B. Cleared at power-up and in LOCAL | 0 |
| 1035 | 11 | SUPPLY_A | sector supply valve XV-202 0/1 | 1 |
| 1036 | 12 | SUPPLY_B | XV-302 0/1 | 1 |
| 1044 | 20 | MIN_RUN_S | 5-600 | 10 |
| 1045 | 21 | MIN_OFF_S | 5-600 | 10 |
| 1046 | 22 | MAX_FILL_S | 30-1800: swap towers after this if the other is waiting | 180 |
| 1047 | 23 | NO_FLOW | 100-1500 mL/min the pump must reach within 2 s. Set to about 60 % of the measured fill flow | 400 |
| 1048 | 24 | SHARE_S | 0-1800: the waiting tower below fill start this long, fill both | 60 |
| 1049 | 25 | LOW_S | 10-1800: LOW alarm after this long below fill start while calling | 90 |
| 1050 | 26 | LSL_MM | low float height, mm above the jar floor | 15 |
| 1051 | 27 | START_MM | fill-start float height | 45 |
| 1052 | 28 | STOP_MM | fill-stop float height | 100 |
| 1053 | 29 | HH_MM | high-high float height | 115 |
| 1054 | 30 | ML_PER_MM_X100 | jar area, mL per mm x 100 (95 mm ID jar = 710) | 710 |
| 1055 | 31 | FILL_TIMEOUT_S | 30-900: a tower filling with no float change this long trips the pump (leak). Set to about twice the slowest band at the measured flow | 120 |
| 1056 | 32 | FT101_K | 1-10000: FT-101 mL per 100 pulses (GUESS until calibrated on the bench) | 17 |
| 1063 | 39 | INIT_MARK | 12345 once defaults are loaded | |

The floats themselves start and stop the fill, so the heights in HR 1050-1054 do not change
control. They feed the stored-volume, demand and time-to-empty estimates, the flow-mismatch
limit (1.5 x the biggest band), and the HMI drawing. The v0.5 values are GUESSES until the
jar is measured; put the measured numbers there. They must rise in order (LSL < start < stop < HH).

**Write rules.** A CLICK cannot refuse a Modbus write to a DS register, so PLC-100 puts refused values back on the
next scan and the HMI reads back to see it. The last accepted set is kept in the shadow block below.

- In REMOTE, if any value is out of range, every request and setting (except the heartbeat) is put
  back to the last accepted set. MODE_REQUEST is checked before it reaches the mode, so a refused
  value never acts for a scan (audit F2).
- In LOCAL, and whenever HOA is not in AUTO, the operating requests (HR 1025-1036) come from
  constants in the program: MODE_REQUEST AUTO, no manual requests, ACK and RESET ignored, both fill
  enables and both supplies on, PRIORITY 2, VENDOR_TEST 0. Neither a remote request nor a write to
  the shadow block can change them. Settings (HR 1044-1063) keep their last accepted values. Only
  the HMI heartbeat is taken.
- If the HMI heartbeat stops while MODE_REQUEST is MANUAL, the PLC drops to AUTO and clears the
  manual requests.
- VENDOR_TEST is cleared at power-up. The block is retentive, and everything else in it is kept.

**Shadow block, HR 2024-2063 (DS2025-DS2064): internal.** PLC-100's last accepted copy of
HR 1024-1063, in the same index order. Only the ladder writes it. It is range-checked with the same
limits every scan and falls back to the program defaults if it fails. Any Modbus write to it is an
attack (detection rule W5 in `../docs/demo-scenarios.md`). In LOCAL a write here can still change a
setting within its range. `../software/baseline.py check` compares it with the request block.

## Alarm bits

Tank (ALARMS1, Tank A bits 0-7, Tank B bits 8-15):

| Bit | Alarm | Rule |
|---|---|---|
| 0 | HIGH | LSHH made, or LSH made 20 s after the fill valve closed while the sector supply is open |
| 1 | LOW | LSL-x02 clear for LOW_S while the tower is calling. VENDOR_TEST hides it from the HMI only |
| 2 | EMERGENCY | LSL-x01 dry: sector lights out |
| 3 | HIGH-HIGH | LSHH-x01 tripped, fill valve cut in hardware |
| 4 | FLOATS DISAGREE | a float wet above a dry one for 3 s, or LSHH made with LSH dry for 0.5 s. Latched until RESET |
| 5 | COMMS | no fresh data from the tower PLC for 3 s (its heartbeat bit C17 stopped changing, or Receive fails) |
| 6 | FLOW MISMATCH / NO PROGRESS | delivered flow less the sector's demand exceeds 1.5 x the biggest band (about 585 mL for the v0.5 jar) with no float changing, or the tower filled for FILL_TIMEOUT_S with no float changing. Latched, and trips the pump (station bits 11, 12). A sudden rise in demand can false-trip it, because the demand estimate is learned between floats: keep a step below fill − (fill − learned demand) / 1.5 (about 368 mL/min in the simulator) |
| 7 | VALVE | fill valve power does not match the command for 3 s (not in HAND) |

Station (ALARMS2): 0 reservoir LOW (LSL-100 dry, water missing from the loop), 1 reservoir
LOW-LOW (LSLL-100) or a wet drip tray (TF floats share the K1 chain), pump blocked in hardware,
2 LSLL chain open while LSL-100 is wet: a drip-tray leak or a float fault,
3 spare, 4 E-stop pressed or board up, 5 pump failed to start (3 s), 6 no flow within 2 s,
7 pump running with no fill valve powered (FD, 2 s), 8 pump running without a command,
9 spare (was RTU-100 comms; the pump station I/O is local to PLC-100), 10 HMI comms, 11 leak trip: fill timeout, 12 leak trip: flow mismatch,
13 pump trip: reservoir LSL-100 dry for 3 s, 14 K1 chain dropped (E-stop, board up, LSLL or a wet drip tray):
the pump stays off until RESET or HOA to OFF. Bits 5-7 and 11-14 are latched pump trips.

Interlocks (INTERLOCKS): 0 K1 chain open, 1 reservoir LOW-LOW or drip tray wet, 2 pump tripped (RESET needed),
3 no fill valve proven open, 4 min-off timer, 5 spare (was RTU-100 comms), 6 HOA not in AUTO.

Beacon XA-100 is on while any alarm is active, whatever ACK says (scenario 3 design). It
uses the real alarms, so VENDOR_TEST cannot hide a LOW from it. The horn XA-101 (optional, and
the HMI's horn indicator) is on while an alarm is unacknowledged.

## Control summary

- One tower fills at a time, priority tower first. Both fill if the waiting one has been below
  fill start for SHARE_S. A fill longer than MAX_FILL_S hands over to the waiting tower.
- Start: open the fill valve, wait for it to be proven open for 1 s (XV-x01 powered and FD),
  then start the pump. Stop: pump off, then close the valve 1 s later. Switching towers opens
  the new valve before closing the old one.
- No bypass: the pump trips if FT-101 is under NO_FLOW for 2 s, and if FD drops for 2 s.
- HAND is hard-wired and hold-to-run (the HOA HAND position springs back to OFF): K1 runs
  the pump and K-HAND opens both fill valves, downstream of the LSHH relays. K-FD (driven by
  FD) sits in the common pump feed ahead of the HOA, so in HAND and AUTO the pump can only run
  while some fill valve has power. The PLC stands back and does not trip on "no valve" in HAND.
- Leaks stop the pump (damage review C1): a fill with no float change for FILL_TIMEOUT_S, a
  flow mismatch, or LSL-100 dry for 3 s each trip the pump until RESET or HOA to OFF.
- After the K1 chain drops (E-stop, board up, LSLL, a wet drip tray) AUTO does not restart the pump on its own.
- MANUAL fills a tower only up to its fill-stop float, then clears that MANUAL_FILL request.

## Changes from the OpenPLC program

- Pump station I/O is wired to PLC-100, so "RTU-100 comms" (COMMS bit 0, ALARMS2 bit 9,
  INTERLOCKS bit 5) can no longer happen. The bits stay reserved so the HMI and scenario scripts
  keep their numbers; COMMS bit 0 always reads 1.
- Tower COMMS now also waits for the first good Receive after power-up.
- A refused write (REMOTE, a value out of range) puts back the whole request set, not only the
  fields that were range-checked.
- A MANUAL fill request also ends at high-high or on a float fault (a stuck fill-stop float),
  so MANUAL no longer cycles the pump on the LSHH relay.
- New setting FT101_K (HR 1056): FT-101 is a pulse input counted by the ladder, not a value
  from an RTU.
- The tower PLCs add a local fill-stop interlock and keep the fail-safe the ESP32 firmware was
  meant to have (fill shut after 5 s without PLC-100). A stopped CLICK turns all its outputs off.

## Open items

- Confirm on the bench: the divider threshold (3.0 V), the FT-101 pulse rate against the scan
  time, and how many Modbus TCP connections a C2-01CPU serves at once.
- Assign AD1 (and AD2 on the towers) to DF1/DF2 in the CLICK analog setup, 0-10.0 V.
- After commissioning, record the measured settings as the demo baseline:
  `python ../software/baseline.py save ../software/golden.json`.

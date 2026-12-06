# Water station OpenPLC tag map (v0.5, float-only jar towers)

This file is the single source of truth for addresses. The program is
`water_station.st`, the RTU polling config is `modbus_master.json`, and the Python
names are in `../software/tags.py`. If they ever disagree, fix them to match this file.

Last change: 2026-12-06, network section follows the merged IP plan (HMI 172.16.3.20 and vendor
host 10.99.0.50 settled, Wi-Fi RTUs, mirror port) and reserves the v2.x EAS read-only interface.
Before that, hardware damage-review fixes: leak trips (fill timeout %MW31, flow
mismatch and LSL-100 now stop the pump), K1-chain trip latched until RESET or HOA to OFF,
MANUAL fill ends at the fill-stop float, setpoint floors, SAFE_TO_LIFT (HR 26), K-FD moved
into the common pump feed. Before that, v0.5 screw-lid jar towers: float heights and jar area became
settings (%MW26-30). Before that: float-only tower level, LT-100 and the pump bypass dropped,
FD and LSL-100 added to RTU-100, K-HAND fill path, scenario 3 design choices (beacon, ACK,
vendor test).

## Network

Addresses come from `network/docs/ip-plan-v0.1.md` (water VLAN 30, `172.16.3.0/24`,
gateway `172.16.3.1` on EdgeRouter X #1). If this table and the IP plan differ, the IP plan wins.

| Device | Address | Role |
|---|---|---|
| PLC: OpenPLC Runtime v4 on a Raspberry Pi 4 | 172.16.3.50, Modbus TCP 502 | Modbus master to the RTUs, Modbus slave to the HMI |
| RTU-100 pump station (ESP32, Wi-Fi) | 172.16.3.51:502, unit 1 | Modbus slave |
| RTU-200 Tank A west (ESP32, Wi-Fi) | 172.16.3.52:502, unit 1 | Modbus slave |
| RTU-300 Tank B east (ESP32, Wi-Fi) | 172.16.3.53:502, unit 1 | Modbus slave |
| HMI (`hmi.py`, web 8080) | 172.16.3.20 | Modbus client of the PLC; the only allowed writer |
| Vendor remote-support host (scenarios 2 and 3) | 10.99.0.50, behind EdgeRouter X #2, routed, not NATed; vendor rule off by default | Modbus client of the PLC |
| Monitoring sensor (Zeek, Suricata) | no IP on VLAN 30; switch mirror of the PLC and Wi-Fi AP ports | Passive |

The RTUs join a WPA2 access point bridged onto VLAN 30. On one PC the simulator uses
127.0.0.1: PLC 5020, RTU-100/200/300 on 5021/5022/5023, presenter "world" on 5029.

### Reserved for v2.x (not built)

- **Supervisory zone.** HMIs move to `172.16.0.0/24` (VLAN 50) when a second sector arrives.
  The HMI address then changes from 172.16.3.20 to the supervisory zone, together with the
  Suricata and Zeek rules in the scenario script that name it.
- **Emergency Alert System (EAS) controller, 172.16.4.50** (`emergency/docs/eas-proposal-v0.1.md`).
  Read-only client of this PLC: FC 3 reads of HR 0 (HEARTBEAT, link check), HR 4 (ALARMS1) and
  HR 5 (ALARMS2), about once a second, never a write. It raises "water outage" for the west half
  on ALARMS1 bit 2 (Tank A EMERGENCY, LSL-201 dry) and for the east half on bit 10 (Tank B
  EMERGENCY, LSL-301 dry), and a console-only notice on ALARMS2 bit 14 (K1 chain dropped).
  VENDOR_TEST masks only the LOW bits, so it does not hide these from the EAS. The firewall
  allows 172.16.4.50 to 172.16.3.50 on TCP 502 only; the monitoring sensor treats any write
  from it as an alert. COMMS (HR 22) does not track the EAS: it sends no heartbeat.

## RTU side (each ESP32's own Modbus registers, 0-based)

| RTU | Discrete inputs (FC2) | Input registers (FC4) | Coils (FC15) | Holding register (FC6) |
|---|---|---|---|---|
| RTU-100 | 0 HS-101 HAND, 1 HS-101 AUTO, 2 HS-102 LOCAL, 3 K1 chain OK (E-stop, ZS-001 board down, LSLL-100, drip-tray floats TF-A, TF-B, TF-S), 4 YS-101 pump running, 5 XS-101 E-stop released and board down, 6 LSL-100 wet (38 mm), 7 FD a fill valve has power | 0 FT-101 mL/min, 1 heartbeat | 0 P-101 run, 1 XA-100 beacon, 2 XA-101 horn (optional) | 0 PLC watchdog |
| RTU-200 / RTU-300 | 0 LSL-x01 wet (low float, 15 mm), 1 XV-x01 fill valve powered, 2 XV-x02 supply valve powered, 3 LSHH-x01 healthy (115 mm float dry), 4 LSL-x02 wet (45 mm, fill start), 5 LSH-x01 wet (100 mm, fill stop) | 0 heartbeat | 0 XV-x01 fill, 1 XV-x02 supply | 0 PLC watchdog |

RTU failsafe when the PLC watchdog stops changing: RTU-100 turns the pump off after 2 s;
tank RTUs close the fill valve after 5 s and hold the supply valve where it was.

## PLC located variables (what the Modbus master fills in)

| RTU | Inputs | Outputs |
|---|---|---|
| RTU-100 | %IX100.0-.7 (DI 0-7), %IW100 FT-101, %IW101 heartbeat | %QX100.0-.2, %QW100 watchdog |
| RTU-200 | %IX101.0-.5 (DI 0-5), %IW110 heartbeat | %QX101.0-.1, %QW101 watchdog |
| RTU-300 | %IX102.0-.5 (DI 0-5), %IW120 heartbeat | %QX102.0-.1, %QW102 watchdog |

## What the HMI (and an attacker) sees on the PLC, port 502

OpenPLC's fixed slave layout: coil n = %QX(n/8).(n%8), discrete input n = %IX(n/8).(n%8),
input register n = %IW n, holding register n = %QW n for n < 1024 and %MW(n-1024) above.

So the RTU mirrors are readable at coils 800-817 and discrete inputs 800-821, input
registers 100-101, 110, 120.

### Status, holding registers 0-26 (%QW0-26, written by the PLC every scan)

| HR | Name | Meaning |
|---|---|---|
| 0 | HEARTBEAT | counts every scan |
| 1 | MODE | 0 OFF, 1 AUTO, 2 MANUAL (HAND shows as 2) |
| 2 | LOCAL | 1 = LOCAL: HMI writes are put back |
| 3 | PUMP_STATE | 0 stopped, 1 starting, 2 running, 3 tripped |
| 4 | ALARMS1 | Tank A bits 0-7, Tank B bits 8-15 (list below). HMI-facing: VENDOR_TEST masks LOW here |
| 5 | ALARMS2 | station alarms (list below) |
| 6 / 7 | UNACK1 / UNACK2 | unacknowledged bits; the horn is on while either is non-zero |
| 8 | INTERLOCKS | why the pump is held off (list below) |
| 9 | FILL_TARGET | 0 none, 1 A, 2 B, 3 both |
| 10 / 11 | BAND_A / BAND_B | 0 below the low float, 1 low float to fill start, 2 start to stop, 3 stop to HH, 4 at HH. Frozen by VENDOR_TEST |
| 12 | RES_STATE | 0 OK, 1 LOW (LSL-100), 2 LOW-LOW (LSLL-100), 3 unknown |
| 13 | FLOW | FT-101 mL/min |
| 14 | STORED | mL in both towers, estimated from the bands |
| 15 / 16 | TTE_A / TTE_B | s to the emergency floor at the timed demand, 32767 = n/a |
| 17 / 18 | DEMAND_A / DEMAND_B | sector demand, mL/min, timed between floats |
| 19 | STARTS | pump starts |
| 20 | RUN_MIN | pump run minutes |
| 21 | TIMER_S | min-run / min-off time left |
| 22 | COMMS | bit 0 RTU-100, 1 RTU-200, 2 RTU-300, 3 HMI |
| 23 | FLOAT_FAULT | bit 0 Tank A floats disagree, bit 1 Tank B |
| 24 | FILL_TIME_S | seconds on the current fill |
| 25 | FLOATS | HMI-facing tower inputs, frozen by VENDOR_TEST. Tank A bits 0-5, Tank B bits 8-13, in RTU DI order |
| 26 | SAFE_TO_LIFT | 1 = all RTUs talking, pump stopped, both fill valves unpowered and both towers below their low float (LSL-x01 dry) |

### Requests and settings, holding registers 1024-1063 (%MW0-39, written by the HMI)

| HR | %MW | Name | Values | Default |
|---|---|---|---|---|
| 1024 | 0 | HMI_HEARTBEAT | any changing count; stale for 5 s = HMI lost | |
| 1025 | 1 | MODE_REQUEST | 0 OFF, 1 AUTO, 2 MANUAL | 1 |
| 1026 | 2 | MANUAL_PUMP | 0/1, MANUAL only | 0 |
| 1027 | 3 | MANUAL_FILL_A | 0/1, MANUAL only. The PLC clears it when the tower's fill-stop float is wet | 0 |
| 1028 | 4 | MANUAL_FILL_B | 0/1, MANUAL only. Cleared the same way | 0 |
| 1029 | 5 | ACK | write 1; the PLC clears it. Silences the horn only | |
| 1030 | 6 | RESET | write 1; clears latched trips and float/flow faults. Turning HOA to OFF does the same locally | |
| 1031 | 7 | FILL_ENABLE_A | 0/1 | 1 |
| 1032 | 8 | FILL_ENABLE_B | 0/1 | 1 |
| 1033 | 9 | PRIORITY | 1 Tank A first, 2 Tank B first | 2 |
| 1034 | 10 | VENDOR_TEST | **deliberate weakness** for scenario 3: 1 Tank A, 2 Tank B | 0 |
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
| 1063 | 39 | INIT_MARK | 12345 once defaults are loaded | |

The floats themselves start and stop the fill, so the heights in HR 1050-1054 do not change
control. They feed the stored-volume, demand and time-to-empty estimates, the flow-mismatch
limit (1.5 x the biggest band), and the HMI drawing. The v0.5 values are GUESSES until the
jar is measured; put the measured numbers there. They must rise in order (LSL < start < stop < HH).

**Write rules.** The PLC cannot refuse a Modbus write, so it puts refused values back on the
next scan and the HMI reads back to see it. In LOCAL every request above is put back,
including ACK and RESET; only the HMI heartbeat is taken. In REMOTE a write is put back if any
value is out of range. If the HMI heartbeat stops while MODE_REQUEST is MANUAL, the PLC drops to
AUTO and clears the manual requests.

## Alarm bits

Tank (ALARMS1, Tank A bits 0-7, Tank B bits 8-15):

| Bit | Alarm | Rule |
|---|---|---|
| 0 | HIGH | LSHH made, or LSH made 20 s after the fill valve closed while the sector supply is open |
| 1 | LOW | LSL-x02 clear for LOW_S while the tower is calling. VENDOR_TEST hides it from the HMI only |
| 2 | EMERGENCY | LSL-x01 dry: sector lights out |
| 3 | HIGH-HIGH | LSHH-x01 tripped, fill valve cut in hardware |
| 4 | FLOATS DISAGREE | a float wet above a dry one for 3 s, or LSHH made with LSH dry for 0.5 s. Latched until RESET |
| 5 | COMMS | tank RTU heartbeat stale for 3 s |
| 6 | FLOW MISMATCH / NO PROGRESS | delivered flow less the sector's demand exceeds 1.5 x the biggest band (about 585 mL for the v0.5 jar) with no float changing, or the tower filled for FILL_TIMEOUT_S with no float changing. Latched, and trips the pump (station bits 11, 12) |
| 7 | VALVE | fill valve power does not match the command for 3 s (not in HAND) |

Station (ALARMS2): 0 reservoir LOW (LSL-100 dry, water missing from the loop), 1 reservoir
LOW-LOW (LSLL-100) or a wet drip tray (TF floats share the K1 chain), pump blocked in hardware,
2 LSLL chain open while LSL-100 is wet: a drip-tray leak or a float fault,
3 spare, 4 E-stop pressed or board up, 5 pump failed to start (3 s), 6 no flow within 2 s,
7 pump running with no fill valve powered (FD, 2 s), 8 pump running without a command,
9 RTU-100 comms, 10 HMI comms, 11 leak trip: fill timeout, 12 leak trip: flow mismatch,
13 pump trip: reservoir LSL-100 dry for 3 s, 14 K1 chain dropped (E-stop, board up, LSLL or a wet drip tray):
the pump stays off until RESET or HOA to OFF. Bits 5-7 and 11-14 are latched pump trips.

Interlocks (INTERLOCKS): 0 K1 chain open, 1 reservoir LOW-LOW or drip tray wet, 2 pump tripped (RESET needed),
3 no fill valve proven open, 4 min-off timer, 5 no RTU-100 comms, 6 HOA not in AUTO.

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

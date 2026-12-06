# Emergency Alert System (EAS) proposal v0.1

Status: **parked for Cyber City v2.x. Nothing built or bought.** The first working iteration is
the water station only; this proposal waits until water works end to end. Marked **GUESS** where a
number or choice still needs checking.

**Nothing in v1 depends on this.** The one thing worth doing now is keeping the emergency subnet
`172.16.4.0/24` free in the IP plan.

## Summary

The town gets an Emergency Alert System: outdoor warning sirens and alert lamps on the board, a
control-centre touchscreen console, and links to the other sectors so their incidents raise public
alerts. It brings back the Rocky Cyber EAS of 2017-2018 on the Cyber City 2.0 stack: Python and
Modbus TCP like the water station, on the legacy emergency subnet `172.16.4.0/24`.

It gives the demos something water alone can't: an **alerting system that is itself a target**.
A false alarm or a silenced siren is easy for an audience to understand, and both have happened
for real (below).

## What carries over from Rocky Cyber

The old EAS Pi's SD card was recovered in Dec 2026 (salvage notes are kept locally, not in this
repo: the card held real credentials).

| Kept | Dropped |
|---|---|
| The concept: "Town of Rocky Cyber Emergency Management Services Portal" with analog sirens, FM and TV broadcast, email and master alerts | The PHP and Laravel 5 code (end of life, mostly framework boilerplate) |
| The address: controller at `172.16.4.50` | wiringPi `gpio` calls (wiringPi is discontinued); use gpiozero |
| The Pi board and the 7 in touchscreen | The SD card (damaged filesystem, still holds credentials and the 2018 red team's reverse shell) |
| The siren-on, siren-off operator screen idea | The downloaded siren MP3s and alert pictures, unless their licence is confirmed. Generate tones and draw our own icons instead |
| The 2018 red-team attack paths, rebuilt as planted, documented weaknesses (scenarios below) | Any real password, Wi-Fi key or account from the old card |

## What the audience sees

| Item | On the board | Behaviour |
|---|---|---|
| XA-401 siren tower, west | Printed pole near the west buildings with a small speaker and an amber LED beacon | Wails and flashes during an alert |
| XA-402 siren tower, east | Same, east half | Same |
| XL-403 "boil water" lamp | Small panel lamp at the town hall | On during a water-quality or water-outage notice |
| Control centre console | Salvaged Pi with the 7 in touchscreen at the presenter's end | Shows active alerts, siren status, sector status, and the alert-release screen |
| Broadcast | Console speaker | Plays the alert message as text-to-speech, standing in for radio and TV |

**GUESS:** two sirens, one per water sector, so sector alerts line up with the water design's west
and east halves.

## Control design

```
 HMIs (172.16.0.20 laptop, 172.16.0.21 touchscreen)
        │  Modbus TCP 502
        ▼
 EAS controller  172.16.4.50  (Python, pymodbus, gpiozero)  ──read only──► Water PLC 172.16.3.50
        │  GPIO on the same Pi (GUESS: no RTU needed for this sector)
        ▼
 Siren amps and beacons (12 V), XL-403 lamp, console speaker
```

- **Same pattern as water:** a controller program separate from the screens, a tag file, an
  event log of every write, and unit tests for the logic.
- **Alert sources:** an operator alert from an HMI, an automatic alert from another sector (water
  first, then power), and a siren test.
- **Alert release:** an operator selects the alert type and area, then a second action confirms it
  within 30 s (**GUESS**). The real-world lesson is from Hawaii in January 2018, where one click
  sent a false missile alert and no quick cancel existed; afterwards a second person had to confirm.
- **Cancel:** an operator can cancel any alert at once, and a cancel always plays a short
  "all clear".
- **Local override:** a key switch HS-401 on the console box: NORMAL, or SIREN DISABLE (hardware cut
  in the siren amps' 12 V feed). The presenter can always silence the sirens, whatever the software
  does.
- **Siren timeout:** sirens stop after 3 min unless renewed (**GUESS**), so a stuck output can't
  wail through the whole demo.

### Starter tag list (GUESS until the tag map exists)

| Tag | Type | Meaning |
|---|---|---|
| XA-401, XA-402 | Coil | Siren west, siren east |
| XL-403 | Coil | Boil-water or water-outage lamp |
| HS-401 | Discrete input | Key switch at SIREN DISABLE |
| ZS-401 | Discrete input | Siren amp feed powered (proves the hardware cut) |
| ALERT_CODE | Holding register | 0 none, 1 tornado, 2 water outage, 3 boil water, 4 power outage, 9 test |
| ALERT_AREA | Holding register | 0 all, 1 west, 2 east |
| ALERT_ARM, ALERT_CONFIRM | Holding registers | Two-step release |
| WATER_LINK_OK | Discrete input (internal) | Polling the water PLC succeeds |

## Links to other sectors

| From | Condition (water tags from `water/plc/TAG_MAP.md`) | EAS action |
|---|---|---|
| Water | A sector at its emergency floor (LSL-201 or LSL-301 dry) | "Water outage" for that area, XL-403 on |
| Water | Leak trip latched (K1 chain dropped) | Operator notice on the console only, no siren |
| Power (later) | Substation feeder lost | "Power outage" for that area; sirens keep working on a battery (**GUESS**: a small 12 V battery pack, which is itself a demo point) |

Interface, as reserved in `water/plc/TAG_MAP.md`: FC 3 reads of HR 0 (HEARTBEAT, link check),
HR 4 (ALARMS1) and HR 5 (ALARMS2) about once a second. West outage = ALARMS1 bit 2 (Tank A
EMERGENCY), east outage = ALARMS1 bit 10 (Tank B EMERGENCY), console notice = ALARMS2 bit 14
(K1 chain dropped). VENDOR_TEST masks only the LOW bits, so water scenario 3 does not hide an
outage from the EAS.

The EAS controller only **reads** from the water PLC. The IP plan allows `172.16.4.50` to reach
`172.16.3.50` on TCP 502, with any Modbus write flagged by the monitoring sensor.

## Scenarios

| # | Scenario | Built on | What the audience sees | Detection and recovery |
|---|---|---|---|---|
| E1 | **False alarm** | Modbus has no login (like water scenario 2); also the April 2017 Dallas incident, where a replayed radio signal set off all 156 outdoor sirens | Both sirens wail with no emergency | Suricata: a write to the EAS coils not from an HMI. Recovery: key switch to SIREN DISABLE, cancel, find the source |
| E2 | **Silenced warning** | Attacker blocks or overrides alerts during a real water outage | The tank drains to its emergency floor and the lamp stays dark | The water HMI shows the outage, the EAS doesn't: the alerting path needs its own monitoring |
| E3 | **IT foothold into OT** | 2018 red team: a workflow tool (Node-RED) with no login, used to open a shell | The console Pi is taken over, then the attacker tries to reach the water PLC | With default deny, only the read-only rule exists, so writes to water are blocked and logged. Without it, they get through |
| E4 | **Weak web console** | 2018 red team: a web page running shell commands, a password in the code, SQL injection | Attacker triggers sirens through the console's own web page | A planted, documented `debug` page (like water's `VENDOR_TEST`), off unless the scenario switches it on |

E3 and E4 must be **deliberate and documented**, with a reset script, so nothing is left armed after
a demo the way the 2018 card was.

## Parts (rough, prices not checked)

| Item | Qty | Rough cost |
|---|---|---|
| Salvaged Pi and official 7 in touchscreen | 1 | $0 (check the model: a Pi 3 is enough) |
| New 32 GB microSD card | 1 | $8 |
| 3 W speaker with a PAM8403 amp board, per siren | 2 | $10 |
| 12 V amber LED beacon or panel lamp | 2 + 1 | $7 |
| 2-channel relay board, HIGH trigger | 1 | $4 |
| Key switch, 2 position | 1 | $6 |
| Fuse holders, wire, 12 V to 5 V buck | 1 lot | $8 |
| Printed siren poles and console box | | $0 if the water station's ASA spool has enough left (**GUESS**), otherwise about $22 for a second spool |
| **Total** | | **about $43** |

12 V comes from its own fused branch, not from the water station's supply.

## Safety

- Keep the sirens **quiet**: limit each amp to a comfortable indoor level (**GUESS**: about
  75-80 dB at 1 m) and test before an audience. Real piezo sirens exceed 100 dB; don't use them.
- 12 V DC only, fused branch, GFCI strip, the same as water.
- The console runs on the isolated demo network only. Rebuild it from a setup script before every
  event, so nothing from a previous demo stays on it.

## Build order (v2.x, after water works end to end)

1. Confirm the Pi model, flash a current Raspberry Pi OS, and start a kiosk browser at boot.
2. Write `software/`: tags, alert logic with unit tests, Modbus server, a simulator for the sirens,
   and a console page in the same style as `water/software/hmi_static/`.
3. Read-only link to the water simulator (`water/software`) on one PC.
4. Wire one siren tower on the bench, then the second, then the board.
5. Scenarios E1 and E2, then E3 and E4 with their reset script.

## Open items

- [ ] Is the emergency sector wanted for the same event as water, or later?
- [ ] One siren per water sector, or a single siren for the whole town?
- [ ] Where on the board can the console and the two siren poles go (check the scan and the railroad)?
- [ ] OK to run the EAS controller on the touchscreen Pi, or should the controller and the console
      screen be separate machines like water's PLC and HMI?

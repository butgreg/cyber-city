# Water Station Wiring for CLICK PLUS PLCs (v0.1)

Dec 6, 2026 · @Gregory

This doc replaces the controller side of `wiring-plan-v2.md`: the Raspberry Pi running OpenPLC and
the three ESP32 RTUs are gone, and three donated CLICK PLUS PLCs take their place. The field side
of `wiring-plan-v2.md` still holds as written: the 12 V supply and fuses, the K1 chain, the latched
K1 trip, hold-to-run HAND, K-HAND, K-FD, the LSHH relays, the valves, floats, lamps, service
lights, cables W-A, W-B, W-KA, W-KB, W-L and the tower hydraulics. Addresses and nicknames are
in `water/plc/TAG_MAP.md`; if the two differ, TAG_MAP.md wins.

## Summary

- **Three CLICKs, one per site.** PLC-100 is the controller and the pump station I/O
  (172.16.3.50). PLC-200 runs Tank A and PLC-300 runs Tank B (172.16.3.52 and .53). PLC-100
  reads and writes the tower PLCs with Send/Receive over Modbus TCP, so the network still shows a
  controller talking to two field sites. 172.16.3.51 is no longer used.
- **One kit per site, all identical:** C2-01CPU, C2-08DR-6V in the option slot, C0-08CDR and
  C0-08SIM on the right-side stack, and a 24 V wall adapter. Nothing else is needed to run them.
- **One off-board control panel.** All three PLCs, the pump station relays and the 12 V fuses sit
  in one panel on the pump station shelf beside the reservoir (never over the tub), where the
  pump station box was. Each tower keeps a small junction box under the board in the old RTU box
  spot, with its fuses and relays but no logic.
- **Wired Ethernet.** All three PLCs plug into the water switch. No Wi-Fi access point is needed.
- **Hardwired safety is unchanged.** The PLCs only add a contact in series with protection that
  works without them.
- **24 V stays in the panel.** Every circuit that leaves the panel toward the water is 12 V. The
  24 V-only inputs (X001-X004 on the C2-08DR-6V) are used only for contacts inside the panel.

## Panel layout

| Item | Notes |
|---|---|
| PLC-100, PLC-200, PLC-300 | Each CPU with its three modules, on a DIN rail. About 3 x 12 cm wide each (guess, check the module widths) |
| Three 24 V wall adapters | On the GFCI strip with the 12 V supply |
| F1-F6 and new F7 | F1 10 A at the 12 V supply, F2 3 A pump, F3 1 A beacon, F4/F5 5 A tower feeds, F6 1 A pump-station signals, F7 1 A PLC output common |
| K1, K-FD, KP-101 | 12 V automotive relays with 1N4007 across each coil. KP-101 is new (interposing relay for the pump, replaces RTU relay CH1) |
| HS-101 HOA, E-stop, XA-100 beacon | On the panel face. HS-101 pole A switches 12 V as before; pole B switches 24 V to X001/X002 |
| PC817 module, one channel used | FT-101 level shift (below) |
| 10k/10k dividers | One per analog input used, on a small terminal strip |
| Terminal blocks | 12 V bus, 0 V bus, 24 V for HOA pole B, Cat5e landings for each tower |

Panel size is a guess at 40 x 30 x 10 cm until the DIN rail is laid out. The SIM module toggles
are reachable from the front: SIM toggle 1 on PLC-100 (X201) is the LOCAL/REMOTE selector.

**Common 0 V.** Tie each 24 V adapter's 0 V to the 12 V 0 V bus at one point in the panel. The
inputs and analog inputs read 12 V nodes against that common. Check that each adapter's output is
isolated from mains earth before tying them together.

## PLC-100: pump station

The pump station circuits 1 to 7 in `wiring-plan-v2.md` stay as written, with two changes:

- **AUTO leg.** HS-101 AUTO goes to the KP-101 contact instead of RTU relay CH1. KP-101's coil
  is fed from F7 through PLC-100 Y001, with a 1N4007 across it.
- **Beacon.** XA-100 is fed from F3 through PLC-100 Y002 directly (the lamp draws well under the
  1 A relay rating). Y003 can drive an optional 12 V horn the same way.

Circuit 8 (RTU power) and circuit 9 (the PC817 feedback module) are removed. Each 12 V feedback
node now lands on a PLC input:

| Input | Source | How |
|---|---|---|
| X001 HAND, X002 AUTO | HS-101 pole B | Pole B common to +24 V; HAND and AUTO throws to X001 and X002. Input common to 0 V. Neither on = OFF |
| X003 FT-101 pulses | YF-S401 signal | Sensor powered from 12 V if its datasheet allows (5-24 V on most listings, GUESS), otherwise from a 5 V regulator. Signal drives a PC817 input through 1k; the PC817 output switches 24 V into X003. Each pulse is about 0.17 mL; at 0.8 L/min that is about 80 Hz, near the limit of counting in ladder. See open items |
| AD1 (DF1) XS-101 | Wire after ZS-001 (E-stop released, board down) | 10k/10k divider to AD1, about 6 V when healthy. The ladder treats more than 3.0 V as on |
| X101 K1 chain OK | K1 coil pin 86 | 12 V direct to the 12-24 V input |
| X102 pump running | Pump + | 12 V direct |
| X103 LSL-100 wet | 12 V through LSL-100 (closed while wet) | 12 V direct. The float now switches a PLC input instead of an ESP32 pull-up |
| X104 FD | FD line after the diode-OR | 12 V direct. The input draws a few mA alongside the K-FD coil |
| X201 LOCAL | SIM toggle 1 | Replaces the HS-102 Local/Remote switch |

| Output | Load |
|---|---|
| Y001 | KP-101 coil (pump, AUTO leg) |
| Y002 | XA-100 beacon |
| Y003 | XA-101 horn (optional) |

## PLC-200 and PLC-300: tower sites

The tower junction box keeps circuits 1 to 8 of the tank site section in `wiring-plan-v2.md`,
with RTU relay CH1 and CH2 replaced by interposing relays KV-x01 (fill) and KV-x02 (supply).
Circuit 9 (RTU power) and circuit 10 (the PC817 module) are removed. The tower PLC sits in the
panel and reaches its junction box over one Cat5e cable per tower (W-CA and W-CB, about the
length of W-A and W-B). The 0 V reference is the black conductor of W-A or W-B.

| Cat5e pair and colour | Signal | At the tower | At the panel |
|---|---|---|---|
| 1 white-orange | KV-x01 coil + | KV-x01 coil, 1N4007 across it | PLC Y001 (common fed from F7) |
| 1 orange | KV-x02 coil + | KV-x02 coil, 1N4007 across it | PLC Y002 |
| 2 white-green | LSL-x01 wet | LED side of LSL-x01 | X101 |
| 2 green | Below fill start | LSL-x02 lamp node (12 V while below 45 mm) | X102 |
| 3 white-blue | LSH-x01 wet | Fc through LSH-x01 (closed while wet) | X103 |
| 3 blue | LSHH healthy | K-x01 coil (12 V while LSHH dry) | X104 |
| 4 white-brown | Fill valve powered | XV-x01 + | 10k/10k divider to AD1 |
| 4 brown | Supply valve powered | XV-x02 + | 10k/10k divider to AD2 |

The relay coils draw about 0.15 A, within a 24 AWG Cat5e conductor. The input signals carry a
few mA. The X102 node also feeds the low-level lamp XL-x03 with no relay or PLC in its path, so
the "screen lies" scenario still has a hardware truth source. The 33k/10k divider and zener that
fed GPIO16 are no longer needed.

| Output | Load |
|---|---|
| Y001 | KV-x01 coil (fill valve, after K-x01 at the tower) |
| Y002 | KV-x02 coil (supply valve) |

**Failsafe.** A tower PLC closes its fill valve when its own fill-stop float is wet and 5 s after
PLC-100's heartbeat stops. A CLICK in STOP or without power turns every relay off, so the valves
close and the pump has no FD. The LSHH relay still cuts the fill coil in hardware.

## Network

All three PLCs connect to the water switch on VLAN 30 with Cat5e patch cords from the panel. The
switch port mirror for the monitoring sensor covers the three PLC ports and the HMI port, so Zeek
sees every HMI poll and every PLC-100 to tower Send/Receive. The Wi-Fi access point for the RTUs
is not needed.

Programming: the HMI laptop connects to a PLC's Ethernet port 1 through the atolla ZH-301 USB hub's
Ethernet port, or over the CPU's micro-USB port, with the current stable CLICK Programming
Software. The ladder source is Python (`water/plc/click/`); `export.py` writes a nickname CSV
and a ladder CSV per program for import (`water/plc/click/export/`).

## Parts list changes

The combined, current list with checked sources is `parts-list-v0.1.md`. Against the parts list
in `wiring-plan-v2.md`:

| # | Item | Change | Effect |
|---|---|---|---|
| 1 | ESP32 DevKitC x3 | Removed | -$24 |
| 2 | 12V-to-5V buck converters x3 | Removed | -$8 |
| 3 | 2-channel relay boards x3 | Removed | -$12 |
| 4 | PC817 modules x3 | One kept, for FT-101 | -$10 |
| 19 | Local/Remote switch | Removed (SIM toggle) | -$3 |
| 26 | W5500 modules | Removed | (was not in the total) |
| 27 | OpenPLC host Pi | Removed | -$0 or -$60 |
| 29 | 12V automotive relays, 5-pack (KP-101, KV-201, KV-202, KV-301, KV-302) | New | +$9 (guess) |
| 30 | Cat5e cable, about 6 m, plus patch cords | New | +$6 (guess) |
| 31 | Panel enclosure, DIN rail, terminal blocks | New | +$20 (guess) |
| 32 | CLICK PLUS kits x3 | Donated | $0 |

The build comes to about **$306** (guess), against about $388 for the OpenPLC build with the new
Pi it needed. The C2-NRED module is not in the build: the single option slot already holds the
C2-08DR-6V. If dashboards or logging are wanted later, a Node-RED container on the HMI laptop
reads PLC-100 over Modbus TCP for $0.

## Changes to the drawings

The interconnect plan (`drawings/interconnect-plan.png`) shows the control panel, the tower
junction boxes, cables W-CA and W-CB and the wired PLC network. The two ladder drawings
(`pump-station-schematic`, `tank-site-schematic`) still show the ESP32 relay boards, PC817 taps and
GPIO numbers. Their field circuits are correct; read the RTU relays as the interposing relays and
the PC817 taps as the PLC inputs in the tables above.

## Open items

- [ ] Bench-check one kit before wiring: power it from its 24 V adapter, load the exported
  program, confirm X101-X104 switch on at 12 V and the analog inputs read about 6 V through the
  divider.
- [ ] FT-101 pulse counting: measure the CLICK scan time with the program loaded. If it misses
  pulses at 80 Hz, move FT-101 to a high-speed counter input or count it with a divider stage.
  Check the C2-08DR-6V input response time on its spec sheet.
- [ ] YF-S401 supply voltage: confirm 12 V is allowed on the chosen sensor's datasheet.
- [ ] Number of Modbus TCP connections each CLICK PLUS accepts at once (the HMI, PLC-100's
  Send/Receive, the EAS and attack scripts all take one).
- [ ] Redraw the two ladder drawings with the PLC inputs and interposing relays.
- [ ] Panel size and position on the pump station shelf.
- [ ] Water switch: three free ports on VLAN 30, all in the mirror session.

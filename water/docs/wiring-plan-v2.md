<!-- Markdown copy of the living doc https://claude.ai/artifact/E1hU19cAxLFsuHw7FxH3TT (revision 359) as of 2026-12-06. The doc is the source of truth. Drawings are in drawings/. -->

# Water Station Wiring Plan and Parts List (v2, three tanks)

> **Controller superseded (6 Dec 2026).** The Raspberry Pi with OpenPLC and the three ESP32 RTUs are replaced by three CLICK PLUS PLCs. The controller-side wiring, pin assignments, OpenPLC slave map and parts changes are in `click-wiring-v0.1.md`. The field wiring in this doc (supply, fuses, K1 chain, HAND, K-FD, LSHH relays, valves, floats, lamps, lights, cables) still holds; read "RTU relay CH1/CH2" as the interposing relays and "RTU box" as the tower junction box.

Dec 5, 2026 · @Gregory

## Summary and key decisions

This is the wiring plan for [Water System v0.5](https://claude.ai/artifact/6jyzf9PagHUtuUWWeVxS4s): one main reservoir on the table and two jar water towers inside the railroad loop, one for each half of the city. Three ESP32 remote telemetry units (RTUs) do all the field wiring: RTU-100 at the pump station and RTU-200 and RTU-300 under the board near the two towers. A Raspberry Pi runs the OpenPLC Runtime as the controller and polls the RTUs over Modbus TCP. The presenter laptop runs the HMI. Neither wires to anything but the network. Hardware interlocks act with no software in the path: the K1 chain (E-stop, board-down switch, reservoir low-low float and three drip-tray leak floats) cuts the pump, the K-FD relay stops the pump unless a fill valve has power, and each tower's high-high float cuts its own fill valve. The budget build comes to about **$328 if a spare Pi were reused, or about $388 with the new Pi it needs (no spare Pi is available)**. Nothing has been bought. Hydraulics, setpoints and control logic live in Water System v0.5. This doc covers the wiring, pins, parts and electrical safety. Ladder schematics, a plan-view interconnect drawing and a cable schedule are in the Schematics and cable plan section.

Decisions in this version (each one can change):

- **Three ESP32 RTUs instead of one Pi wired to everything.** Each site is its own Modbus TCP device, like a real tank site, so the network shows three field devices to monitor and attack. OpenPLC polls them as Modbus slave devices.
- **Relay drivers throughout.** Each RTU has a 2-channel HIGH-trigger relay board, so outputs stay off while a board boots or crashes. The RTU firmware also turns its outputs off when the PLC stops writing.
- **Every float that guards a load drives a 12V relay coil, never the load itself.** The floats are rated 0.5A, the pump draws up to 1A and each valve up to 1.1A.
- **Level by float switches only (decided 5 Dec).** Four floats per tower: service light 15 mm, fill start 45 mm, fill stop 100 mm, high-high trip 115 mm (Water System v0.5 jar towers). No analog level sensor, so the HMI shows level in steps.
- **Leaks stop the pump in hardware.** A float in each valve-house drip tray and one under the sleeve exit sit in the K1 chain, so a burst line stops the pump in AUTO and HAND. The PLC also trips the pump on a fill timeout, a flow mismatch and a low reservoir.
- **No unattended restart.** HAND is hold-to-run, and after the K1 chain drops, AUTO stays off until RESET on the HMI or the Hand-Off-Auto switch goes to OFF.
- **YF-S401 flow meter.** The pump is throttled to about 0.8 L/min, inside the YF-S401's 0.3 to 6 L/min range.
- **A 10A 12V supply.** Two supply valves stay open all the time, so the worst-case load is about 7.4A.

Changed on 6 Dec 2026: the Critical and High findings of the [hardware damage-risk review](https://claude.ai/artifact/RzteZV6xBWzDnBtrzJPq49) and its simple Medium ones are folded into every section below (drip-tray floats, RTU box placement, hold-to-run HAND, K-FD in the common pump feed, protected ESP32 inputs, vented valve houses, F4/F5 5A, RTU firmware failsafe). Still open from the review: M1, a bench flow test of one valve and the pump before buying the rest, and M2, a pump sump with the LSLL height set from a submergence test.

## Layout on the city board

The electronics sit in three places: a pump station box on its own shelf beside the reservoir, and an RTU box under the board near each tower. The valves sit on the surface in small valve houses beside each tower. All wiring between them runs under the board, so nothing electrical crosses the railroad on the surface. Positions come from Water System v0.5 and the 3D scan. The scan is accurate to about 2 cm and the track trace to about 3 cm. Board-local positions are x from the left edge and y from the back (hinge) edge, in cm.

| Item | Where | Wiring there |
|---|---|---|
| T-100 reservoir and P-101 pump | Table beside the board's back-left corner, scan X -47 to -17, Z -38 to 2 (scan +Z is the front edge) | Pump leads, LSLL-100 (32 mm, K1 chain) and LSL-100 (38 mm, alarm and PLC trip) floats, YF-S401 on the pump discharge |
| Pump station box | Its own shelf beside the reservoir, never over it, off the board | RTU-100, 12V 10A supply, inline fuses F1 to F6, K1, K-FD, Hand-Off-Auto, Local/Remote, E-stop on the lid, XA-100 lamp |
| T-200 Tower A (west half), jar tower | Centre board-local (28.5, 54) | Four floats through the jar lid, cable W-L down one leg |
| T-300 Tower B (east half), jar tower | Centre board-local (126.5, 54) | Same as Tower A |
| Valve houses | On the surface at about (26, 40) and (124, 40): an open-bottom, vented ASA cover over a drip tray | XV-x01 fill valve, XV-x02 supply valve, HV-x03 demand valve, drip-tray float TF-A or TF-B |
| Tank RTU boxes | Under the plywood about 22 cm in front of each tower, at board-local x 21 to 36 (A) and 119 to 134 (B), y 68 to 78. At least 20 cm sideways from every penetration and on its front side | RTU-200 or RTU-300, Fa to Fc fuses, K-x01, K-HAND-x, PC817 module, light MOSFET |
| Sleeve exit | Low point where the return sleeve leaves the back rail | TF-S float in a small tray under the sleeve |
| Service lights | LEDs inside each half's buildings | Fed from that half's RTU box |

![Water System v0.5 placement plan and elevation: reservoir and pump station shelf beside it, Tower A and Tower B in the loop, valve houses with drip-tray floats, tank RTU boxes 22 cm in front of each tower, sleeve and pipe bridge](drawings/water-v0.5-placement-elevation.png)

- **Runs to the tank RTUs:** W-A (about 1.6 m) and W-B (about 2.6 m), each a 4-core 18 AWG feed, plus W-KA and W-KB, the 2-core 22 AWG K1 loop pairs to the drip-tray floats, and no network cable, because the RTUs are on Wi-Fi. All are clipped to the underside of the board, never under the return sleeve or a penetration. *(Lengths are guesses from the scan.)*
- **Voltage drop:** about 0.33V on W-B at 3A, which the valves and relays tolerate.
- **Through the board:** every penetration (tower bulkheads, float cable, valve-house leads, sleeve) gets its own hole, drilled through the coating first, with a rubber grommet sealed with silicone. A small sloped plastic drip shield under each penetration drains into the sleeve, away from the boxes. Every cable enters its box from below with a drip loop. The tank stands, valve houses and RTU boxes fasten with wood screws into the plywood.
- **Float cable:** all four tower floats leave through the jar lid under the lift-off roof (leave about 10 cm of slack so the lid can come off), as one 8-core 24 AWG cable W-L down a printed channel in the leg away from the audience, then through its sealed hole to the RTU box.
- **Height:** the board top is 19.7 cm above the table, the jar floor 28.4 cm and the tower top about 47.8 cm, so each tower stands about 28 cm above the board against buildings of 4 to 13 cm.

The board is open underneath and hinged along its back edge, so the front lifts up at an angle. That suits the RTU boxes, because lifting the board exposes them for service. But everything mounted to the board moves with it, and every cable from the pump station crosses the hinge line.

- **Cross the hinge at the back-left corner, through a grommeted hole in the back frame rail just below the hinge.** The pump station sits there, so the feeds to the tank RTUs and the fill main cross close to the hinge, where lifting moves them least.
- **Service loop of about 20 cm** at the hinge for each cable bundle, with strain relief clamps on both the table side and the board side. Use stranded wire only, because solid wire cracks when flexed. The front lifts about 76 cm (2.5 ft), which tilts the board about 47 degrees. Keep the board-side clamp within 10 cm of the hinge: there, a full lift pulls about 8 cm of cable, well inside the loop.
- **A disconnect at the hinge (optional).** A lever-connector block or a plug per tank site on the board side lets the board come off completely.
- **RTU boxes, valve houses and tank stands are screwed to the board** with every part fastened inside, because they tilt with it. Mounting the RTU boxes on the board means only the pump station feeds cross the hinge. Each RTU box sits on the front side of the penetrations, so water running toward the hinge when the board lifts moves away from it. Keep each box under about 10 cm deep. Drain the towers and drip trays before lifting (steps in Water System v0.5), and lower the board slowly the first time to check that nothing hits.
- **A board-down switch** (ZS-001, a lever microswitch at the front edge, closed while the board is down) sits in series with the E-stop in the K1 chain, so the pump cannot run while the board is up. The HMI shows SAFE TO LIFT (holding register 26) only when all RTUs are talking, the pump is stopped, both fill valves are unpowered and both towers are below their low float.

## Power and hardware interlock wiring

The pump runs only while relay K1 is held in and relay K-FD is held in. K1 is held in only while the E-stop is released, the board is down, the reservoir is above its low-low float and all three drip trays are dry. K-FD is held in only while some fill valve actually has power. Each tower's fill valve opens only while its own relay K-201 or K-301 is held in by that tower's high-high float. A hacked controller, a crashed RTU or a cut wire can stop the pump or close a valve, but cannot overfill a tower, run the pump dry, dead-head it against closed valves or keep it pumping into a leak.

*(Interlock diagram widget: see the living doc.)*

RTU-100 can only add a second switch (relay CH1) in AUTO. It can never close K1 or K-FD. HAND bypasses RTU-100 but not K1 or K-FD, and it runs only while the presenter holds the switch. Each tower site repeats the pattern: the high-high float holds in K-201 or K-301, and that relay's contact feeds the RTU's fill-valve relay and the HAND relay.

### Pump station circuits (RTU-100)

1. **Supply:** 12V 10A adapter, then fuse **F1 10A** at its output, then inline blade fuses for each branch. Everything after F1 is the "12V bus."
2. **Pump interlock (K1):** 12V bus, then the E-stop (NC contact), then the board-down switch ZS-001 (closed while the board is down), then LSLL-100 (closed while the float is wet), then the drip-tray floats TF-A and TF-B (through the W-KA and W-KB loop pairs) and TF-S (each closed while dry), then K1 coil pin 86. Pin 85 goes to 0V. A 1N4007 sits across the coil, cathode on pin 86.
3. **Permissive bus:** fuse **F2 3A**, then K1 pin 30. K1 pin 87 (normally open) is the permissive bus.
4. **Hand-Off-Auto, pole A (HS-101, (ON)-OFF-ON):** permissive bus to the toggle's common. AUTO (maintained) goes to relay CH1 COM. HAND (momentary, springs back to OFF) goes through D-HAND (1N5408) and also out on the white HAND conductor of W-A and W-B to the K-HAND relays at the towers.
5. **Pump feed (K-FD):** CH1 NO and the D-HAND cathode join, then the K-FD contact, then pump +. Pump − goes to 0V, with a 1N4007 across the pump. The K-FD coil is driven by the fill-demand (FD) line, so in AUTO and HAND the pump runs only while some fill valve has power.
6. **Alarm lamp:** fuse **F3 1A**, then relay CH2, then XA-100, a 12V LED panel lamp.
7. **Tank site feeds:** fuse **F4 5A** to W-A (Tower A) and **F5 5A** to W-B (Tower B). A site draws up to about 3A.
8. **RTU power:** fuse **F6 1A**, then a 12V-to-5V buck converter set to 5.0V, then the ESP32's 5V pin and the relay board's DC+.
9. **Feedback through a 4-channel PC817 module:** input 1 senses the wire after ZS-001 (E-stop released and board down). Input 2 senses the K1 coil (whole chain OK). Input 1 OK without chain OK means LSLL-100 or a drip-tray float opened; if LSL-100 is still wet, it is a leak. Input 3 senses pump + (pump running). Input 4 senses the FD line (a fill valve has power).

The presenter can always fill locally by holding HAND, and the E-stop, board switch, low-low float, leak floats and high-high floats still protect everything in HAND.

### Tank site circuits (RTU-200, and RTU-300 the same)

1. **Feed:** W-A lands on a terminal block in the tank RTU box. Inline fuses split it: **Fa 2A** fill valve, **Fb 2A** supply valve, **Fc 1A** lights, floats and RTU.
2. **Fill interlock (K-201):** Fc, then LSHH-201 (closed while dry, opens when wet), then the K-201 coil, then 0V, with a 1N4007 across the coil.
3. **Fill valve:** Fa, then K-201 pin 30. Pin 87 feeds relay CH1 COM and, in parallel, the K-HAND-A contact. Both go to XV-201 +. XV-201 − goes to 0V, with a 1N4007 across the coil. LSHH therefore cuts the fill valve in AUTO and HAND.
4. **HAND relay (K-HAND-A):** the white HAND conductor drives its coil, with a 1N4007 across it.
5. **Fill demand:** XV-201 + goes through D-FD (1N4007) to the green FD conductor back to the pump station, where it drives K-FD and PC817 input 4.
6. **Supply valve:** Fb, then relay CH2, then XV-202 +. XV-202 − goes to 0V, with a 1N4007 across the coil.
7. **Service lights:** Fc, then LSL-201 (closed while wet), then the LED string. The string's low side goes through an IRLZ44N to 0V. The gate is driven from XV-202 + through a 10k/4.7k divider, with a 100k pull-down. The lights are on only while the tower is above its emergency floor and the supply valve is powered.
8. **Low-level lamp:** Fc, then LSL-202 (closed while the water is below 45 mm), then a 1k resistor and the XL-203 lamp to 0V, with no relay or RTU in the path. GPIO16 reads the same node through a 33k/10k divider and a 3.6V zener.
9. **RTU power:** Fc, then a 12V-to-5V buck converter set to 5.0V.
10. **Feedback through a 4-channel PC817 module:** input 1 senses XV-201 + (fill valve powered). Input 2 senses the K-201 coil (high-high float healthy). Input 3 senses XV-202 + (supply valve powered). Input 4 senses the LED side of LSL-201 (tower above its emergency floor).

### Why the float drives a relay instead of the pump

Cheap float switches are reed switches rated about 10W and 0.5A. The pump draws up to 1A plus a start-up surge, and each solenoid valve draws up to 1.1A, so a float switching either one directly would weld or burn its reed. An automotive relay coil draws about 0.15A, well inside the float's rating, and its contacts carry the load. The service-light LED strings and the low-level lamps are the exception: they go straight through their float, so each string must stay under 0.3A.

### Logic side at each RTU

- **Shared ground:** each ESP32 is powered from its site's 12V through a buck converter, so the 12V and logic sides share 0V at that site. 12V signals reach a GPIO only through a PC817 or the protected divider on tank GPIO16.
- **Buck converters:** set each to 5.0V and measure it unloaded and under load before an ESP32 is connected.
- **Relay board:** DC+ to the buck's 5V, DC- to 0V, trigger jumper on H, so outputs stay off while the ESP32 boots or crashes. These boards have no JD-VCC jumper. Check that a 3.3V signal on IN switches each relay before connecting an ESP32.
- **PC817 modules:** power each module's output side from 3.3V, never 5V, so no output can pull a GPIO above 3.3V.
- **Inputs that leave the box:** every GPIO wired to a float or switch outside its box gets a 1k series resistor and a 3.6V zener (BZX55C3V6) to 0V at the pin.
- **YF-S401 (RTU-100 only):** 5V power, with a 10k pull-up from the signal to 3.3V, and always a 10k/20k divider between the sensor output and the pin, because many of these sensors pull their output up to 5V themselves.
- **Switches:** Hand-Off-Auto pole B and the Local/Remote toggle switch a GPIO to 0V.
- **Pull-ups:** GPIO34 to 39 have no internal pull-ups, so each one used gets a 10k pull-up to 3.3V.
- **Firmware:** `water/rtu/rtu_firmware/rtu_firmware.ino` sets every output LOW at boot, runs a 2 s task watchdog, and turns the pump off or the fill valve shut when the PLC watchdog register goes stale or Wi-Fi drops. Outputs stay off until the PLC writes again. Not yet compiled; bench tests are in `water/rtu/README.md`.

## Pin assignments

All three RTUs use the same ESP32 DevKitC (WROOM-32) pinout, so one firmware build covers them, with a setting for the site type. The pins avoid the boot-strapping pins 0, 2, 12 and 15. GPIO34 to 39 are input-only and have no internal pull-ups. The OpenPLC host (the Pi) uses no GPIO and talks to the RTUs over Modbus TCP only.

| Tag | Signal | Dir | RTU-100 pump station | RTU-200 / RTU-300 tank site | Wiring and logic |
|---|---|---|---|---|---|
| P-101 / XV-x01 | Relay CH1 | Out | GPIO25: pump run | GPIO25: fill valve open | HIGH = on |
| XA-100 / XV-x02 | Relay CH2 | Out | GPIO26: alarm lamp | GPIO26: supply valve open | HIGH = on |
| FT-101 | YF-S401 pulses | In | GPIO27 (pulse counter) | spare | 10k pull-up to 3.3V, 10k/20k divider |
| FD | Fill demand, a fill valve has power | In | GPIO13 | – | PC817 input 4, active LOW |
| LSL-100 / LSL-x02 | Reservoir low float / tower fill-start float | In | GPIO16: LSL-100, dry contact | GPIO16: LSL-x02 lamp node, 33k/10k divider | RTU-100: internal pull-up, 1k + 3.6V zener, LOW = wet. Tanks: HIGH = below 45 mm |
| LSH-x01 | Tower fill-stop float (100 mm) | In | spare | GPIO17, dry contact | Internal pull-up, 1k + 3.6V zener |
| HS-101 | Hand-Off-Auto | In | GPIO32 HAND, GPIO33 AUTO | – | Internal pull-ups. LOW = selected. Both HIGH = OFF |
| LSL-x01 | Tower above emergency floor | In | – | GPIO32 | PC817 input 4, active LOW |
| ZSO-x01 | Fill valve powered | In | – | GPIO33 | PC817 input 1, active LOW |
| HS-102 | Local/Remote | In | GPIO34 | – | 10k pull-up. LOW = Local |
| ZSO-x02 | Supply valve powered | In | – | GPIO34 | PC817 input 3, active LOW, 10k pull-up |
| XS-101 | K1 chain healthy | In | GPIO35 | – | PC817 input 2, active LOW, 10k pull-up |
| LSHH-x01 | High-high float healthy (K-x01 held in) | In | – | GPIO35 | PC817 input 2, active LOW, 10k pull-up |
| YS-101 | Pump running | In | GPIO36 | – | PC817 input 3, active LOW, 10k pull-up |
| XS-102 | E-stop released and board down | In | GPIO39 | – | PC817 input 1, active LOW, 10k pull-up |
| Ethernet | W5500 module, if wired | – | SCK 18, MISO 19, MOSI 23, CS 5, INT 4, RST 14 | same | Only if the RTUs use wired Ethernet instead of Wi-Fi |

The relay boards are HIGH-trigger, so the ESP32's weak boot-time pin states leave every output off until the firmware starts. GPIO17 at RTU-100 is spare. The active-LOW inputs are inverted in firmware, so every discrete input the PLC sees reads 1 when its condition is true.

### OpenPLC slave device map

| RTU and address | Discrete inputs (%IX) | Coils (%QX) | Input registers (%IW) | Holding register write (%QW) |
|---|---|---|---|---|
| RTU-100 pump station, 172.16.3.51 | %IX100.0 HAND, .1 AUTO, .2 Local, .3 K1 chain OK (E-stop, ZS-001, LSLL-100, drip trays), .4 pump running, .5 E-stop released and board down, .6 LSL-100 reservoir low (GPIO16), .7 FD fill demand (GPIO13) | %QX100.0 P-101 run, .1 XA-100 alarm lamp, .2 XA-101 horn (optional; no spare relay at RTU-100, so the HMI sounds the horn) | %IW100 FT-101 flow (mL/min), %IW101 RTU-100 heartbeat | %QW100 heartbeat |
| RTU-200 Tank A, 172.16.3.52 | %IX101.0 LSL-201 service-light float, .1 fill valve powered, .2 supply valve powered, .3 LSHH-201 healthy, .4 fill-start float LSL-202 (45 mm), .5 fill-stop float LSH-201 (100 mm), .6 to .7 spare | %QX101.0 XV-201 fill, .1 XV-202 supply | %IW110 RTU-200 heartbeat | %QW101 heartbeat |
| RTU-300 Tank B, 172.16.3.53 | %IX102.0 LSL-301, .1 fill valve powered, .2 supply valve powered, .3 LSHH-301 healthy, .4 fill-start float LSL-302, .5 fill-stop float LSH-301, .6 to .7 spare | %QX102.0 XV-301 fill, .1 XV-302 supply | %IW120 RTU-300 heartbeat | %QW102 heartbeat |

This table mirrors the final map in `water/plc/TAG_MAP.md` in the repo. If the two ever differ, TAG_MAP.md wins.

The PLC writes each RTU's watchdog register (%QW100 to %QW102) every scan. When it stops changing, the RTU firmware turns its outputs off: pump off after 2 s at RTU-100, fill valve shut after 5 s at the tank sites. Outputs stay off until the PLC writes again. The PLC raises a communications alarm when an RTU heartbeat (%IW101, %IW110, %IW120) stops. The IP addresses follow the IP plan (network/docs/ip-plan-v0.1.md): water VLAN 30, 172.16.3.0/24, gateway 172.16.3.1, OpenPLC Pi at 172.16.3.50, RTUs at .51 to .53, HMI at .20.

## Schematics and cable plan

Three drawings, regenerated 6 Dec 2026 after the damage review. The SVG and PNG files are in the team repo under `water/docs/drawings/` and in project files under `water-station/`. Lengths and box sizes are guesses until measured on the real board.

### Pump station ladder (RTU-100)

![RTU-100 pump station ladder after the damage review: K1 chain with drip-tray floats, K-FD contact in the common pump feed, hold-to-run HAND, F4/F5 5A, protected logic inputs](drawings/pump-station-schematic.png)

- **K1 chain.** E-stop, ZS-001, LSLL-100 and the three drip-tray floats in series with the K1 coil. Any of them opening drops the pump in every mode.
- **HAND fill.** HS-101 is an (ON)-OFF-ON DPDT: HAND springs back to OFF. The HAND throw feeds the pump through D-HAND (1N5408) and also drives the HAND conductor out to both tank sites, so the fill valves open while it is held. The diode stops AUTO from back-feeding that conductor.
- **Fill demand (FD) and K-FD.** Each tank site sends 12V back on its green conductor whenever its fill valve has power. The two lines are diode-OR'd, drive the K-FD coil and land on PC817 input 4 (GPIO13). The K-FD contact sits in the common pump feed, after the AUTO and HAND legs join, so a welded CH1 contact or a hung RTU cannot dead-head the pump. The HAND conductor is taken before K-FD, so the valves open first and pull K-FD in.
- **Reservoir.** LSLL-100 (32 mm) is in the K1 chain. LSL-100 (38 mm) is a dry contact on GPIO16 with a 1k series resistor and 3.6V zener; the PLC alarms on it and trips the pump after 3 s dry.
- **Alarm lamp.** XA-100, a 12V LED panel lamp on relay CH2 (GPIO26). The HMI sounds the horn.
- **F4 and F5 are 5A.** A tank site draws up to about 3A (two valves at 1.1A, 0.3A of lights, relay coils and logic).

### Tank site ladder (RTU-200, RTU-300 the same)

![RTU-200 tank site ladder after the damage review: LSHH relay, HAND relay, fill valve, D-FD 1N4007, supply valve, service lights, 33k/10k divider with zener](drawings/tank-site-schematic.png)

- K-HAND-A (K-HAND-B at Tower B) is wired in parallel with relay CH1, after the K-201 contact. LSHH therefore still cuts the fill valve in HAND.
- The FD output is taken from the fill valve's supply node through D-FD, a 1N4007 (it carries the K-FD coil current). It is high only while that valve actually has power.
- The service lights come on only while the tower is above its emergency floor and the supply valve has power. This is the hardware truth source the "screen lies" scenario relies on.
- Level is sensed by floats only. LSH-x01 (fill stop, 100 mm) goes to GPIO17 as a dry contact. LSL-x02 (fill start, 45 mm) switches 12V to the low-level lamp.
- **Low-level lamp for the "screen lies" scenario (rung 7, chosen 5 Dec).** LSL-x02 is mounted to close when the water is below 45 mm. It feeds a 12V low-level lamp (XL-203, XL-303) straight from Fc, with no relay or RTU in the path. A bare LED takes a 1k resistor; a 12V panel pilot lamp needs none. The RTU reads the same node through a 33k/10k divider on GPIO16 (2.8V at 12V, 3.1V at 13.2V), with a 3.6V zener to 0V. Float load is about 15 mA plus 0.3 mA for the divider, far under the float's 0.5A rating.
- **Float cable path (v0.5 jar towers).** All four floats screw down through the jar lid, so their leads leave through the top of the tower under the lift-off roof as one 8-core 24 AWG cable (W-L, about 1 m), down a printed channel in one leg to a grommeted, silicone-sealed hole and on to the RTU box. Leave about 10 cm of slack under the roof.

### Interconnect plan and cable schedule

![Plan view: reservoir and pump station, Tower A and Tower B, valve houses with drip-tray floats, tank RTU boxes, feed cables W-A and W-B, K1 loop pairs, Pi touchscreen at the front-right corner, the front facing the audience; cable schedule; and a logical network diagram of water VLAN 30](drawings/interconnect-plan.png)

| Enclosure | Outside size (guess) | Where |
|---|---|---|
| Pump station box (RTU-100, relays, fuses, HOA, L/R, E-stop on the lid) | 20 x 15 x 7.5 cm | Own shelf beside the reservoir, back-left, off the board. Never over the tub |
| Tank RTU box (RTU-200, RTU-300) | 15 x 10 x 6 cm | Screwed under the plywood about 22 cm in front of each tower, at least 20 cm from every penetration, cables entering from below. Never under the return sleeve |
| Valve house (fill, supply and demand valves) | 10 x 8 x 7 cm open-bottom cover over a drip tray | On the surface beside each tower. Printed in ASA with large side vents; valves on 5 mm standoffs so no print touches a coil |

Feed cables W-A and W-B are 4-core 18 AWG: red +12V, black 0V, white HAND, green FD. At 3A over 2.6 m the drop is about 0.33V. The K1 loop pairs W-KA and W-KB (2-core 22 AWG) run beside them to TF-A and TF-B and back. All of them cross the hinge through one grommet in the back rail, with a 20 cm service loop clamped within 10 cm of the hinge.

## Parts list

This is the budget build. It comes to about **$328 if the legacy Water Pi (172.16.3.50 in the old docs) can be reused**, or about **$388 with a new Raspberry Pi 4 1GB kit**. The RTUs are on Wi-Fi (decided 6 Dec), so the W5500 modules are not bought; wired Ethernet would add $15. No spare Pi is available (settled 6 Dec): the other Pi on the board runs the building lights. The build therefore uses a new Pi, about $388. No ASA filament is on hand, so a 1 kg spool is now in the list (item 28) and every printed part is ASA. Prices marked "sourced" come from a vendor page checked on 5 Dec 2026. The rest are guesses from typical listings. Pi prices rose several times in 2025 and 2026, so the Pi line is the least certain. Nothing has been bought.

| # | Item | Qty | Est. cost | Price basis | Notes |
|---|---|---|---|---|---|
| 1 | ESP32 DevKitC (WROOM-32) | 3 | $24 | guess | One per RTU |
| 2 | 12V-to-5V buck converter, 1A or more | 3 | $8 | guess | Set to 5.0V before connecting |
| 3 | 2-channel 5V relay board, optocoupled, HIGH trigger | 3 | $12 | guess | Pump and lamp, or fill and supply valve |
| 4 | 4-channel PC817 optocoupler input module | 3 | $15 | guess | Output side on 3.3V |
| 5 | 12V 5-pin automotive relay, 5-pack, plus one single relay | 1 + 1 | $10 | guess | K1, K-201, K-301, K-HAND-A, K-HAND-B, plus K-FD |
| 6 | IRLZ44N logic-level MOSFET | 2 | $6 | guess | Service light switch at each tower |
| 7 | 12V brushless submersible pump | 1 | $12 | guess | Throttled to about 0.8 L/min |
| 8 | 12V NC zero-pressure solenoid valve, 100 % duty | 4 | $44 | sourced, out of stock | Fill and supply valve per tower. Listing must state 100 % duty and coil watts (6 W or less is better) |
| 9 | Float switches, 10-pack | 2 | $24 | guess | 13 used: LSLL-100, LSL-100, four per tower, and drip-tray floats TF-A, TF-B, TF-S |
| 10 | YF-S401 flow sensor | 1 | $8 | guess | Pump discharge |
| 11 | Reservoir tub, about 40 x 30 x 10 cm, with lid | 1 | $10 | guess |  |
| 12 | Wide-mouth screw-lid clear jars, about 95 mm ID | 2 | $10 | guess | Wet vessel inside each printed tower |
| 13 | Tubing and fittings | 1 lot | $22 | guess | Includes the 3/8 in overflow bulkheads |
| 14 | Towers, stands, pipe bridge, valve-house covers, RTU boxes |  | $0 | guess | 3D printed in ASA from item 28 |
| 15 | Drip trays (small food containers) | 3 | $6 | guess | Under each valve house and under the sleeve exit |
| 16 | 12V 10A power supply | 1 | $20 | guess | Worst case about 7.4A |
| 17 | Inline blade fuse holders and fuses | 12 | $10 | guess | F1 to F6, plus Fa, Fb and Fc at each tower |
| 18 | HOA switch, (ON)-OFF-ON DPDT | 1 | $6 | guess | HAND momentary, AUTO maintained |
| 19 | Local/Remote SPST switch | 1 | $3 | guess |  |
| 20 | E-stop, NC, twist release | 1 | $9 | guess |  |
| 21 | Diodes, zeners and resistors (1N4007, 1N5408, 1N4148, BZX55C3V6, 1k, dividers, pull-ups) | 1 lot | $8 | guess |  |
| 22 | Wire: 4-core 18 AWG about 5 m, 2-core 22 AWG about 9 m, 8-core 24 AWG about 2 m, hookup wire | 1 lot | $23 | guess | See the cable schedule |
| 23 | 12V LED panel lamps (XA-100, XL-203, XL-303) | 3 | $7 | guess | Two 2-packs |
| 24 | LEDs for service lights | 1 pack | $6 | guess | Keep each string under 0.3A |
| 25 | Lever microswitch ZS-001, closed while the board is down | 1 | $3 | guess | In the K1 chain |
| 26 | W5500 Ethernet module (optional) | 3 | $15 | guess | Only if the RTUs are wired |
| 27 | OpenPLC host | 1 | $0 or about $60 | guess | Reuse the legacy Water Pi, or a Pi 4 1GB with PSU and microSD |
| 28 | ASA filament, 1.75 mm, 1 kg | 1 | $22 | guess | None on hand. Prints the towers, stands, bridge, valve-house covers and RTU boxes; ASA holds up to coil heat where PLA and PETG are marginal. Print with an enclosure and ventilation. |

| Build | Total |
|---|---|
| Items 1 to 25 and 28, legacy Water Pi reused, RTUs on Wi-Fi | about $328 |
| Same with a new Pi 4 1GB kit | about $388 |
| Plus wired Ethernet (item 26, not planned) | about $403 |

Cuts considered and not taken: one ESP32 instead of three saves about $16 but removes the three field devices the attack scenarios use. Manual supply valves save $22 but lose the "isolate a sector" scenario. Running OpenPLC on the HMI laptop saves the Pi but breaks the loss-of-supervision demo, because killing the HMI would also kill the controller.

### Amazon picks

These are candidate Amazon listings for each line above, found by search on 5 Dec 2026. Amazon blocks automated page reads, so price, stock and the spec sheet are unconfirmed on every listing. The costs in the table above are still estimates. Check the "before buying" column on each listing. Nothing has been bought.

| # | Part | Amazon listing | Check before buying |
|---|---|---|---|
| 1 | ESP32 DevKitC, 3 | [AITRIP 3-pack ESP32-DevKitC, WROOM-32D](https://www.amazon.com/AITRIP-ESP32-DevKitC-Development-ESP32-WROOM-32D-Compatible/dp/B08HMJ1X6W) | 38-pin DevKitC layout, so the pin map holds |
| 2 | Buck 12V to 5V, 3 | [HiLetgo LM2596S 5-pack](https://www.amazon.com/clp/B00LTSC564) | Adjustable: set each to 5.0V before connecting an ESP32 |
| 3 | 2-channel relay board, 3 | [5-pack 2-channel 5V relay, optocoupled, high/low trigger](https://www.amazon.com/Isolated-Optocoupler-Trigger-Raspberry-5V-2Channel/dp/B0BLYPBKS4) | Has the high/low trigger jumper (needs HIGH) |
| 4 | PC817 4-channel input, 3 | [Alinan PC817 4-channel 4-pack](https://www.amazon.com/Alinan-Optocoupler-Isolation-Converter-Photoelectric/dp/B09ZH6D7CQ) | Input side rated 3.6 to 30V |
| 5 | Automotive relays, 5 | [Nilight 50003R 5-pin relay 5-pack with sockets](https://www.amazon.com/clp/B0748F1JK4) | Sockets with leads save crimping |
| 6 | IRLZ44N, 2 | [YINETTECH IRLZ44N 10-pack](https://www.amazon.com/YINETTECH-Transistors-29x10x4-5mm-Electronic-Controllable/dp/B0D3Q24JH6) | Must be IRL (logic level), not IRF |
| 7 | Pump | [12V 6W food-grade brushless submersible pump, 2 L/min](https://www.amazon.com/Submersible-Water-Pump-Grade-Brushless/dp/B07R39RSRZ) | Throttled to about 0.8 L/min with the fixed throttle; confirm current draw |
| 8 | Solenoid valves, 4 | [1/4 in direct-acting NC brass valve, "zero pressure start", 12V DC, EPDM](https://www.amazon.com/Solenoid-Normally-pressure-Orifice1-5mm-EPDM_DC12V/dp/B0D8XT47B2) | Most important check: it must open at 0 psi, because the towers give only a few cm of head. Also check that the listing states 100 % duty and the coil watts (6 W or less is better), and NPT-to-barb adapters for 3/8 in tube |
| 9 | Float switches, 2 x 10 | [Float switch 10-pack, 12/24V](https://www.amazon.com/Float-switch-Sensing-Switch-Sensor/dp/B0DW8TT9LM) | Small body that fits through the jar lid, reversible NO/NC, contact rating at least 0.5A. Buy two packs: 13 are used, including the three drip-tray floats |
| 10 | YF-S401 flow sensor | [uxcell YF-S401, 1/4 in, 0.3 to 6 L/min](https://www.amazon.com/uxcell-Effect-Flowmeter-Counter-YF-S401/dp/B07WDCTY7D) | Barb fits the tube |
| 13 | Tubing | [Rollerflex food-grade clear vinyl, 1/4 in ID x 3/8 in OD, 50 ft](https://www.amazon.com/clp/B07D9DJZCX) | Matches the 3/8 in OD tube in Water System v0.5 |
| 16 | 12V 10A supply | [BINZET 12V 10A 120W adapter](https://www.amazon.com/BINZET-Adapter-Converter-Regulator-Flexible/dp/B00Z9X4GLW) | Add a 5.5 mm barrel jack pigtail |
| 17 | Inline fuse holders | [18 AWG inline ATC fuse holder 5-pack with 60 fuses](https://www.amazon.com/Inline-Holder-Automotive-Standard-Electric/dp/B0B4JW94TK) | The build needs 12 holders, so this means 3 packs. That probably costs more than the $10 line; a 6-way fuse block is the fallback |
| 18 | HOA switch | Not linked | Needs an (ON)-OFF-ON DPDT toggle: HAND momentary (springs back to OFF), AUTO maintained. Avoid ON-OFF-ON (HAND would stay on) and (ON)-OFF-(ON) (AUTO would spring back) |
| 20 | E-stop | [uxcell 22 mm mushroom E-stop, twist release, 1NO 1NC](https://www.amazon.com/Uxcell-Mushroom-Button-Emergency-Release/dp/B008ZY5OZO) | Wire the NC contact |
| 22 | 4-core feed cable | [West Penn 3244 18 AWG 4-conductor, 25 ft](https://www.amazon.com/clp/B001N4EZVC) | Shielded, which is more than needed; any stranded 18/4 works |
| 23 | Panel lamps | [Alpinetech L22 22 mm 12V DC LED pilot light, 2-pack](https://www.amazon.com/Alpinetech-Pilot-Panel-Indicator-Light/dp/B00HU06PIY) | 12V DC version; two packs for XA-100, XL-203 and XL-303 |
| 25 | ZS-001 board-down switch | [HiLetgo KW12-3 roller lever microswitch 10-pack](https://www.amazon.com/HiLetgo-KW12-3-Roller-Switch-Normally/dp/B07X142VGC) | Spares for the leak and lid switches |

Not linked: diodes, BZX55C3V6 zeners and resistors (any assortment kit), 2-core 22 AWG and 8-core 24 AWG cable, LEDs, the tub, jars and drip trays (household items), the Pi, the ASA filament, and the W5500 modules (not planned).

## Safety notes

- **Mains stays in the wall adapters.** Plug the 12V supply and the controller into a GFCI power strip. Keep the strip off the floor and out of the table edge's drip line. Nothing on the model or under the board runs above 12V DC.
- **Fuse at the source, then at each branch.** F1 10A sits right at the supply's output. F2 3A pump, F3 1A lamp, F4 and F5 5A tank feeds and F6 1A logic protect the branches, and Fa 2A, Fb 2A and Fc 1A protect each valve and the lights at each tower.
- **Load budget.** Worst case, with both towers filling: pump about 1A *(guess)*, four valves 4.4A, six relay coils 0.9A, LEDs about 0.6A, lamps and logic about 0.5A. That totals about 7.4A, 74% of the 10A supply. Each tower site draws up to about 3A, inside its 5A fuse.
- **Wire sizes.** 18 AWG for the 12V bus, pump, tower feeds and valve leads, 22 AWG for signals and the K1 loop pairs. Ferrules on stranded wire in screw terminals.
- **Flyback diodes** on the pump, all four valves and all six relay coils.
- **Valve coil heat.** The two supply valves stay energized for the whole demo. Buy valves whose listing states 100 % duty and the coil wattage. Each valve house is an open-bottom ASA cover with large side vents, with the valves on 5 mm standoffs so no print touches a coil. PLA softens around 55 to 60 °C, so never use it here. At the first wet test, measure the coil and the cover after 30 minutes and stop if the print passes about 60 °C.
- **Fail-safe defaults.** All valves are normally closed, relay boards are HIGH-trigger, and K1, K-FD, K-201 and K-301 are normally open. Loss of power, a crashed RTU, a stale PLC watchdog or a cut wire leaves the pump off and the fill valves shut.
- **Leaks and trips.** A wet drip tray drops K1 in hardware. The PLC also trips the pump on a fill timeout (no float change within 120 s while filling), on delivered water not reaching the tower (1.5 times the fill band, net of demand) and on the reservoir low float. Every pump trip and a K1 drop stay latched until RESET on the HMI or HOA to OFF, so the pump never restarts on its own. The LSHH relays K-201 and K-301 stay self-resetting: a latch that needs the board lifted to reset is ruled out (6 Dec), and the PLC already latches the pump trip.
- **Water under the board.** No RTU box or cable sits under the return sleeve or within 20 cm of a penetration. Drip shields under each penetration drain into the sleeve. Before lifting the board, set Hand-Off-Auto to OFF, wait for SAFE TO LIFT on the HMI, and drain the towers and trays. The board-down switch stops the pump anyway.
- **Test the interlocks before every demo.** Hold HAND and lift the LSLL-100 float out of the water: the pump must stop. Press the E-stop: the pump must stop, and must stay off after release until RESET or HOA to OFF. Lift each drip-tray float: the pump must stop. With a fill valve open, lift that tower's LSHH float: the valve must close. Release HAND: the switch must spring back to OFF and the pump stop.
- **Demo network.** Modbus TCP has no authentication. Keep the RTUs and controller on the isolated demo network, never on venue Wi-Fi. The RTUs use Wi-Fi: give them their own WPA2 access point bridged onto VLAN 30. The network reuses the legacy gear: EdgeRouter X #1 is the gateway (172.16.3.1) and firewall, with the vendor rule off by default; EdgeRouter X #2 is the "vendor site" router (10.99.0.0/24) for scenarios 2 and 3; the Ubiquiti switch mirrors the PLC and access point ports to the monitoring sensor, so Zeek sees every HMI poll and every PLC-to-RTU poll. The access point is the Wi-Fi access point already in Cyber City, so none is bought. Its model, and the switch model with its mirroring and VLAN support, are still to confirm from the equipment inventory.

## Guesses and open questions

Guesses in this version:

- Prices without a link are typical-listing guesses, not quotes. The only valve found that meets the zero-pressure need is out of stock.
- The pump's current draw is unknown until a model is chosen. Buy one valve and the pump first and bench-test the flow (review item M1).
- Cable run lengths come from the scan and assume the board is open underneath.
- The LSHH relays (K-201, K-301) are needed because the float's 0.5A rating is below the valve's 1.1A.

Open items:

- [ ] Service-light LEDs: the building lights already run from the lights Pi. The water design adds service-light LEDs, fed from the tank RTU boxes, to some of the same buildings. Decide whether they share the buildings, use separate LEDs, or the lights Pi follows a "sector supplied" signal instead.
- [ ] Under-board space: it already carries the board's cable runs and stores spare railroad cars and other loose items. Check that the RTU boxes, sleeve and cable runs leave that storage usable and keep water away from it.

Settled on 6 Dec:

- The table beside the back-left corner has 30 x 40 cm free for the reservoir, plus room for a separate shelf beside it for the pump station box.
- The RTUs connect by Wi-Fi, not wired Ethernet.
- The LSHH relays reset by themselves when the level drops. A latch that needs the board lifted to reset is ruled out; pump trips latch in the PLC.
- ASA filament is not on hand and is to be purchased.

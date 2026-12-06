<!-- Markdown copy of the living doc https://claude.ai/artifact/E1hU19cAxLFsuHw7FxH3TT (revision 139) as of 2026-12-06. The doc is the source of truth. Drawings are in drawings/. -->

# Water Station Wiring Plan and Parts List (v2, three tanks)

Dec 5, 2026 · @Gregory

## Summary and key decisions

This is the wiring plan for Water System v0.3: one main reservoir on the table and two sector tanks inside the railroad loop, one for each half of the city. Three ESP32 remote telemetry units (RTUs) do all the field wiring: RTU-100 at the pump station and RTU-200 and RTU-300 under the two tanks. A Raspberry Pi runs the OpenPLC Runtime as the controller and polls the RTUs over Modbus TCP. The presenter laptop runs the HMI. Neither wires to anything but the network. Three hardware interlocks act with no software in the path: the reservoir's low-low float and the E-stop cut the pump, and each tank's high-high float cuts its own fill valve. The budget build comes to about **$289 if the legacy Water Pi can be reused, or about $349 with a new Pi** (was $485). Nothing has been bought. Hydraulics, setpoints and control logic live in [Water System v0.3](https://claude.ai/artifact/6jyzf9PagHUtuUWWeVxS4s). This doc covers the wiring, pins, parts and electrical safety. Ladder schematics, a plan-view interconnect drawing and a cable schedule are in the Schematics and cable plan section.

Decisions in this version (each one can change):

- **Three ESP32 RTUs instead of one Pi wired to everything.** Each site is its own Modbus TCP device, like a real tank site, so the network shows three field devices to monitor and attack. OpenPLC polls them as Modbus slave devices.
- **Relay drivers throughout.** Each RTU has a 2-channel HIGH-trigger relay board, so outputs stay off while a board boots or crashes.
- **Every float that guards a load drives a 12V relay coil, never the load itself.** The floats are rated 0.5A, the pump draws up to 1A and each valve draws 1.1A.
- **Level by float switches only (Greg, 5 Dec).** Four floats per tower: service light 15 mm, fill start 45 mm, fill stop 100 mm, high-high trip 115 mm (Water System v0.5 jar towers). No analog level sensor, so the HMI shows level in steps.
- **YF-S401 flow meter.** The pump is throttled to about 1.5 L/min, which is the low end of the YF-S201's range.
- **A 10A 12V supply instead of 5A.** Two supply valves stay open all the time, so the load is roughly double the single-tank design.

## Damage-review fixes (6 Dec 2026)

Greg asked to fix every Critical and High finding of the [hardware damage-risk review](https://claude.ai/artifact/RzteZV6xBWzDnBtrzJPq49), plus the simple Medium ones. This section wins wherever older text below disagrees. The ladder drawings in the Schematics section are already redrawn to match. The build adds about $14 (a second float 10-pack and zener diodes): about **$303** reusing the legacy Pi, **$363** with a new Pi.

- **Drip-tray floats in the K1 chain (C1).** One float in each valve-house drip tray and one at the low point where the sleeve leaves the back rail, each closed while dry, in series with E-stop, ZS-001 and LSLL-100. A leak drops K1 and stops the pump in AUTO and HAND with no software. Second float 10-pack, about $12.
- **Tank RTU boxes moved (C2).** Each box sits at least 20 cm sideways from every board penetration (tower bulkheads, float cable, valve-house drain, sleeve), on the front side of it, so water running toward the hinge when the board lifts moves away from the box. Every cable enters the box from below with a drip loop. A small sloped plastic drip shield under each penetration drains into the sleeve.
- **No automatic restart after a trip (H1).** The PLC latches "K1 chain dropped" and keeps the pump off in AUTO until RESET on the HMI or Hand-Off-Auto turned to OFF and back. HAND is hold-to-run (next item), so it cannot restart unattended either.
- **Hold-to-run HAND (H2).** HS-101 is an (ON)-OFF-ON DPDT toggle: HAND springs back to OFF, AUTO is maintained. HAND only fills while the presenter holds it, so the LSHH trip is never the unattended level control. The PLC's remote MANUAL fill now ends at the fill-stop float.
- **Valve coil heat (H4).** Buy a valve whose listing states 100 % duty (ED 100 %) and its wattage, ideally 6 W or less. The valve house is an open-bottom cover over the drip tray, with large side vents, printed in ASA, and the valve sits on 5 mm standoffs so no print touches the coil. At the first wet test, measure the coil and house after 30 minutes and stop if the print passes about 60 °C.
- **ESP32 input protection (H5).** Power each PC817 module's output side from 3.3 V, never 5 V. Every GPIO input that leaves its box gets a 1k series resistor and a 3.6 V zener (BZX55C3V6) to 0 V. The LSL-x02 divider is 33k/10k (2.8 V at 12 V, 3.1 V at 13.2 V). The YF-S401 always gets the 10k/20k divider. Set each buck to 5.0 V and measure it unloaded and under load before an ESP32 is connected.
- **RTU firmware written (H6).** `water/rtu/rtu_firmware/rtu_firmware.ino`: outputs LOW at boot, 2 s task watchdog, pump off or fill valve closed when the PLC watchdog is stale or Wi-Fi drops, outputs stay off until the PLC writes again. Not yet compiled; bench tests are in `water/rtu/README.md`.
- **K-FD in the common pump feed (H7).** The K-FD contact now sits right before the pump, after the AUTO and HAND legs join, so in AUTO and HAND the pump runs only while some fill valve has power. A welded CH1 contact or a hung RTU can no longer dead-head the pump.
- **Simple Medium fixes.** F4 and F5 are 5 A (a tank site draws up to about 3 A). D-FD is a 1N4007 everywhere. The relay board's DC+ goes to the 5 V buck with the trigger jumper on H (these boards have no JD-VCC). The pump-station shelf sits beside the reservoir, not over it, and the GFCI strip stays off the floor and out of the table edge's drip line.
- **Medium items still open.** M1: buy one valve and the pump first and measure fill and gravity flow before buying the rest (the 1.5 mm orifice may choke both). M2: a pump sump and an LSLL height set from the submergence bench test.

## Layout on the city board

The electronics sit in three places: a pump station box on a shelf above the reservoir, and an RTU box under the board below each tank. The valves sit on the surface in small valve houses beside each tower. All wiring between them runs under the board, so nothing electrical crosses the railroad on the surface. Positions come from Water System v0.3 and the 3D scan. The scan is accurate to about 2 cm and the track trace to about 3 cm.

| Item | Where (scan coordinates, cm) | Wiring there |
|---|---|---|
| T-100 reservoir and P-101 pump | Table beside the board's back-left corner, X -47 to -17, Z 40 to 80 | Pump leads, LSLL-100 float, LT-100 sensor on a bracket above the tub |
| Pump station box | Shelf beside the reservoir, not over it | RTU-100, 12V 10A supply, fuse block, K1, Hand-Off-Auto, Local/Remote, E-stop, beacon |
| T-200 Tank A (west half), printed water tower | Infield X 6 to 21, Z 13 to 29 | LT-201 under the roof, LSL-201 and LSHH-201 floats |
| T-300 Tank B (east half), printed water tower | Infield X 104 to 119, Z 13 to 29 | LT-301 under the roof, LSL-301 and LSHH-301 floats |
| Valve houses | On the board surface beside each tower, each in a lidded drip tray | XV-x01 fill valve, XV-x02 supply valve, needle valve |
| Tank RTU boxes | Screwed to the underside of the plywood at least 20 cm sideways from every penetration (tower, float cable, valve-house drain, sleeve), on its front side, cables entering from below | RTU-200 or RTU-300, Fa to Fc fuses, K-x01, PC817 module, light MOSFET |
| Service lights | LEDs inside each half's buildings | Fed from that half's RTU box |

![Water System v0.3 placement on the city scan: reservoir on the table, Tank A west and Tank B east inside the railroad loop](water-system-v0.3-placement.png)

- **Runs to the tank RTUs:** one 18 AWG pair for 12V and one network cable to each tank RTU box, clipped to the underside of the board and kept clear of the return sleeve. Tank A's run is about 0.5 m and Tank B's about 1.5 m. *(Guess, from the scan.)*
- **Voltage drop:** about 0.2V on the 1.5 m run at 2.5A, which the valves and relays tolerate.
- **Through the board:** sensor, float and valve leads pass down through their own hole beside each tower, separate from the return sleeve, with a drip loop before the RTU box. The board is about 3/4 in (19 mm) plywood with a grass-look coating, so drill each hole through the coating first, fit a rubber grommet, and seal around the leads with silicone so water on the surface can't follow them down. The tank stands, valve houses and RTU boxes fasten with ordinary wood screws into the plywood.
- **Height:** each tank stands about 25 cm above the board, against buildings of 4 to 13 cm, so the tanks read as the town's water towers.

The board is open underneath and hinged along its back edge, so the front lifts up at an angle. That suits the RTU boxes, because lifting the board exposes them for service. But everything mounted to the board moves with it, and every cable from the pump station crosses the hinge line.

- **Cross the hinge at the back-left corner, through a grommeted hole in the back frame rail just below the hinge.** The pump station sits there, so the feeds to the tank RTUs and the fill main cross close to the hinge, where lifting moves them least.
- **Service loop of about 20 cm** at the hinge for each cable bundle, with strain relief clamps on both the table side and the board side. Use stranded wire only, because solid wire cracks when flexed. The front lifts about 76 cm (2.5 ft), which tilts the board about 47 degrees. Keep the board-side clamp within 10 cm of the hinge: there, a full lift pulls about 8 cm of cable, well inside the loop.
- **A disconnect at the hinge (optional).** A lever-connector block or a 4-pin plug per tank site on the board side lets the board come off completely.
- **RTU boxes, valve houses and tank stands are screwed to the board** with every part fastened inside, because they tilt with it. Mounting the RTU boxes on the board, not on the platform floor, means only the pump station feeds cross the hinge. The valve houses' drip trays need lids or an absorbent pad, since an open tray would dump when the board lifts. The board is the hinged top of a framed platform about 7 in (18 cm) deep. Keep each RTU box under about 10 cm deep and never under the return sleeve. Lower the board slowly the first time to check that nothing hits.
- **A board-down switch** (ZS-001, a lever microswitch at the front edge, closed while the board is down) sits in series with the E-stop in the K1 chain. The pump cannot run while the board is up, so it can't spray water into tilted tanks.

## Power and hardware interlock wiring

Three hardware interlocks protect the system, and none of them goes through software. The pump runs only while relay K1 is held in, and K1 is held in only while the E-stop is released, the board is down, and the reservoir is above its low-low float. Each tank's fill valve opens only while its own relay K-201 or K-301 is held in by that tank's high-high float. A hacked controller, a crashed RTU or a cut wire can stop the pump or close a valve, but cannot overfill a tank or run the pump dry.

*(Interlock diagram widget: see the living doc.)*

RTU-100 can only add a second switch (relay CH1) in AUTO. It can never close K1. The board-down switch ZS-001 sits in series with the E-stop, so the drawing's E-stop box stands for both. Each tank site repeats the pattern: the tank's high-high float holds in K-201 or K-301, and that relay's contact feeds the RTU's fill-valve relay.

### Pump station circuits (RTU-100)

1. **Supply:** 12V 10A adapter, then fuse **F1 10A** at its output, then a 6-way blade fuse block. Everything after F1 is the "12V bus."
2. **Pump interlock (K1):** 12V bus, then the E-stop (NC contact), then the board-down switch ZS-001 (closed while the board is down), then LSLL-100 (closed while the float is wet), then K1 coil pin 86. Pin 85 goes to 0V. A 1N4007 sits across the coil, cathode on pin 86.
3. **Permissive bus:** fuse **F2 3A**, then K1 pin 30. K1 pin 87 (normally open) is the permissive bus.
4. **Hand-Off-Auto (pole A):** permissive bus to the toggle's common. AUTO goes to relay CH1 COM, and CH1 NO goes to pump +. HAND goes straight to pump +. Pump − goes to 0V, with a 1N4007 across the pump.
5. **Beacon:** fuse **F3 1A**, then relay CH2, then the beacon.
6. **Tank site feeds:** fuse **F4 5A** to Tank A's RTU box and **F5 5A** to Tank B's RTU box, each on an 18 AWG pair.
7. **RTU power:** fuse **F6 1A**, then a 12V-to-5V buck converter, then the ESP32's 5V pin and the relay board's JD-VCC.
8. **Feedback through a 4-channel PC817 module:** input 1 senses the wire after ZS-001 (E-stop released and board down). Input 2 senses the K1 coil (whole chain OK). Input 1 OK without chain OK means LSLL-100 has tripped. Input 3 senses pump + (pump running).

HAND bypasses RTU-100 but not K1, so the presenter can always run the pump locally and the dry-run float still protects it.

### Tank site circuits (RTU-200, and RTU-300 the same)

1. **Feed:** the 5A feed from the pump station lands on a terminal block in the tank RTU box. Inline fuses split it: **Fa 2A** fill valve, **Fb 2A** supply valve, **Fc 1A** lights and RTU.
2. **Fill interlock (K-201):** Fc side of the feed, then LSHH-201 (closed while dry, opens when wet), then the K-201 coil, then 0V, with a 1N4007 across the coil.
3. **Fill valve:** Fa, then K-201 pin 30. Pin 87 goes to relay CH1 COM, and CH1 NO goes to XV-201 +. XV-201 − goes to 0V, with a 1N4007 across the coil.
4. **Supply valve:** Fb, then relay CH2, then XV-202 +. XV-202 − goes to 0V, with a 1N4007 across the coil.
5. **Service lights:** Fc, then LSL-201 (closed while wet), then the LED string. The string's low side goes through a logic-level N-MOSFET to 0V. The gate is driven from XV-202 + through a 10k/4.7k divider, with a 100k pull-down. The lights are on only while the tank is above its emergency floor and the supply valve is powered.
6. **RTU power:** Fc, then a 12V-to-5V buck converter.
7. **Feedback through a 4-channel PC817 module:** input 1 senses XV-201 + (fill valve powered). Input 2 senses the K-201 coil (high-high float healthy). Input 3 senses XV-202 + (supply valve powered). Input 4 senses the LED side of LSL-201 (tank above its emergency floor).

### Why the float drives a relay instead of the pump

Cheap float switches are reed switches rated about 10W and 0.5A. The pump draws up to 1A plus a start-up surge, and each solenoid valve draws 1.1A, so a float switching either one directly would weld or burn its reed. An automotive relay coil draws about 0.15A, well inside the float's rating, and its contacts carry the load. The service-light LED strings are the exception: they go straight through LSL-x01, so each string must stay under 0.3A.

### Logic side at each RTU

- **Shared ground:** each ESP32 is powered from its site's 12V through a buck converter, so the 12V and logic sides share 0V at that site. 12V signals reach a GPIO only through a PC817.
- **Relay board:** DC+ to the buck's 5V, DC- to 0V, trigger jumper on H, so outputs stay off while the ESP32 boots or crashes. Check that a 3.3V signal on IN switches each relay before connecting an ESP32.
- **A02YYUW:** 3.3V power, UART2.
- **YF-S401 (RTU-100 only):** 5V power, with a 10k pull-up from the signal to 3.3V. Fit a 10k/20k divider between the sensor output and the pin in every case, because many of these sensors pull their output up to 5V themselves.
- **Switches:** Hand-Off-Auto pole B and the Local/Remote toggle switch a GPIO to 0V.
- **Pull-ups:** GPIO34 to 39 have no internal pull-ups, so each one used gets a 10k pull-up to 3.3V.

## Pin assignments

All three RTUs use the same ESP32 DevKitC (WROOM-32) pinout, so one firmware build covers them, with a setting for the site type. The pins avoid the boot-strapping pins 0, 2, 12 and 15. GPIO34 to 39 are input-only and have no internal pull-ups. The OpenPLC host (the Pi) uses no GPIO and talks to the RTUs over Modbus TCP only. Tags match Water System v0.3.

| Tag | Signal | Dir | RTU-100 pump station | RTU-200 / RTU-300 tank site | Wiring and logic |
|---|---|---|---|---|---|
| LT-100 / LT-x01 | A02YYUW level, UART2 | In | RX GPIO16, TX GPIO17 | RX GPIO16, TX GPIO17 | 3.3V power. TX to the sensor's RX selects its output mode |
| P-101 / XV-x01 | Relay CH1 | Out | GPIO25: pump run | GPIO25: fill valve open | HIGH = on |
| XA-100 / XV-x02 | Relay CH2 | Out | GPIO26: beacon | GPIO26: supply valve open | HIGH = on |
| FT-101 | YF-S401 pulses | In | GPIO27 (pulse counter) | spare | 10k pull-up to 3.3V |
| HS-101 | Hand-Off-Auto | In | GPIO32 HAND, GPIO33 AUTO | – | Internal pull-ups. LOW = selected. Both HIGH = OFF |
| LSL-x01 | Tank above emergency floor | In | – | GPIO32 | PC817 input 4, active LOW |
| ZSO-x01 | Fill valve powered | In | – | GPIO33 | PC817 input 1, active LOW |
| HS-102 | Local/Remote | In | GPIO34 | – | 10k pull-up. LOW = Local |
| ZSO-x02 | Supply valve powered | In | – | GPIO34 | PC817 input 3, active LOW, 10k pull-up |
| XS-101 | K1 chain healthy (E-stop and LSLL both OK) | In | GPIO35 | – | PC817 input 2, active LOW, 10k pull-up |
| LSHH-x01 | High-high float healthy (K-x01 held in) | In | – | GPIO35 | PC817 input 2, active LOW, 10k pull-up |
| YS-101 | Pump running | In | GPIO36 | – | PC817 input 3, active LOW, 10k pull-up |
| XS-102 | E-stop released and board down | In | GPIO39 | – | PC817 input 1, active LOW, 10k pull-up. OK here with the chain not OK means LSLL-100 tripped |
| Ethernet | W5500 module, if wired | – | SCK 18, MISO 19, MOSI 23, CS 5, INT 4, RST 14 | same | Only if the RTUs use wired Ethernet instead of Wi-Fi |

The relay boards are HIGH-trigger, so the ESP32's weak boot-time pin states leave every output off until the firmware starts. The software thread's I/O map should follow this table. GPIO35 and GPIO39 at the pump station now read the K1 chain and the E-stop, and the dry-run float state is derived from the two.

### OpenPLC slave device map

| RTU and address | Discrete inputs (%IX) | Coils (%QX) | Input registers (%IW) | Holding register write (%QW) |
|---|---|---|---|---|
| RTU-100 pump station, 172.16.3.51 | %IX100.0 HAND, .1 AUTO, .2 Local, .3 K1 chain OK, .4 pump running, .5 E-stop released and board down, .6 LSL-100 reservoir low (GPIO16), .7 FD fill demand (GPIO13) | %QX100.0 P-101 run, .1 XA-100 alarm lamp, .2 XA-101 horn (optional; no spare relay at RTU-100, so the HMI sounds the horn) | %IW100 FT-101 flow (mL/min), %IW101 RTU-100 heartbeat | %QW100 heartbeat |
| RTU-200 Tank A, 172.16.3.52 | %IX101.0 LSL-201 service-light float, .1 fill valve powered, .2 supply valve powered, .3 LSHH-201 healthy, .4 fill-start float LSL-202 (45 mm), .5 fill-stop float LSH-201 (100 mm), .6 to .7 spare | %QX101.0 XV-201 fill, .1 XV-202 supply | %IW110 RTU-200 heartbeat | %QW101 heartbeat |
| RTU-300 Tank B, 172.16.3.53 | %IX102.0 LSL-301, .1 fill valve powered, .2 supply valve powered, .3 LSHH-301 healthy, .4 fill-start float LSL-302, .5 fill-stop float LSH-301, .6 to .7 spare | %QX102.0 XV-301 fill, .1 XV-302 supply | %IW120 RTU-300 heartbeat | %QW102 heartbeat |

This table mirrors the final map in `water/plc/TAG_MAP.md` in the repo (controller thread, commit a6b6422). If the two ever differ, TAG_MAP.md wins.

| RTU and address | Discrete inputs (%IX) | Coils (%QX) | Input registers (%IW) | Holding register write (%QW) |
|---|---|---|---|---|
| RTU-100 pump station, 172.16.3.51 | %IX100.0 HAND, .1 AUTO, .2 Local, .3 K1 chain OK, .4 pump running, .5 E-stop released and board down, .6 to .7 spare | %QX100.0 P-101 run, .1 XA-100 beacon, .2 to .7 spare | %IW100 LT-100 level (mm), %IW101 FT-101 flow (mL/min) | %QW100 heartbeat |
| RTU-200 Tank A, 172.16.3.52 | %IX101.0 LSL-201, .1 fill valve powered, .2 supply valve powered, .3 LSHH-201 healthy, .4 to .7 spare | %QX101.0 XV-201 fill, .1 XV-202 supply, .2 to .7 spare | %IW102 LT-201 level (mm), %IW103 sensor status | %QW101 heartbeat |
| RTU-300 Tank B, 172.16.3.53 | %IX102.0 LSL-301, .1 fill valve powered, .2 supply valve powered, .3 LSHH-301 healthy, .4 to .7 spare | %QX102.0 XV-301 fill, .1 XV-302 supply, .2 to .7 spare | %IW104 LT-301 level (mm), %IW105 sensor status | %QW102 heartbeat |

The PLC program increments each heartbeat register every scan. Each RTU's firmware runs its comms-loss failsafe from Water System v0.3 when its heartbeat stops changing: pump off after 2 s at RTU-100, fill valve closed after 5 s at the tank sites. The active-LOW optocoupler inputs are inverted in firmware, so every discrete input reads 1 when its condition is true. The IP addresses follow the v0.3 network proposal, with the OpenPLC Pi at 172.16.3.50.

## Schematics and cable plan

Three drawings, regenerated 5 Dec 2026 for the budget build. The SVG and PNG files are in the team repo under `water/docs/drawings/` and in project files under `water-station/`. They take on two changes the tank thread proposed for scenarios 4 and 5: a HAND fill path that works with the network down, and a hardwired fill-demand signal. Lengths and box sizes are guesses until measured on the real board. Where earlier sections still mention the beacon, LT-100, the A02YYUW tank level sensors (LT-x01), 5A tank feed fuses or a fuse block, this section and the parts list win.

### Pump station ladder (RTU-100)

![RTU-100 pump station ladder schematic: K1 interlock chain, pump with AUTO and HAND paths and the K-FD dead-head guard, alarm lamp, tank feeds, fill-demand input and K-FD coil, logic power](drawings/pump-station-schematic.png)

- **HAND fill.** The HOA HAND throw feeds the pump through D-HAND (1N5408) and also drives a HAND conductor out to both tank sites. The diode stops AUTO from back-feeding that conductor. Because HAND sits after the K1 contact, the E-stop, the board-down switch and LSLL-100 still stop everything in HAND.
- **Fill demand (FD).** Each tank site sends 12V back on its feed cable whenever its fill valve has power. The two lines are diode-OR'd and land on PC817 IN4, read on GPIO13.
- **LT-100 dropped.** The reservoir ultrasonic sensor is replaced by LSL-100, a low float at 38 mm wired as a dry contact to GPIO16 with a 10k pull-up. UART2 is no longer needed at RTU-100, and GPIO17 is spare.
- **Beacon replaced** by XA-100, a 12V LED panel lamp on relay CH2 (GPIO26).
- **F4 and F5 are 5A.** A tank site draws up to about 3A (two valves at 1.1A, 0.3A of lights, relay coils and logic), so 3A fuses would run near their limit.
- **HAND dead-head guard (K-FD).** In HAND, the PLC cannot stop the pump. Without this guard, once both towers reach LSHH and both fill valves drop, the pump would push against closed valves with no bypass. The FD line now also drives a sixth relay, K-FD, whose contact sits in the common pump feed, right before the pump, after the AUTO and HAND legs join. So in AUTO and HAND the pump runs only while some fill valve actually has power (damage review H7). The HAND conductor to the tanks is taken before K-FD, so the valves can open first and pull K-FD in. D-FD at each tank is now a 1N4007, because it carries the K-FD coil current (about 0.15A). AUTO is unchanged: the PLC still runs the pump only after a fill valve is proven open.

### Tank site ladder (RTU-200, RTU-300 the same)

![RTU-200 tank site ladder schematic: LSHH relay, HAND relay, fill valve with relay and HAND paths, fill-demand output, supply valve, float-wired service lights, logic power, float-wired low-level lamp](drawings/tank-site-schematic.png)

- K-HAND-A (K-HAND-B at Tank B) is wired in parallel with relay CH1, after the K-201 contact. LSHH therefore still cuts the fill valve in HAND.
- The FD output is taken from the fill valve's supply node through D-FD, a 1N4007 (it carries the K-FD coil current). It is high only while that valve actually has power.
- The service lights still come on only while the tank is above its emergency floor and the supply valve has power. This is the hardware truth source the "screen lies" scenario relies on.
- Level is sensed by floats only. LSH-x01 (fill stop, 100 mm) goes to GPIO17 as a dry contact with a 10k pull-up. LSL-x02 (fill start, 45 mm) now switches 12V (rung 7). These are the pins the ultrasonic sensor's UART used. Hang the floats from the roof like the others.
- **Low-level lamp for the "screen lies" scenario (rung 7, Greg's pick on 5 Dec).** LSL-x02 is mounted to close when the water is below 45 mm. It feeds a 12V low-level lamp (XL-203, XL-303) straight from Fc, with no relay or RTU in the path. A bare LED takes a 1k resistor; a 12V panel pilot lamp or a small buzzer needs none. The RTU reads the same node through a 33k/10k divider on GPIO16 (2.8V when made at 12V, 3.1V at 13.2V), with a 3.6V zener to 0V. The divider replaces an optocoupler because all four PC817 channels are in use. Float load is about 15 mA for the LED, or up to about 30 mA with a buzzer, plus 0.3 mA for the divider. That is far under the float's 0.5A / 10W rating.
- **Float cable path (v0.5 jar towers).** All four floats screw down through the jar lid, so their leads leave through the top of the tower under the lift-off roof. Run them as one 8-core 24 AWG cable (four float pairs, about 0.7 m). It goes down a printed channel in one leg, or inside the 110 mm shell, to the floor plate. From there it passes through a grommeted, silicone-sealed hole in the plywood to the RTU box. Leave about 10 cm of slack under the roof so the lid can come off for service. Pick the leg on the side away from the audience.

### Interconnect plan and cable schedule

![Plan view of the board with reservoir, pump station, Tank A and Tank B, RTU boxes, valve houses, cable routes W-A and W-B through the back-rail grommet, and a cable schedule table](drawings/interconnect-plan.png)

| Enclosure | Outside size (guess) | Where |
|---|---|---|
| Pump station box (RTU-100, relays, fuses, HOA, L/R, E-stop on the lid) | 20 x 15 x 7.5 cm | Shelf above the reservoir, back-left, off the board |
| Tank RTU box (RTU-200, RTU-300) | 15 x 10 x 6 cm | Screwed to the plywood underside below each tower. This leaves about 10 cm clear in the roughly 16 cm cavity. Never under the return sleeve. |
| Valve house (fill and supply valve) | 10 x 8 x 7 cm lidded drip tray (Water System v0.4) | On the surface beside each tower, printed in PETG or ASA |

Feed cables W-A and W-B are 4-core 18 AWG: red +12V, black 0V, white HAND, green FD. At 2.5A over 2.6 m the drop is about 0.27V. Both cross the hinge through one grommet in the back rail, with a 20 cm service loop clamped within 10 cm of the hinge.

OpenPLC map changes: there are no level registers; the final addresses are in the OpenPLC slave device map table above and in water/plc/TAG_MAP.md. Fill demand is %IX100.7 and LSL-100 is %IX100.6.

## Parts list

This is the budget build. It comes to about **$289 if the legacy Water Pi (172.16.3.50 in the old docs) can be reused**, or about **$349 with a new Raspberry Pi 4 1GB kit**. The RTUs are on Wi-Fi; wired Ethernet adds $15. Prices marked "sourced" come from a vendor page checked on 5 Dec 2026. The rest are guesses from typical listings. Pi prices rose several times in 2025 and 2026, so the Pi line is the least certain. Nothing has been bought.

| # | Item | Qty | Est. cost | Price basis | Notes |
|---|---|---|---|---|---|
| 1 | ESP32 DevKitC (WROOM-32) | 3 | $24 | guess | One per RTU |
| 2 | 12V-to-5V buck converter, 1A or more | 3 | $8 | guess | Powers each ESP32 and relay board |
| 3 | 2-channel 5V relay board, optocoupled, HIGH trigger | 3 | $12 | guess | Pump and lamp, or fill and supply valve |
| 4 | 4-channel PC817 optocoupler input module | 3 | $15 | guess | RTU-100 IN4 is now fill demand |
| 5 | 12V 5-pin automotive relay, 5-pack | 1 | $8 | guess | All five used: K1, K-201, K-301, K-HAND-A, K-HAND-B. Plus one single relay with socket for K-FD, about $2 more |
| 6 | IRLZ44N logic-level MOSFET | 2 | $6 | guess | Service light switch at each tank |
| 7 | 12V brushless submersible pump | 1 | $12 | guess | Throttled to about 1.5 L/min |
| 8 | 12V NC zero-pressure solenoid valve | 4 | $44 | sourced, out of stock | Fill and supply valve per tank |
| 9 | Float switches, 10-pack | 1 | $12 | guess | All 10 used: LSLL-100 and LSL-100, plus four per tower (service light 15 mm, fill start 45 mm, fill stop 100 mm, LSHH 115 mm) |
| 10 | A02YYUW ultrasonic level sensor (dropped) | 2 | $0 | sourced ($15.90 each) | Greg chose float-only level on 5 Dec. Saves $31.80 |
| 11 | YF-S401 flow sensor | 1 | $8 | guess | Pump discharge |
| 12 | Reservoir tub, about 40 x 30 x 10 cm, with lid | 1 | $10 | guess |  |
| 13 | Tank liners (clear food container or acrylic tube) | 2 | $10 | guess | Wet vessel inside each printed tower |
| 14 | Tubing and fittings | 1 lot | $22 | guess | Trimmed from $30 |
| 15 | Towers, stands, pipe bridge, valve houses, RTU boxes |  | $0 | guess | 3D printed in PETG from filament on hand |
| 16 | Drip trays (small food containers) | 2 | $6 | guess | Under each valve house |
| 17 | 12V 10A power supply | 1 | $20 | guess | Worst case about 5A now |
| 18 | Inline blade fuse holders and fuses | 12 | $10 | guess | F1 to F6, plus Fa, Fb and Fc at each tank. Replaces the fuse block |
| 19 | HOA 3-position DPDT switch | 1 | $6 | guess |  |
| 20 | Local/Remote SPST switch | 1 | $3 | guess |  |
| 21 | E-stop, NC, twist release | 1 | $9 | guess |  |
| 22 | Diodes and resistors (1N4007, 1N5408, 1N4148, dividers, pull-ups) | 1 lot | $6 | guess |  |
| 23 | Wire: 4-core 18 AWG about 5 m, plus hookup wire | 1 lot | $20 | guess | See the cable schedule |
| 24 | XA-100 12V LED panel lamp | 1 | $3 | guess | Replaces the $10 beacon. Now 3 lamps (XA-100 plus the XL-203/303 low-level lamps), about $7 as two 2-packs |
| 25 | LEDs for service lights | 1 pack | $6 | guess | Keep each string under 0.3A |
| 26 | Lever microswitch ZS-001, closed while the board is down | 1 | $3 | guess | In the K1 chain |
| 27 | W5500 Ethernet module (optional) | 3 | $15 | guess | Only if the RTUs are wired |
| 28 | OpenPLC host | 1 | $0 or about $60 | guess | Reuse the legacy Water Pi, or a Pi 4 1GB with PSU and microSD |

| Build | Total |
|---|---|
| Items 1 to 26, legacy Water Pi reused, RTUs on Wi-Fi | about $289 |
| Same with a new Pi 4 1GB kit | about $349 |
| Plus wired Ethernet (item 27) | about $364 |

Cuts considered and not taken: one ESP32 instead of three saves about $16 but removes the three field devices the attack scenarios use. Manual supply valves save $22 but lose the "isolate a sector" scenario. Running OpenPLC on the HMI laptop saves the Pi but breaks the loss-of-supervision demo, because killing the HMI would also kill the controller.

### Amazon picks

These are candidate Amazon listings for each line above, found by search on 5 Dec 2026. Amazon blocks automated page reads, so I could not confirm price, stock or the spec sheet on any of them. The costs in the table above are still estimates. Check the "before buying" column on each listing. Nothing has been bought.

| # | Part | Amazon listing | Check before buying |
|---|---|---|---|
| 1 | ESP32 DevKitC, 3 | [AITRIP 3-pack ESP32-DevKitC, WROOM-32D](https://www.amazon.com/AITRIP-ESP32-DevKitC-Development-ESP32-WROOM-32D-Compatible/dp/B08HMJ1X6W) | 38-pin DevKitC layout, so the pin map holds |
| 2 | Buck 12V to 5V, 3 | [HiLetgo LM2596S 5-pack](https://www.amazon.com/clp/B00LTSC564) | Adjustable: set each to 5.0V before connecting an ESP32 |
| 3 | 2-channel relay board, 3 | [5-pack 2-channel 5V relay, optocoupled, high/low trigger](https://www.amazon.com/Isolated-Optocoupler-Trigger-Raspberry-5V-2Channel/dp/B0BLYPBKS4) | Has the high/low trigger jumper (needs HIGH) |
| 4 | PC817 4-channel input, 3 | [Alinan PC817 4-channel 4-pack](https://www.amazon.com/Alinan-Optocoupler-Isolation-Converter-Photoelectric/dp/B09ZH6D7CQ) | Input side rated 3.6 to 30V |
| 5 | Automotive relays, 5 | [Nilight 50003R 5-pin relay 5-pack with sockets](https://www.amazon.com/clp/B0748F1JK4) | Sockets with leads save crimping |
| 6 | IRLZ44N, 2 | [YINETTECH IRLZ44N 10-pack](https://www.amazon.com/YINETTECH-Transistors-29x10x4-5mm-Electronic-Controllable/dp/B0D3Q24JH6) | Must be IRL (logic level), not IRF |
| 7 | Pump | [12V 6W food-grade brushless submersible pump, 2 L/min](https://www.amazon.com/Submersible-Water-Pump-Grade-Brushless/dp/B07R39RSRZ) | About 2 L/min is close to the 1.5 L/min target with the fixed throttle; confirm current draw |
| 8 | Solenoid valves, 4 | [1/4 in direct-acting NC brass valve, "zero pressure start", 12V DC, EPDM](https://www.amazon.com/Solenoid-Normally-pressure-Orifice1-5mm-EPDM_DC12V/dp/B0D8XT47B2) | Most important check: it must open at 0 psi, because the towers give only a few cm of head. Also check continuous duty, coil watts, and NPT-to-barb adapters for 3/8 in tube |
| 9 | Float switches, 10 | [Float switch 10-pack, 12/24V](https://www.amazon.com/Float-switch-Sensing-Switch-Sensor/dp/B0DW8TT9LM) | Small body that fits a 130 mm tower, reversible NO/NC, contact rating at least 0.5A |
| 11 | YF-S401 flow sensor | [uxcell YF-S401, 1/4 in, 0.3 to 6 L/min](https://www.amazon.com/uxcell-Effect-Flowmeter-Counter-YF-S401/dp/B07WDCTY7D) | Barb fits the tube |
| 14 | Tubing | [Rollerflex food-grade clear vinyl, 1/4 in ID x 3/8 in OD, 50 ft](https://www.amazon.com/clp/B07D9DJZCX) | Matches the 3/8 in OD tube in Water System v0.4 |
| 17 | 12V 10A supply | [BINZET 12V 10A 120W adapter](https://www.amazon.com/BINZET-Adapter-Converter-Regulator-Flexible/dp/B00Z9X4GLW) | Add a 5.5 mm barrel jack pigtail |
| 18 | Inline fuse holders | [18 AWG inline ATC fuse holder 5-pack with 60 fuses](https://www.amazon.com/Inline-Holder-Automotive-Standard-Electric/dp/B0B4JW94TK) | The build needs 12 holders, so this means 3 packs. That probably costs more than the $10 line; a 6-way fuse block is the fallback |
| 19 | HOA switch | Not linked | Needs an (ON)-OFF-ON DPDT toggle: HAND momentary (springs back to OFF), AUTO maintained. Avoid ON-OFF-ON (HAND would stay on) and (ON)-OFF-(ON) (AUTO would spring back) |
| 21 | E-stop | [uxcell 22 mm mushroom E-stop, twist release, 1NO 1NC](https://www.amazon.com/Uxcell-Mushroom-Button-Emergency-Release/dp/B008ZY5OZO) | Wire the NC contact |
| 23 | 4-core feed cable | [West Penn 3244 18 AWG 4-conductor, 25 ft](https://www.amazon.com/clp/B001N4EZVC) | Shielded, which is more than needed; any stranded 18/4 works |
| 24 | XA-100 alarm lamp | [Alpinetech L22 22 mm 12V DC LED pilot light, 2-pack](https://www.amazon.com/Alpinetech-Pilot-Panel-Indicator-Light/dp/B00HU06PIY) | 12V DC version |
| 26 | ZS-001 board-down switch | [HiLetgo KW12-3 roller lever microswitch 10-pack](https://www.amazon.com/HiLetgo-KW12-3-Roller-Switch-Normally/dp/B07X142VGC) | Spares for the leak and lid switches |

Not linked: diodes and resistors (any assortment kit), LEDs, the tub, liners and drip trays (household items), the Pi, and the W5500 modules.

## Safety notes

- **Mains stays in the wall adapters.** Plug the 12V supply and the controller into a GFCI power strip. Nothing on the model or under the board runs above 12V DC.
- **Fuse at the source, then at each branch.** F1 10A sits right at the supply's output. F2 to F6 protect the pump, beacon, tank site feeds and RTU, and Fa to Fc protect each valve and the lights at each tank site.
- **Load budget.** Worst case, with both tanks filling during a fire-reserve call: pump about 1A *(guess)*, four valves 4.4A, three relay coils 0.45A, LEDs about 0.6A, beacon and logic about 0.5A. That totals about 7A, 70% of the 10A supply. Each tank site draws under 3A, inside its 5A fuse.
- **Wire sizes.** 18 AWG for the 12V bus, pump, tank site feeds and valve leads, 22 AWG for signals. Ferrules on stranded wire in screw terminals.
- **Flyback diodes** on the pump, all four valves and all three relay coils.
- **Valve coil heat.** The two supply valves stay energized for the whole demo at about 13W each. Buy valves whose listing states 100 % duty and the coil wattage (6 W or less is better). Make each valve house an open-bottom cover with large side vents, printed in ASA, with the valve on 5 mm standoffs so no print touches the coil (damage review H4). Print the valve houses in PETG or ASA rather than PLA, because PLA softens around 55 to 60 °C and a 13W coil in a closed house could get that warm (guess, check with a thermometer on the first long run).
- **Fail-safe defaults.** All valves are normally closed, relay boards are HIGH-trigger, and K1, K-201 and K-301 are normally open. Loss of power, a crashed RTU or a cut wire leaves the pump off and the fill valves shut.
- **Water under the board.** Each valve house sits in a lidded drip tray on the surface. Inside the platform, no RTU box or cable sits under the return sleeve. Float and sensor leads get a drip loop before entering a box. Before lifting the board, set Hand-Off-Auto to OFF. The board-down switch stops the pump anyway, and the tank draining steps are in Water System v0.3.
- **Test the interlocks before every demo.** In HAND, lift the LSLL-100 float out of the water: the pump must stop. Press the E-stop: the pump must stop. With a fill valve commanded open, lift that tank's LSHH float: the valve must close.
- **Demo network.** Modbus TCP has no authentication. Keep the RTUs and controller on the isolated demo network, never on venue Wi-Fi. If the RTUs use Wi-Fi, give them their own access point on the water VLAN.

## Guesses and open questions

Guesses in this version:

- Prices without a link are typical-listing guesses, not quotes. The only valve I found that meets the zero-pressure need is out of stock.
- The pump's current draw is unknown until a model is chosen.
- Cable run lengths come from the scan and assume the board is open underneath.
- The LSHH relays (K-201, K-301) are a change from Water System v0.3, which wires each LSHH float straight into its valve coil. The float's 0.5A rating is below the valve's 1.1A, so the relay is needed.

Questions for Greg:

- [ ] Which edge of the board faces the audience?
- [ ] Is there 30 x 40 cm free on the table beside the back-left corner for the reservoir, plus a shelf above it for the pump station box?
- [ ] Should the RTUs connect by Wi-Fi, or by wired Ethernet ($15 more) so the legacy VLAN 30 switch ports and the monitoring mirror port see their traffic?
- [ ] Should the high-high trips latch until someone presses a reset button, like a real safety system? The draft resets by itself when the level drops.
- [ ] Is the legacy Water Pi (172.16.3.50) still around and working? Reusing it as the OpenPLC host saves about $60.
- [ ] Is PETG or ASA filament on hand for the towers, valve houses and RTU boxes?

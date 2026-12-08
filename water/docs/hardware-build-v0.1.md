# Water station hardware build v0.1 (CLICK PLUS build)

Status: **overview for the team, 8 Dec 2026, against `main` `39b3186`. Nothing is bought or built.**
This collects in one place what has to be built, the cheaper and the better choice for each part
and what the difference buys, how every wire gets joined (including where soldering comes in), the
tools, and the build order. It summarises these docs, which win if they differ:

- `click-wiring-v0.1.md` (controller side) and `wiring-plan-v2.md` (field circuits)
- `water-system-v0.5.md` (hydraulics, towers, commissioning tests)
- `parts-list-v0.1.md` (PR #9, open): what each part must meet, checked sources and prices
- `v1-execution-risks-v0.1.md` (PR #7, open): the bench gates
- the audit in PR #6 (`city/docs/water-network-city-audit-v0.1.md`, open): items F1, R1, R2

Prices marked (7 Dec) come from PR #9. Prices marked (8 Dec) were read for this doc (sources at the
end). Everything else is an estimate (**GUESS**).

## In short

- **Seven assemblies plus network gear** that is mostly on hand. Only the CLICK kits and the
  Ethernet are close to plug and play. The rest is a hand-wired 12 V control panel, two small
  junction boxes, plumbing and 3D-printed parts.
- **No welding of any kind**, and no glued plumbing joints. **Little soldering**, and most of it is
  optional: with the swaps in [Joining the wires](#joining-the-wires), only the six lugs on the
  Hand-Off-Auto switch still need a soldering iron.
- **Skills:** stripping and crimping wire, landing it in screw terminals, drilling and sealing the
  jars, and metering every circuit. Roughly 300 terminations in all (a rough count from the
  circuit lists). The risk is a mistake, such as a float fitted upside down or a crossed conductor,
  more than a hard joint.
- **Cost:** about $306 with the cheapest picks (**GUESS**, from `click-wiring-v0.1.md`), about
  $365-455 with the mix recommended below, about $735 with every better pick. Spares and tools
  not on hand come on top (below).
- **Order:** bench-test the pump and valves first (M1), bench one CLICK kit, identify the switch,
  then buy the rest.

## What gets built

| Assembly | Where | What's in it |
|---|---|---|
| 1. Control panel (about 40 x 30 x 10 cm, **GUESS**) | Its own shelf beside the reservoir, never over it | The three CLICK kits (C2-01CPU, C2-08DR-6V, C0-08CDR, C0-08SIM) on DIN rail with their 24 V adapters; the 12 V 10 A supply and fuses F1-F7; relays K1 (the hardwired pump-safety chain), K-FD (the pump runs only while a fill valve has power) and KP-101 (pump); the Hand-Off-Auto switch HS-101, the E-stop and beacon XA-100 on the front; the PC817 for the flow sensor; the analog voltage dividers; terminal blocks. 24 V stays inside the panel: everything that leaves it toward the water is 12 V |
| 2. Reservoir and pump | Table, back-left corner | 40 x 30 x 10 cm clear tub (8.9 L); 12 V submersible pump P-101, ideally in a small sump (M2); throttle HV-101; flow sensor FT-101; floats LSL-100 and LSLL-100; return inlets through the lid with an air gap |
| 3. Two towers | West and east infields, screwed through the board | A 32 oz PET screw-lid jar; four floats on stems through the lid (LSHH 115, LSH 100, LSL-x02 45, LSL-x01 15 mm); fill inlet and screened vent through the lid; two bulkheads in the floor (outlet, and an overflow standpipe to 125 mm); a printed ASA shell, floor plate, braced legs and a retained cone roof |
| 4. Two valve houses | On the board beside each tower | Fill valve XV-x01, supply valve XV-x02 and demand needle valve HV-x03 on 5 mm standoffs over a drip tray with a leak float (TF-A, TF-B), under a vented ASA cover |
| 5. Two tower junction boxes | Under the board, about 22 cm in front of each tower, at least 20 cm from every penetration | Fuses Fa, Fb, Fc; four relays (K-x01 high-high trip, K-HAND-x, KV-x01 fill, KV-x02 supply); D-FD; the service-light switch; the low-level lamp XL-x03 circuit. No logic: the tower PLCs sit in the panel |
| 6. Piping | On and under the board | A visible fill main from the pump over a pipe bridge (at least 11 cm above the railhead) to both valve houses; returns and overflows hidden under the board in a 25 mm sleeve with a steady fall to the reservoir; leak float TF-S in a tray where the sleeve leaves the box |
| 7. Cabling and board work | Across the hinge | Per tower: W-A/W-B 18 AWG 4-core feed (12 V, 0 V, HAND, fill demand), W-KA/W-KB 22 AWG 2-core leak-float loop, W-CA/W-CB stranded Cat5e signal cable to its PLC, and an 8-core float cable. All cross the hinge at one grommet with service loops. Plus the board-down switch ZS-001, sealed holes, drip shields and a stay to hold the board up |

Also: **service-light LEDs** in each sector's buildings, wired through the tower's low float and
supply valve so software cannot fake them (how they share buildings with the lights Pi is open).

**Network gear, mostly on hand:** the legacy Ubiquiti switch (VLAN 30, one mirror session covering
the three PLC ports and the HMI port), EdgeRouter X #1 and #2, the HMI and monitoring host, the
vendor machine, and patch cords. See `network/docs/ip-plan-v0.1.md`.

**Totals:** 3 CLICK kits (donated), 11 relays, 13 float switches, 4 solenoid valves, 3 needle
valves, 1 pump, 1 flow sensor, 3 pilot lamps, about 13 blade fuses, 18 flyback diodes (1N4007),
about 18 m of tube, about 22 m of cable, 1 kg of ASA filament.

## Cheaper or better: the tradeoffs

The rule of thumb:

- Where the part's spec decides whether the station works at all (valves, pump, floats), **test
  the cheap part before trusting it.** A cheap pick that fails costs a rebuild and a re-time of
  every scenario.
- Where the part is a box, a block or a supply that already meets the spec, **the cheap pick is
  fine.**
- **Safety-chain parts** (E-stop, the K1 relay) are where a few dollars more buys a datasheet and
  a listing from an industrial supplier.

| Part | Cheaper | Better | Extra | What the better pick buys | Recommendation |
|---|---|---|---|---|---|
| Solenoid valves (4) | Amazon B0D8XT47B2, brass, 1.5 mm orifice, about $11 each (**GUESS**) | U.S. Solid 1/4 in nylon NC, 2.5 mm orifice, Cv 0.23, 5 W coil, $13.09 (7 Dec). Also: Tameson ST-DA, 3 mm, $40.14 (7 Dec, business buyers only); ASCO 8262H (industrial, price not read) | +$8 for four U.S. Solid (+$117 for Tameson) | PR #9 estimates the 1.5 mm valve passes only 0.2-0.3 L/min on fill and about 0.12 L/min on gravity drain: below the no-flow default and the demand setting, so the station may not work with it. The U.S. Solid states its coil power and has a bigger orifice. Its "energise under 8 hours" limit covers a demo | **U.S. Solid**, after the bench test. Buy the Amazon valve only as a comparison |
| Pump P-101 | Amazon B07R39RSRZ, 6 W brushless, 2 L/min, 24 h duty, no head figure, about $12 (**GUESS**) | ROTEK D01VP, 1.0 m maximum head, 0.37 A, food grade, $116.39 + $11.99 shipping from Germany (7 Dec) | +$116 | A published head figure: on paper about 1.5 L/min at 0.4 m lift (**GUESS**) | **Bench the Amazon pump first**, with a spare. Buy the ROTEK only if the cheap pump cannot hold about 0.5 L/min at 0.4 m lift or loses prime in 35 mm of water. Fallback: an external self-priming diaphragm pump |
| Float switches (13) | Amazon B0DW8TT9LM 10-pack x 2, about $24 (**GUESS**). Ratings meet the spec; contact resistance listed as "100 OHM"; size, thread and reversibility not listed | Littelfuse 59630 (datasheet): M8 thread, 23.7 mm float, 0.2 ohm, NO and NC ordered separately, $8.69 each (7 Dec) | +$89 | Known dimensions, so the 95 mm lid template can be drawn before buying; known contact resistance; the switching sense is fixed when ordered, which removes the "float fitted upside down" risk | **Buy one Amazon pack in stage 1** and check: contact resistance in milliohms (100 ohm in series would starve a relay coil), body size on the lid template, and whether the float flips. If any check fails, order the 59630 by sense (6 NO, 7 NC, plus spares; codes in PR #9) |
| Relays (11) | Nilight 50003R automotive relays with pigtail sockets, 5-pack x 3, about $27 (**GUESS**) | AutomationDirect 781-1C-12D ice-cube relay (12 V DC coil, SPDT 15 A, LED, push-to-test), $6.00, in a 781-1C-SKT DIN-rail socket, $5.00 (8 Dec): $121 for 11 | +$94 | Screw-terminal sockets on DIN rail instead of splicing pigtail leads; a status LED on every relay, which speeds up fault-finding in commissioning and on demo day; push-to-test; a relay swaps without tools. Still needs its 1N4007 (neither page mentions a diode): land it in the socket's coil terminals. Needs a short DIN rail and a bigger junction box at each tower (about 20 x 12 x 8 cm, **GUESS**). Check the coil current on the spec sheet: the parts list asks for 0.2 A or less, because floats drive some coils | **DIN relays at least in the panel** (K1, K-FD, KP-101: $33, about +$24 overall because one fewer automotive pack is needed). At the towers, DIN if the junction box can grow, otherwise automotive |
| 12 V supply | BINZET 12 V 10 A adapter, UL listed, about $20 (**GUESS**) | Mean Well GST160A12-R7B, 11.5 A, UL 62368-1, IEC inlet, $52.40 (7 Dec) + C13 cord about $5 | +$37 | A datasheet from a known maker and 11.5 A instead of 10 A. Its 4-pin DIN output plug must be cut or matched with a jack | **Either.** The BINZET meets the spec (worst case 74 % of it) |
| E-stop | uxcell 22 mm mushroom, 1NO 1NC, about $9 (**GUESS**) | AutomationDirect GCX1131, 40 mm mushroom, 1 NC, IP65, UL recognised, $17.50 (7 Dec, backordered to 10 Dec) | +$8.50 | A UL-recognised contact in the K1 safety chain, from an industrial supplier | **GCX1131**: it is a safety device and the difference is small |
| Fuse block F2-F7 | Generic 6-way ATC/ATO block with cover, about $15 (**GUESS**) | Blue Sea 5025, 30 A per circuit, 32 V DC, cover, $52.36 (7 Dec, unclear whether per block) | up to +$37 | Build quality. No function the generic block lacks at these currents | **Generic** |
| Hand-Off-Auto HS-101 | No in-stock part confirmed. The wiring plan guessed $6; the C&K 7207SYZQE is $18.51 and out of stock (7 Dec) | Any in-stock C&K 7207 with Z (solder lug) terminals and Q or G contacts. Or a 22 mm industrial selector with one spring-return side (Rockwell 800F, much more) | about $0-15 | The 22 mm selector looks like a real plant panel; functionally a toggle is fine | **An in-stock C&K 7207 variant.** Get the action right: (ON)-OFF-ON, HAND momentary, AUTO maintained (details in PR #9) |
| Flow sensor FT-101 | uxcell YF-S401 (Amazon), about $8 (**GUESS**); supply voltage not readable on the listing | DFRobot SEN0216, a YF-S401 with a spec page: 5-12 V, 5,880 pulses per litre, 15 mA (price not read) | small (**GUESS**) | Confirmed 12 V supply and the pulse count that matches the PLC's FT101_K default | **DFRobot** if the price is close |
| Service-light switch (2) | IRLZ44N MOSFETs, Amazon 10-pack: counterfeit IRF parts are often not logic level and stay half on at a 3.8 V gate | Genuine Infineon IRLZ44NPBF (DigiKey, Mouser) or Adafruit IRLB8721, $2.25 (7 Dec). **Or no MOSFET:** a 12 V relay with its coil across the supply valve, switching the LED string after LSL-x01 | about $0-6; a relay +$11 (DIN) or a spare from the automotive packs | A genuine part switches fully on. The relay keeps the same logic (lights on only while the supply valve is powered and the tower is above its low float) and removes the only soldered circuit board | **The relay**, if the `wiring-plan-v2.md` owner agrees; otherwise a genuine MOSFET |
| Board-down switch ZS-001 | HiLetgo KW12-3 10-pack (Amazon) or Adafruit 819, $1.95 (7 Dec): small tabs, usually soldered | A full-size roller-lever microswitch with 0.187 in quick-connect tabs, about $5-10 (**GUESS**) | about +$5 | Crimp-on connectors instead of solder, and a sturdier body for a switch that is knocked every time the board lifts | **Full-size** |
| Supply valves XV-202, XV-302 | Normally closed, the same valve as the fill valves (current plan): one spare covers all four | Normally open (for example Tameson ST-DB, brass, price not read) | more, not read | Realism: a real distribution valve stays as it is when power fails | **Normally closed.** NO valves would also need the PLC's supply outputs inverted and the service-light circuit changed, because "valve powered" would then mean closed |
| Tower bulkheads (4) | U.S. Plastic push-to-connect bulkheads, about $5 each (1/4 in size $4.79, 7 Dec; the 3/8 and 1/2 in sizes were not priced) | U.S. Plastic PVC tank adapters, $35.72 each (7 Dec) | about +$120 | A heavier fitting | **Push-to-connect.** Check whether the vinyl tube needs a support insert |
| Needle valves (3) | A plastic needle valve with 1/4 in barbs on both ends (not yet found) | McMaster-Carr 2359K22 brass laboratory needle valve (price not shown) plus a 3/8 in NPT to barb adapter | not known | Fine, repeatable demand settings: the presenter turns these in scenario 1 | **Open.** Decide after the bench test shows how fine the adjustment must be |

**No real choice:** pilot lamps (12 V DC 22 mm LED lamps; AutomationDirect's GCX lamps come only in
24 V and 120 V), the jars (Cary Company 30WP33, $1.14 each, 7 Dec, is already cheap and fits), and
the filament (ASA: PLA and PETG soften near an energised coil). If no one has an enclosed,
ventilated printer, a print service is the alternative.

### Three ways to buy

| Plan | What it is | About |
|---|---|---|
| Cheapest | The original `wiring-plan-v2.md` picks | $306 (**GUESS**) |
| Recommended | U.S. Solid valves (+$8), GCX1131 E-stop (+$8.50), full-size board switch (+$5), crimp splice kit (+$15); the cheap pump, floats, supply and fuse block until the bench says otherwise. DIN relays in the panel (+$24), and two automotive 5-packs for the eight tower relays and the two service-light relays | $365 |
| Recommended, DIN everywhere | As above, with DIN relays at the towers too (+$94 instead of +$18) and DIN relays for the service lights (+$19) | $455 |
| Every better pick | Every "better" column above that has a price, except the PVC bulkheads, plus the crimp splice kit | $735 |

On top of any plan:

- **Spares:** one valve ($13), one pump ($12), two floats, and spare fuses.
- **Items not in the earlier estimate:** a GFCI strip ($20, PR #9).
- **Tools, if not on hand:** see [Tools](#tools), about $20-85.

Every total rests on the $306 baseline, itself a **GUESS**. Buying stage 1 turns most of the
GUESS prices into real ones.

## Joining the wires

None of the design docs say how each joint is made. This table sets a default. The rules:

- Everything lands on screw terminals.
- Stranded wire gets a ferrule.
- Every joint near water is sealed.
- A flyback diode goes at a terminal block, not on the device.

| Part | Comes with (check on arrival) | How to join it | Solder? |
|---|---|---|---|
| CLICK CPU and modules | Screw terminals | Ferrules | No |
| 24 V adapters (kit) and the 12 V supply | A DC plug (Mean Well: 4-pin DIN) | Cut the plug and land the leads on terminal blocks, or use a plug-to-screw-terminal adapter | No |
| Fuse block | Screw or tab terminals | Ring or fork terminals, or ferrules | No |
| Inline fuse holders (F1, Fa, Fb, Fc) | Wire leads | Crimp butt splices, or land them on terminal blocks | No |
| Automotive relays | Pigtail sockets with leads | Butt splices or terminal blocks. Land the coil diode with the coil leads in a terminal block | Optional (the diode can be soldered across the leads instead) |
| DIN relays | Screw-terminal sockets | Ferrules; diode legs in the coil terminals | No |
| E-stop, pilot lamps | Screw terminals | Ferrules or fork terminals | No |
| Hand-Off-Auto (C&K 7207, "Z" = solder lugs) | Solder lugs | Solder six short pigtails on the bench, heat-shrink them, land the pigtails on terminals | **Yes, 6 joints** |
| Floats (13) | Wire leads (Littelfuse: 300 mm, 24 AWG) | A sealed splice to the float cable: adhesive-lined heat-shrink crimp butt splices, or solder plus adhesive heat shrink | Optional |
| Solenoid valves, pump | Wire leads or spade tabs | Insulated spade terminals or butt splices; the diode at the junction box or panel terminal block | No |
| Flow sensor | 3-wire lead with a small plug | Cut the plug, ferrule the wires | No |
| PC817 module | Screw terminals on the input side; the output side may be a pin header | Header jumper wires, or screw terminals if the board has them | No |
| Board-down switch | Mini switch: small solder tabs. Full-size: 0.187 in quick-connect tabs | Quick-connect crimp on the full-size switch | Only with the mini switch |
| Voltage dividers (5), XL-x03 resistor | Loose resistors | Resistor legs in DIN terminal blocks | No |
| Service-light switch (2) | MOSFET and three resistors, or a relay | MOSFET: a small perfboard circuit. Relay: screw terminals | MOSFET only |
| Service-light LEDs | Depends on the lights-Pi decision | Prewired 12 V LEDs, or 12 V LED strip with clip-on connectors | Only with bare LEDs or bare strip |
| Cat5e W-CA, W-CB (stranded patch cords, cut) | 24 AWG conductors | 0.25 mm² ferrules into terminal blocks | No |
| 18/4 and 22/2 cable, hookup wire | Stranded | Ferrules | No |

**Soldering, in total.** With the parts as listed today: the Hand-Off-Auto lugs, the two MOSFET
boards, the mini board-down switch, and possibly diodes, float splices and building LEDs. With the
swaps recommended above (a relay for the service lights, a full-size board switch, diodes in
terminals, crimp splices, prewired LEDs): only the Hand-Off-Auto switch's six lugs.

### Tools

| Tool | For | On hand |
|---|---|---|
| Wire strippers, 10-24 AWG | Everything | Not recorded |
| Ferrule crimper, square or hex, covering 0.25 mm² (Cat5e conductors) to 18 AWG | Stranded wire in screw terminals | **No** (PR #9, about $20) |
| Ratcheting crimper for insulated terminals and butt splices | Spades, splices | Not recorded (about $25, **GUESS**) |
| Heat gun | Heat-shrink splices | Not recorded (about $20, **GUESS**) |
| Multimeter with continuity beep | Float sense, every circuit before power-up | Not recorded; essential |
| Soldering iron, solder, heat shrink | The Hand-Off-Auto lugs | Not recorded |
| Step drill and clamps | Bulkhead and float-stem holes in the jars | Not recorded |
| Enclosed, ventilated 3D printer for ASA | Towers, roofs, valve houses, junction boxes | Not confirmed by anyone (open item) |

## Build order

From PR #7 and PR #9. Each gate decides what the next step buys.

1. **Wet bench gate (M1).** Buy only stage 1:
   - the pump and two U.S. Solid valves
   - 1 m of tube, one needle valve and the thread adapters
   - the flow sensor and the 12 V supply
   - fuses F1 and F2 with holders, two relays with sockets, a few 1N4007 diodes
   - the PC817 module and 10k resistors

   Then measure:
   - the pumped fill rate at 0.4 m of lift
   - the gravity drain rate through a valve
   - the valve coil and cover temperature after 30 minutes
   - whether the pump stays primed in 35 mm of water (M2)

   Every later part choice and every scenario timing depends on these numbers.
2. **CLICK bench gate.** Set up one donated kit and:
   - load `plc100` and check it fits the CPU's memory
   - enable the Modbus TCP server
   - check X101-X104 at 12 V and the analog inputs through the dividers
   - settle how FT-101 pulses are counted (R2)
   - pull one tower PLC's cable and check the other tower keeps working (R1)
3. **Network gear gate.** Identify the Ubiquiti switch. It needs at least 8 ports, VLANs and a
   mirror session that covers several ports.
4. **Stage 2 purchase and printing.** Buy the rest with the valve and pump models the bench
   proved. Print the ASA parts. Leak-test each jar full on a paper towel for 24 hours.
5. **Dry milestone, no water.** Wire the panel and check that:
   - all three PLCs answer over Modbus
   - the HMI runs
   - the attack scripts run
   - Zeek and Suricata see real mirrored traffic
6. **Wet commissioning.** Run the 12 tests in `water-system-v0.5.md`: slope, leaks, overflow
   capacity, the high-high trip, the dry-run and leak trips, HAND springing back, valve heat, the
   board lift and calibration.
7. **Demo readiness.**
   - Record the measured settings with `baseline.py save` (PR #10).
   - Re-time the scenarios.
   - Run one full 20-minute rehearsal with water.

## Settle before wiring

- **One output common per module (audit F1).** The C2-08DR-6V has four relay outputs on one
  common, rated 1 A per point (AutomationDirect spec sheet). Feeding Y001 from F7 and Y002 from F3,
  as `click-wiring-v0.1.md` draws it, cannot work. Feed each PLC's output common from one fuse
  sized for all its loads.
- **Flow-sensor counting (audit R2).** At about 80 pulses a second, counting in ladder will likely
  miss pulses and stop the pump on a false "no flow". Plan on the high-speed counter, which may
  also make the PC817 unnecessary.
- **Fill flow is probably lower than designed.** The valve estimate in PR #9 gives 0.5-0.6 L/min,
  not 0.8. That stretches every scenario timing and lowers the safe demand step in scenario 1
  (`../plc/TAG_MAP.md`, alarm bit 6).
- **Valve size.** The 1.5 mm valve in `wiring-plan-v2.md` is probably too small for gravity drain
  (see the tradeoffs).
- **Hand-Off-Auto.** The C&K 7207SYZQE is out of stock; PR #9 lists substitutes.
- **Schematics.** `drawings/pump-station-schematic` and `drawings/tank-site-schematic` still show
  the ESP32 relay boards. Redraw them for the CLICK build before cutting wire.
- **Older sections of `water-system-v0.5.md`.** Its "Flow path", "Pump, flow and timing",
  "Instruments and I/O by site" and "Parts change" sections still mention ultrasonic level sensors,
  a pump bypass, ESP32 pins and 1.5 L/min, all dropped since. Build from the parts list,
  `click-wiring-v0.1.md` and `../plc/TAG_MAP.md`. The fix belongs in the living doc.

## Decisions still open

- **Service lights:** share buildings with the lights Pi, use separate LEDs, or have the Pi
  follow a "sector supplied" signal.
- **Floats:** cheap Amazon packs, or Littelfuse 59630 (see the tradeoffs).
- **Relays:** DIN in the panel only, or everywhere.
- **Service-light switch:** a relay or a MOSFET.
- **Supply valves:** normally closed (current plan) or normally open.
- **Host:** a presenter laptop with two network ports, or the Proxmox host.
- **Measurements still needed:**
  - the space under the board
  - the tallest train car, for the pipe bridge
  - the bought jar, to rescale the float heights

## Sources (read 8 Dec 2026)

- AutomationDirect 781-1C-12D relay: https://www.automationdirect.com/pn/781-1C-12D ($6.00, 233 in stock)
- AutomationDirect 781-1C-SKT socket: https://www.automationdirect.com/pn/781-1C-SKT ($5.00, 35 mm DIN rail or panel mount)
- AutomationDirect C2-08DR-6V spec sheet: https://cdn.automationdirect.com/static/archive/specs/c208dr6v-2024-10-08--12-38-13.pdf
  (4 relay outputs, form A, one common for all four, 1 A per point; read from a search summary of
  the sheet, so open the current sheet before relying on it)
- Every price marked (7 Dec): the Sources section of `parts-list-v0.1.md` (PR #9)

<!-- Markdown copy of the living doc https://claude.ai/artifact/6jyzf9PagHUtuUWWeVxS4s as of 2026-12-06. The doc is the source of truth. -->

# Water System v0.5: Main Reservoir and Sector Tanks

2026-12-05 · Draft for Greg's review. Anything marked **GUESS** needs a measurement or a decision.

## Damage-review fixes (6 Dec 2026)

Greg asked to fix every Critical and High finding of the [hardware damage-risk review](https://claude.ai/artifact/RzteZV6xBWzDnBtrzJPq49), plus the simple Medium ones. This section overrides the v0.5 and older text below where they disagree. Wiring changes are in the wiring plan; control changes are in `water/plc/` (TAG_MAP.md lists them).

- **Leaks stop the pump (C1).** A tower filling with no float change for `FILL_TIMEOUT_S` (default 120 s), delivered flow that never reaches the jar (1.5 x the biggest band, net of demand), or LSL-100 dry for 3 s each trip the pump until RESET or Hand-Off-Auto to OFF. In hardware, a float in each valve-house drip tray and one at the sleeve exit sit in the K1 chain. In the simulator, a fill tube pulled off at the valve house now spills about 0.7 L, down from 4.8 L, and the pump does not restart.
- **Electronics away from the towers (C2).** Tank RTU boxes move at least 20 cm sideways from every board penetration (see the wiring plan). Drill each jar with a step drill at low speed, clamp each bulkhead between printed flat backing rings inside and out, and leak-test each jar full on a paper towel for 24 hours before it goes on the board, and again after any fitting change.
- **Overflow sized for the pump (H3).** The overflow standpipe uses a 3/8 in (or larger) bulkhead with an 8 to 10 mm bore, on its own 1/2 in OD tube with continuous fall to the reservoir, not shared with the outlet's 1/4 in fitting size. Prove it at commissioning with HV-101 fully open and LSHH jumpered, with the tower on a tray on the table, never on the board, and tag the jumper. The simulator now limits the overflow to 1.5 L/min and counts anything above the 140 mm lid as spilled.
- **HAND and MANUAL stop at the fill-stop float (H2).** HAND is hold-to-run (the switch springs back to OFF). Remote MANUAL ends at LSH-x01 and needs a fresh command.
- **Valve houses (H4).** An open-bottom ASA cover over the drip tray with large side vents; the valve on 5 mm standoffs so no print touches the coil.
- **Lifting the board (M3).** Retain each cone roof and valve-house lid with a bayonet or two screws plus a short tether, because at 47 degrees a lift-off roof slides off. The HMI shows "SAFE TO LIFT" (PLC status HR 26) only with the pump stopped, both fill valves shut and both towers below their low float.
- **Float layout (M4).** Print a 1:1 lid template and check at least 5 mm clearance around each float's full travel, the standpipe and the inlet before drilling. Stiffen float stems with threaded rod in printed sleeves, aim the inlet at the wall away from the floats, and meter every float's sense (closed when wet or dry) before fitting it. An upside-down LSLL would run the pump only when dry.
- **Pump station shelf (M7).** Beside the reservoir, not over it.
- **Still open.** M1: buy one valve and the pump first and measure fill and gravity flow on the bench (the 1.5 mm orifice may choke both; drain-before-lift may take over 10 minutes). M2: put the pump in a small sump below the tub floor and set LSLL 10 mm above the level where the pump first draws air, from the bench test.

## v0.5 update: towers built around a screw-lid jar

Greg asked whether the towers could be built around a plastic water bottle. He then picked the easier option: a wide-mouth, screw-lid clear plastic jar (2026-12-06). This section overrides the tower details in v0.4 below. Everything else in v0.4 stands: placement, piping, valve houses, float-only level and budget cuts.

- **Vessel:** a clear plastic wide-mouth jar with a screw lid, about 95 mm inside diameter x 140 mm inside height (about 0.9 L). Sizes are a GUESS: measure the jar you buy, then rescale the float heights and tell the controller (it keeps heights and volume as settings). PET or PP both work. Avoid glass.
- **No cutting.** Floats screw down through four ~10 mm holes in the lid on stems of different lengths. Unscrewing the lid lifts all four out together for service. The fill inlet goes through the centre of the lid and ends at 132 mm, an air gap above the overflow. The lid also gets a small screened vent.
- **Bottom fittings:** the jar's flat bottom takes two bulkheads with gaskets, about 55 mm apart: a 1/4 in for the outlet and a 3/8 in (8 to 10 mm bore) for the overflow (damage review H3). One is the outlet, flush with the floor. The other carries the overflow standpipe, which rises to 125 mm. Both drop straight through the floor plate into the board.
- **Float heights** (mm above the jar's inner floor): LSHH-x01 hard trip 115, LSH-x01 fill stop 100, LSL-x02 fill start 45, LSL-x01 service lights and low-low 15, overflow standpipe top 125. Fill band 45 to 100 = about 390 mL. Fire reserve band 15 to 45. Inside area about 71 cm², so 7.1 mL per mm.
- **Printed parts:** PETG shell ID 102 / OD 110 with a sight slot, a floor plate (5 mm) with two holes, four 12 x 12 mm legs 80 mm tall, X-braced and strapped. The cone roof is 125 mm across x 38 mm tall with a vent cap. It lifts off to reach the lid and float wiring. The 8-core float cable leaves through a notch in the lid/roof seat with about 10 cm of slack, then runs down a 6 mm channel printed in the rear leg (away from the audience), through a sealed grommet in the plywood to the RTU box. The tower is about 281 mm overall above the board, with a 125 mm footprint, smaller than v0.4. Tower centres are unchanged.
- **Flows:** set the HV-101 fixed throttle to about 0.8 L/min. The level then rises about 1.9 mm/s, so the gap between fill stop and hard trip (15 mm) is about 8 s, and a full fill takes about 30 s. Set HV-x03 for about 0.15 L/min demand, which drains the fill band in about 2.6 min.
- **Reservoir:** charge unchanged at 8.9 L. With both towers full, the reservoir now sits around 59 mm, which leaves more margin above LSL-100 (38) than v0.4 did.
- **Cost:** jars are about $2-4 each, replacing the acrylic tube or liner and the sealed bottom it needed.
- **Considered and not chosen:** building around an 8 oz or 16.9 oz water bottle (base cut off, inverted, both fittings through the 28 mm cap, four floats through a 5-6 cm opening, very slow flows). 

![Jar tower](drawings/water-v0.5-tower-jar.png)

![P&ID v0.5](drawings/water-v0.5-pid.png)

![Placement and elevation v0.5](drawings/water-v0.5-placement-elevation.png)

## v0.4 update: budget, drawings and dimensions

Greg asked to be more budget-conscious, keep the two water towers, and refine the plan with schematics, diagrams, mockups and dimensions. Where this section differs from the v0.3 sections below, this section wins. The electrical schematic, parts list and cost live only in the wiring plan.

### What changed from v0.3

- **Round towers, one printable design for both.** Clear liner 130 mm ID x 170 mm inside a printed PETG shell, OD 146 mm. Cone roof 160 mm across x 45 mm tall, 20 mm screened vent cap. Four 14 x 14 mm legs, 80 mm tall, X-braced and strapped. About 311 mm overall above the board. 100% = 119 mm = 1.58 L.
- **Tower setpoints** (mm above liner floor), floats only (Greg's choice, no ultrasonic): LSHH-x01 hard trip 119, LSH-x01 fill stop 103, LSL-x02 fill start 60, LSL-x01 service lights 17; overflow lip 130. Derived alarms: HIGH = LSHH made, or LSH still made 20 s after the fill valve closed while that sector's supply is open (as built in water/plc/); LOW = LSL-x02 clear > 90 s while calling for fill (normal 60 -> 103 fill ~25 s); LOW-LOW = LSL-x01 clear. Fire reserve = 17-60 mm band. Roof carries only the float hanger rod and inlet.
- **Reservoir LT-100 dropped (budget).** Floats only: LSL-100 alarm 38 mm, LSLL-100 trip 32 mm hard-wired in the K1 chain. HMI shows OK / LOW / LOW-LOW.
- **Pump bypass dropped (budget).** HV-101 is a fixed throttle. P-101 starts only after a fill valve is proven open and stops if FT-101 shows no flow within 2 s.
- **Fill main:** tee at the pump stand, then one unbroken 3/8 in OD tube to each valve house; no joints over the board outside valve houses.
- **Tubing:** 3/8 in OD fill and returns, 1/4 in push-fit only at valves, 1/2 in OD overflows.
- **Return sleeve:** 25 mm, graded hangers, >= 3 % fall (Tower B: 17.2 -> 11 cm over ~125 cm = 4.8 %), exits a 30 mm hole in the back rail near the hinge; inlet at 9 cm with air gap above 7.4 cm max water.
- **Heights above table:** board top 19.7 cm, tower floor 27.7 cm, tower top ~50.8 cm, pipe bridge underside >= 31.6 cm.
- **Board stay:** stay rod or gas strut holds the lifted board.
- **Valve houses:** 100 x 80 x 70 mm lidded drip trays in PETG/ASA beside each tower, drained into the sleeve.

### Drawings

![P&ID](drawings/water-v0.4-pid.png)

![Tower and valve house dimensions](drawings/water-v0.4-tower.png)

![Placement plan and elevation](drawings/water-v0.4-placement-elevation.png)

Sources: `drawings/*.py` (matplotlib; run from the drawings folder to regenerate).

## Summary

One main reservoir beside the board feeds two elevated sector tanks inside the city, one in the west half and one in the east half. Each tank stores water for its half of town. A single 12 V pump sends water up a visible fill main that crosses the railroad on a small pipe bridge, then splits to the two tanks. Each tank drains by gravity through its sector's demand valve back to the reservoir, so the loop stays closed. The return lines run under the board because a gravity line cannot climb over the track.

Main design points:

- **Tanks in the two halves of the city:** each tank stands in an open infield area (about 17 × 18 cm) between the buildings and the railroad curve.
- **Tanks of 1.6 L (12 × 12 cm), on 8 cm stands:** these fit the infield spots. A low, wide reservoir is needed so the under-board returns can fall to it, and with that reservoir larger tanks would leave too little water over the pump.
- **Main reservoir:** a low, wide 40 × 30 × 10 cm clear tub holding 8.9 L. Its water must stay below the under-board return lines, and it has to hold every litre in the loop.
- **Pumped lines over the track, gravity lines under it:** this matches real practice. Pressure mains can go over obstacles, while gravity lines need a continuous fall.
- **Honest service lights:** each sector's building lights are wired through that tank's low float and its supply valve, not through software, so a spoofed display can't hide an outage.
- **Legacy notes:** the previous Cyber City used two tanks with a pump each and a Pi at 172.16.3.50 on water VLAN 30, with pumps that appear to be switched at wall voltage. This design keeps everything near water at 12 V.

## Layout and placement

Placement image: `water/docs/water-system-v0.3-placement.png` in the repo (also in the project files).

| Item | Where (scan coordinates) | Footprint | Height | Notes |
|---|---|---|---|---|
| T-100 main reservoir + P-101 pump | Table beside the back-left corner, X −47 to −17, Z 40 to 80 | 30 × 40 cm | 10 cm tub | **GUESS:** this table space is free |
| RTU-100 + 12 V supply | Shelf above the reservoir, out of any drip path | – | – | Pump station |
| T-200 Tank A, Sector A (west half) | Infield west, X 6 to 21, Z 13 to 29, between the left curve and B1/B4 | 15 × 16 cm stand | Tank floor 8 cm above the board, top about 25 cm | Elevated tank |
| T-300 Tank B, Sector B (east half) | Infield east, X 104 to 119, Z 13 to 29, between B2/B8 and the right curve | 15 × 16 cm stand | As Tank A | Elevated tank |
| Valve vaults (XV fill, XV supply, needle valve, RTU-200/300) | On the surface in a small model valve house beside each tower, with a drip tray. The tank RTU sits dry inside the platform box below | – | – | Real tanks have a valve vault or house beside them. Keeping valves out of the platform box keeps water away from the electronics |

**Fill main (visible).** Clear tubing about 6 mm ID runs from the pump up onto the board at the back-left corner. It crosses the track on a pipe bridge near X 8, Z 53, then runs along the back of the infield behind B1 and B2 (Z about 50, which the scan shows is clear). Branches drop south to each tank. **GUESS:** the railroad is 1:67 scale. A real 7 m (23 ft) rail clearance scales to about 105 mm, so give the bridge at least 11 cm above the railhead, and check it against the tallest car.

**Returns and overflows (hidden).** Each tank's demand line and overflow drop through a hole in the board beside the tank. They run under the board to the back-left edge and into the reservoir. Each line must fall all the way: from about 16 cm above the table just under the board to about 9 cm at the reservoir inlet. That is about 7 cm over 1.4 m for Tank B (about 5 %), so clip the tubing to the underside every 20 cm. This crosses under the railroad like a real utility line in a casing. **GUESS:** the exact exit point through the back rail. Confirmed: the platform is a 2x4 frame box about 7 in (18 cm) deep. The board, 3/4 in (19 mm) plywood with a grass finish, is its hinged top. The control components live inside that box, so the under-board space is the electrical enclosure.

**Keep water away from the control box.** The space under the board is the control enclosure, so the water side follows the rule real plants use: keep water out of the electrical room. No valve, fitting or joint goes inside the box. Only continuous tube runs pass through it, inside a sleeve.

- Move the valve vaults onto the surface: each tower gets a small model valve house beside it, holding XV-x01, XV-x02, the needle valve and a lidded drip tray. Print the houses in PETG or ASA, not PLA, and give them vent slots, because a supply-valve coil is energized all the time (about 13 W) and could soften PLA in a closed house. Only their wires go down into the box, to the tank RTU, which stays dry inside the box.
- Inside the box, the return and overflow tubes from each tower run in one continuous sleeve (about 25 mm flexible conduit), clipped under the board with a steady fall to the back-left. They leave through a notch at the top of the back rail, near the hinge, with the 25 cm service loop. A leak then runs down the sleeve and out of the box toward the reservoir, not onto the electronics. Never mount electronics directly under a sleeve. Each tank RTU box hangs from the plywood below its tower, beside its sleeve rather than beneath it.
- Each valve vault keeps its own drip tray, and a short water-sensing strip on the box lid can feed a spare RTU input as a leak alarm (optional).
- Drill holes through the plywood with a 1-2 mm gap around the tube and seal them with silicone, so spills on the grass surface don't run down the tubes.
- 19 mm plywood takes wood screws well, so screw the tower legs through it with washers underneath rather than into the grass layer alone.

**Sightlines.** The tanks are about 25 cm tall against buildings of 4-13 cm, so they read as the town's water towers. They stand at the west and east ends of the infield, so they do not hide the main buildings from the front edge. **GUESS:** the audience faces the front edge.

**Stability.** A full tank weighs about 1.9 kg at 8 cm above the board. Screw the stand to the board.

**Lifting the board.** The board is hinged and lifts at the front, so the tanks, the valve houses and the water sleeves (all mounted on the board) move with it. This sets four rules:

- **Drain before lifting.** The front lifts about 76 cm (2.5 ft), which tilts the board about 47 degrees and raises the tanks 35-45 cm. At that angle even the emergency reserve spills through the vent and overflow. Before lifting, close both fill valves and leave the supply valves open until both tanks are empty (about 6-8 minutes, because flow slows as the head drops). Then confirm the tanks are empty by eye. Strap each tank to its stand and bolt the stand through the board, so it holds at 47 degrees.
- **Board-down switch ZS-001.** A switch that is closed while the board is down sits in the K1 chain between the E-stop and LSLL-100, so the pump cannot run while the board is up. RTU-100 GPIO39 reads "E-stop released and board down", so the HMI can show it.
- **Flexible lines at the hinge.** Every tube and cable crossing from the board to the table passes near the back-left end of the hinge line, close to the reservoir, with a soft silicone service loop of about 25 cm. Clamp it on the board side within 10 cm of the hinge, which limits the pull to about 8 cm (the same rule the wiring plan uses for cables). The rigid runs stay clipped under the board and lift with it. Water left in the fill main drains back to the reservoir through the stopped pump, which is harmless.
- **Slope is fine when lifted.** Lifting the front makes the returns fall more steeply toward the back, so they still drain.

## Hydraulic design

### Flow path

1. P-101 in T-100 pumps through HV-101 (throttle) to a tee.
2. The tee has a 2 mm minimum-flow bypass back to T-100.
3. Next come FT-101 (flow meter) and the fill main, with the pipe bridge over the track.
4. Inside the city the main tees to XV-201 (Tank A) and XV-301 (Tank B). The fill valves sit in the valve house beside each tower, and a short riser runs up the stand.
5. Each tank inlet enters from the top, ending above the overflow lip. The air gap stops back-siphoning.
6. Each tank's bottom outlet runs through HV-x03 (needle valve, the sector's demand) and XV-x02 (sector supply valve) to the under-board return.
7. A separate overflow tube of at least 10 mm ID runs from each tank's overflow standpipe to the reservoir.
8. Returns enter the reservoir lid about 1.5 cm above its highest water level (an air gap).

### Sector tanks T-200 and T-300 (identical)

Each is a clear food-safe container of about 12 × 12 cm inside (144 cm²), at least 16 cm tall, with a lid, a screened vent and bulkhead fittings. Levels are in mm above the tank floor, and 100 % = 110 mm.

| Level | mm | % | What happens |
|---|---|---|---|
| Overflow lip | 120 | 109 | Passive overflow to the reservoir |
| LSHH float | 110 | 100 | Hard-wired: opens the fill valve's coil circuit |
| High alarm (LT) | 102 | 93 | Operator alarm |
| Fill stop | 95 | 86 | Control setpoint |
| Fill start | 55 | 50 | Control setpoint (tank calls for water) |
| Low alarm (LT), top of fire reserve | 38 | 35 | Operating storage used up; priority no longer protects the other tank |
| LSL float, emergency floor | 16 | 15 | Sector service lights go off; low-low alarm |
| Low-low alarm (LT) | 11 | 10 | Backup to the float |

Each tank holds 1.58 L at 100 % and 1.73 L at the overflow. The operating swing from fill start to fill stop is 0.58 L. Bands: **operating** storage 35-100 %, **fire reserve** 15-35 %, **emergency** storage 0-15 %.

Level sensor: an A02YYUW ultrasonic sensor in the lid. Its face sits at 150 mm or more, which keeps it 30 mm (its blind zone) above the overflow lip.

**Closed tops, like a real water tower.** All three tanks have closed tops, as real treated-water storage must (open tanks are a contamination risk). Each sector tank gets a glued or screwed lid shaped as a shallow cone roof, painted like a water-tower roof, while the walls stay clear so the audience can see the level. A closed top needs these openings:

- **Screened vent at the apex:** a hole of about 5 mm with fine mesh and a small mushroom cap, as on a real tower. Without it, the tank pulls a vacuum as it drains and the sector demand stops. Water would also squirt out of the vent as the tank fills, under pressure.
- **Inlet:** through the roof, ending above the overflow lip (an air gap).
- **Overflow:** stays inside the tank as a standpipe, and its tube runs down the outside of the stand, as real tower overflows do.
- **Level sensor:** the A02YYUW mounts through the roof under the cone, with its face 30 mm or more above the overflow lip. Real towers usually measure level with a pressure transmitter at the base instead. A pressure sensor at the bottom bulkhead is an option if the roof gets crowded.
- **Service hatch:** the roof cone lifts off, or has a screwed hatch, for cleaning and float adjustment.

Option for a more tower-like look: a round tank about 13 cm across (133 cm²). For the same 1.58 L, it needs 119 mm in place of 110 mm, so scale every tank setpoint above by 1.08. Float leads and the inlet pass through cable glands in the roof.

The main reservoir T-100 gets a lid too, with the return inlets, LT-100 and the pump cable passing through it. This matches a real covered clearwell.

A closed top helps with the 47-degree board lift: splashes stay inside, and residual water can only leave through the vent or into the overflow standpipe, which drains harmlessly to the reservoir. It does not replace draining the tanks before lifting, because water at the vent would still spill.

**3D-printed towers.** FDM prints are not reliably watertight: water weeps through gaps between layers and lines. So the recommended split is that the print does the look and the structure, and a clear off-the-shelf vessel holds the water.

- **Printed parts:** legs and stand, the tower shell and the cone roof with its vent cap and service hatch. Print them in PETG rather than PLA, because PLA softens and creeps over months in damp conditions. Use 4 or more walls and 40 % or more infill on the legs. Leave a vertical sight window in the shell, or make the shell a frame, so the clear liner shows the level. Fasten the legs to the board with steel bolts or heat-set inserts, sized for the 47-degree lift. Print a cable and tube channel down one leg to the board hole.
- **Wet vessel (liner):** a clear acrylic tube with a glued acrylic base, or a round clear food container, sitting inside the shell. A tube about 13 cm across matches the round option above. Recalculate the span from the tube's real inside diameter (1.58 L divided by the inside area).
- **As few holes below the water line as possible:** only two bulkhead fittings through the flat base, one for the outlet and one for the overflow standpipe. Each gets a rubber gasket. Hang both floats vertically from the roof on a printed float tree or rod, so there are no side-wall holes. The inlet, float leads and sensor pass through the roof in cable glands.
- **Roof mounts:** print a boss or sleeve for the A02YYUW sized to the actual sensor (measure it before printing), so its face sits 30 mm or more above the overflow lip. Add a boss for the float tree and one for the inlet.
- **If the tank body itself is printed:** use PETG, 4 or more walls (about 2 mm), 100 % infill on the walls and base, and slightly more flow. Coat the inside with two coats of a clear epoxy rated for potable water, and leak-test it full for 24 hours on a towel before it goes on the board. Seal bulkheads against a flat printed face at least 3 mm thick, never into printed threads.
- **Print size:** a tower about 15 x 16 cm and 25 cm tall fits a common 220 x 220 x 250 mm printer bed. Print it in parts anyway (legs, shell and roof), so the liner can go in and the roof can come off.

### Main reservoir T-100

A clear low tub, about 40 × 30 cm inside (1,200 cm²) and 10 cm tall. Fill it with **8.9 L** with both tanks empty, and mark the fill line at 74 mm.

| Condition | Reservoir level |
|---|---|
| Both sector tanks empty | 74 mm |
| Normal (both tanks around 65 %) | about 56 mm |
| Both tanks at fill stop | about 47 mm |
| Both tanks at their overflow lip (two failures) | about 41 mm |

| Level | mm | What happens |
|---|---|---|
| Return inlets | 90 | Air gap above the highest water |
| High alarm (LT) | 80 | Someone overfilled the loop |
| Low alarm (LT) | 42 | Possible leak (the inventory balance catches it earlier) |
| Low-low (LT) | 38 | Software pump stop |
| LSLL float | 32 | Hard-wired pump trip (dry-run protection), in series with the E-stop |

**GUESS:** pump submergence is the tightest margin. Lay the pump flat and bench-test that it stays primed at 35 mm. If it does not, use the fallback: an external self-priming 12 V diaphragm pump beside the tub, drawing through a bulkhead in the tub floor. That is a "dry-pit" pump station, which is also common in real plants.

LT-100 is an A02YYUW sensor on a bracket above the tub, with its face at least 30 mm above the rim.

### Pump, flow and timing

- **P-101:** the 12 V brushless submersible from the wiring plan, throttled with HV-101 to about **1.5 L/min**. Static lift is about 0.4 m, from the reservoir to the top of the tank inlets.
- **Bypass:** a 2 mm orifice passes about 0.2 L/min whenever the pump runs (**GUESS**, set on the bench). FT-101 is downstream of it, so it reads delivered flow.
- **Flow meter:** a YF-S401 (about 0.3-6 L/min) rather than the YF-S201 (1-30 L/min), which is too coarse at 1.5 L/min.
- **Demand:** each needle valve is set for about **0.25 L/min** at normal level, with a demo range of 0.1-0.6 L/min. Gravity flow falls as the tank empties, roughly with the square root of the head, so the simulator should model it that way.
- **Cycle:** a fill from start to stop takes about 30 s. A drain from stop to start takes about 2.3 min.
- **Ride-through:** with the pump off, a full sector lasts about **4.5 min or more** before reaching its emergency floor. This supports the substation tie-in story ("stored water buys time").
- **Overflow capacity:** a 10 mm ID overflow passes about 3 L/min at this head (rough estimate), twice the throttled pump. Prove it at commissioning.

## Valves

All four solenoids are the same 12 V normally closed, direct-acting, zero-pressure plastic valve from the wiring plan, so one spare covers them all. The demand side runs on gravity at about 1-2 kPa, so the valves must be zero-pressure types. Check that the coil is rated for continuous duty, because the supply valves stay energized.

| Tag | Role | Fail position | Real-world note |
|---|---|---|---|
| XV-201, XV-301 | Tank fill (stands in for an altitude valve) | Closed (correct: no overfill) | Real altitude valves close on high level by themselves. Here the LSHH float does that |
| XV-202, XV-302 | Sector supply / isolation (energized = open) | Closed: power loss cuts sector service | Real distribution valves fail as-is. Normally open zero-pressure valves exist (e.g. Tameson ST-DB, brass) at a higher price |
| HV-101 | Pump throttle | Manual | – |
| HV-203, HV-303 | Sector demand (needle valve) | Manual | The presenter turns these for high demand |

## Instruments and I/O by site

Each site is its own RTU (an ESP32 running Modbus TCP), as real tank sites are remote telemetry sites. **GUESS:** an ESP32 for each site. Each tank RTU is in a small box screwed to the underside of the plywood below its tower, never under a water sleeve. Its roughly 10 conductors to the tower and valve house then lift with the board, and only the pump station feeds cross the hinge.

### RTU-100: pump station (at the reservoir)

| Tag | Type | Signal |
|---|---|---|
| LT-100 | A02YYUW ultrasonic, reservoir level | UART |
| LSLL-100 | Float, low-low | Hard-wired in the pump enable chain; state derived from XS-101 |
| FT-101 | YF-S401 flow meter | Pulse DI |
| YS-101 | Pump running feedback (current sense or K1 auxiliary contact) | DI |
| HS-101 | Hand-Off-Auto switch (Hand and Auto contacts) | 2 DI |
| HS-102 | Local/Remote switch | DI |
| XS-101 | E-stop released and board down via ZS-001 (GPIO39), and the whole K1 chain (GPIO35). The LSLL state is derived: if GPIO39 is OK but the chain is not, the float tripped | 2 DI |
| P-101 | Pump run command | DO (relay) |
| XA-100 | Alarm beacon | DO |

### RTU-200 (Tank A, west) and RTU-300 (Tank B, east)

| Tag (A / B) | Type | Signal |
|---|---|---|
| LT-201 / LT-301 | A02YYUW ultrasonic | UART |
| LSL-201 / LSL-301 | Float at 16 mm (emergency floor), which also switches the service lights | DI through an optocoupler |
| LSHH-201 / LSHH-301 | Float at 110 mm whose contact opens when wet. It drives relay K-201 / K-301, whose contact feeds the fill-valve coil (the float's reed is rated 0.5 A and the valve draws about 1.1 A) | Hard-wired. DIs: GPIO35 "LSHH healthy" and GPIO33 "fill valve powered"; GPIO34 reads "supply valve powered" |
| XV-201 / XV-301 | Fill valve | DO |
| XV-202 / XV-302 | Sector supply valve | DO |
| XL-202 / XL-302 | Service lights (LEDs in that half's buildings) | Hard-wired: valve coil supply, then LSL float, then LEDs. On only if the valve is powered open and the tank is above its emergency floor |

Totals: 3 ultrasonic sensors, 5 floats, 4 solenoid valves (about 1.1 A each), 1 flow meter, 7 relay outputs, plus HH relays K-201 and K-301. The 12 V supply is 10 A, because the worst-case load is about 7 A with all four valves open. Circuits, pins and the full parts list (about $392 with a laptop controller on Wi-Fi) are in the wiring plan.

## Control philosophy (for the software thread)

**Modes.** As in v0.1 at the pump station: Hand-Off-Auto plus Local/Remote. HAND is hard-wired through K1, so the HH floats and the LSLL float still apply. The HMI adds a fill enable per tank and open/close for each sector supply valve.

**Fill calls.** A tank calls for water at 55 mm or below and stops calling at 95 mm or above.

**One tank at a time.** This keeps the flow split predictable and makes FT-101 attributable to one tank.
- If both call, the **priority sector** fills first (**GUESS**: Sector B; Greg to decide).
- If the waiting tank drops below 38 mm (into fire reserve), open both and share the flow.
- If one fill lasts more than 3 min, switch tanks.

**Sequencing.**
- Start: open the fill valve, wait 1 s, then start the pump.
- Stop: stop the pump, wait 1 s, then close the valve.
- Switch tanks: open the next valve, wait 1 s, then close the previous one (make before break).

**Pump permissives:** AUTO with the E-stop healthy; LSLL-100 wet and LT-100 above 38 mm; at least one fill valve commanded open and powered; the 10 s minimum off time elapsed; no latched fail-to-start alarm.

**Pump trips:**
- No flow: FT-101 below 0.4 L/min for 5 s while running. This catches a pipe off the bridge, an air lock or a stuck valve.
- Fail to start.
- No fill valve open for 2 s.
- Reservoir low-low.
- RTU-100 loses the master (local failsafe: pump off).

**Tank interlocks.** LT at or above 110 mm, or LSHH wet, closes that fill valve in software. The float has already cut it in hardware.

**Integrity checks** (these make spoofing visible):
- **Level vs floats** per tank, as in v0.1.
- **Flow vs level.** While one tank fills, its rate of rise plus its estimated demand should match FT-101 within 30 % over 20 s. Otherwise raise *Flow/level mismatch*.
- **Inventory balance.** V100 + V200 + V300 should equal 8.4 L (8.9 L minus about 0.5 L in the lines) within 0.3 L for 15 s. Otherwise raise *Inventory mismatch: leak or bad sensor*.

**Communications loss:**

| Lost link | Behaviour |
|---|---|
| Tank RTU loses the master (5 s) | Closes its fill valve and holds its supply valve as-is (fail-last). The HH float still protects it |
| Pump RTU loses the master (2 s) | Pump off. An operator can still run it in HAND |
| Master loses a tank RTU | Alarm; that tank counts as not calling. Optional scenario knob: a "fill on timer" fallback (real utilities do this, and it can overflow a tank) |

**Calculated values for the HMI:** time to emergency floor for each sector at the current demand. Optionally, water age (turnover) per tank.

## Layers of protection

| Hazard | Control | Alarm | Independent hardware | Passive |
|---|---|---|---|---|
| Tank overfill | Fill stop at 95 mm | High alarm at 102 mm | LSHH float drops relay K-201 / K-301, cutting the fill-valve coil at 110 mm | Overflow at 120 mm to the reservoir, then the vault drip tray |
| Pump dry run | Low-low stop at 38 mm | Low alarm at 42 mm | LSLL float in the K1 chain at 32 mm | Sizing: only a leak can take the level that low |
| Dead-head | Pump stops with no fill valve open | No-flow alarm | – | 2 mm bypass orifice |
| Board lifted with water in the tanks | Drain-before-lift procedure | HMI shows board up (GPIO39) | ZS-001 board-down switch in the K1 chain stops the pump | Lidded tanks, drip trays, flexible lines at the hinge |
| Leak or spill | Inventory balance | Reservoir low alarm | E-stop | Drip trays under the reservoir and each vault, GFCI strip, 12 V only, electronics above the water |

## Network (proposal, aligned with the legacy plan)

**GUESS:** reuse the legacy water VLAN 30 (172.16.3.0/24, gateway .1).

| Device | Address |
|---|---|
| Controller / master | 172.16.3.50 |
| RTU-100 (pump station) | 172.16.3.51 |
| RTU-200 (Tank A) | 172.16.3.52 |
| RTU-300 (Tank B) | 172.16.3.53 |
| HMI | On ICS VLAN 50 (172.16.0.0/24) |

This conflicts with the 192.168.50.x draft in the scenario script, so record the choice in the repo's `network/` folder.

## Parts change vs the wiring plan v1 (rough, prices not checked)

| Change | Qty | Rough cost |
|---|---|---|
| Extra A02YYUW ultrasonic sensors | +2 | $30-35 |
| Extra floats (5 total vs 3) | +2 | $6 |
| Extra zero-pressure NC solenoid valves | +3 | $30-45 |
| YF-S401 in place of YF-S201 | swap | ~$0 |
| ESP32 boards for 3 RTUs, small relay boards, PC817 optocouplers | 3 | $30-40 (offsets part of the Pi) |
| 40 × 30 × 10 cm clear tub, two 12 × 12 cm tanks | 3 | $15 |
| Needle valves, tees, 10 mm overflow tubing, bulkheads, tubing clips | – | $20 |
| Tank stands, pipe bridge (dowel / acrylic) | – | $10 |
| **Total added** | | **about $95-125 over v1** |

Ways to cut cost:
- Manual sector supply valves (−$25; loses the "isolate a sector" attack).
- Drop LT-100 (−$15; loses the inventory balance).
- One Pi in place of three ESP32s.

## Commissioning tests (before any demo)

1. **Slope check:** pour water into each return at the tank end and watch it reach the reservoir with no standing water under the board.
2. **Leak test:** run each line for 30 minutes with towels under the vaults and the reservoir.
3. **Overflow capacity:** force a fill valve open (HAND, with the HH float jumpered out) and confirm the overflow keeps up with the pump. Remove the jumper afterwards.
4. **HH trip:** lift each HH float and confirm its fill valve closes while the RTU still commands it open.
5. **Dry-run trip:** lower the reservoir and confirm the LSLL float stops the pump in AUTO and in HAND.
6. **Pipe bridge:** run the longest train over the crossing at full speed. Then, with the tanks drained, lift the board to its full angle and confirm that no hinge-line tube kinks or pulls off, no cable goes tight, and ZS-001 stops the pump.
7. **Inventory and demand calibration:** record V100 + V200 + V300 at three states. Record each needle valve's flow at 80 mm and at 20 mm for the simulator.

## Decisions for Greg

1. **Under the board:** answered: it is open underneath and lifts at the front on a hinge. The front lifts about 76 cm (about 47 degrees). Still to measure: board thickness and the space below it.
2. **Railroad scale:** answered: 1:67, so the bridge needs at least 11 cm above the railhead. Still to measure: the tallest car.
3. **Sectors:** is the west/east split right (west: B1, B4, B7; east: B2, B3, B5, B6, B8), and which sector fills first?
4. **Reservoir footprint:** is there room for 30 × 40 cm on the table at the back-left?
5. **Network:** legacy 172.16.3.0/24 or the 192.168.50.x draft?
6. **Sector supply valves:** the same NC valves (recommended for budget and spares), or pricier normally open valves for realistic fail-open behaviour?

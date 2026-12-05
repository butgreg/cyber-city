<!-- Markdown copy of the living doc https://claude.ai/artifact/E1hU19cAxLFsuHw7FxH3TT (revision 46) as of 2026-12-05. The doc is the source of truth. The interlock diagram and placement image are not included; see water-system-v0.3-placement.png. -->

# Water Station Wiring Plan and Parts List (v2, three tanks)

Dec 5, 2026 · @Gregory

## Summary and key decisions

This is the wiring plan for Water System v0.3: one main reservoir on the table and two sector tanks inside the railroad loop, one for each half of the city. Three ESP32 remote telemetry units (RTUs) do all the field wiring: RTU-100 at the pump station and RTU-200 and RTU-300 under the two tanks. A Pi or the presenter laptop runs the controller and HMI and wires to nothing but the network. Three hardware interlocks act with no software in the path: the reservoir's low-low float and the E-stop cut the pump, and each tank's high-high float cuts its own fill valve. The full parts list comes to about **$395**, plus about **$90** if a Pi runs the controller instead of the laptop. Nothing has been bought. Hydraulics, setpoints and control logic live in [Water System v0.3](https://claude.ai/artifact/6jyzf9PagHUtuUWWeVxS4s). This doc covers the wiring, pins, parts and electrical safety.

Decisions in this version (each one can change):

- **Three ESP32 RTUs instead of one Pi wired to everything.** Each site is its own Modbus TCP device, like a real tank site, so the network shows three field devices to monitor and attack.
- **Relay drivers throughout.** Each RTU has a 2-channel HIGH-trigger relay board, so outputs stay off while a board boots or crashes.
- **Every float that guards a load drives a 12V relay coil, never the load itself.** The floats are rated 0.5A, the pump draws up to 1A and each valve draws 1.1A.
- **A02YYUW ultrasonic sensors, one per vessel.** Their 3 cm blind zone keeps each tank about 25 cm tall, close to the buildings.
- **YF-S401 flow meter.** The pump is throttled to about 1.5 L/min, which is the low end of the YF-S201's range.
- **A 10A 12V supply instead of 5A.** Two supply valves stay open all the time, so the load is roughly double the single-tank design.

## Layout on the city board

The electronics sit in three places: a pump station box on a shelf above the reservoir, and a valve vault under the board below each tank. All wiring between them runs under the board, so nothing electrical crosses the railroad on the surface. Positions come from Water System v0.3 and the 3D scan. The scan is accurate to about 2 cm and the track trace to about 3 cm.

| Item | Where (scan coordinates, cm) | Wiring there |
| --- | --- | --- |
| T-100 reservoir and P-101 pump | Table beside the board's back-left corner, X -47 to -17, Z 40 to 80 | Pump leads, LSLL-100 float, LT-100 sensor on a bracket above the tub |
| Pump station box | Shelf above the reservoir, out of any drip path | RTU-100, 12V 10A supply, fuse block, K1, Hand-Off-Auto, Local/Remote, E-stop, beacon |
| T-200 Tank A (west half) | Infield X 6 to 21, Z 13 to 29, on an 8 cm stand | LT-201 in the lid, LSL-201 and LSHH-201 floats |
| T-300 Tank B (east half) | Infield X 104 to 119, Z 13 to 29, on an 8 cm stand | LT-301 in the lid, LSL-301 and LSHH-301 floats |
| Valve vaults | Under the board, directly below each tank, in a small box above a drip tray | RTU-200 or RTU-300, fill and supply valves, interlock relay, service-light MOSFET |
| Service lights | LEDs inside each half's buildings | Fed from that half's vault |

[image: Water System v0.3 placement on the city scan: reservoir on the table, Tank A west and Tank B east inside the railroad loop]

- **Runs to the vaults:** one 18 AWG pair for 12V and one network cable to each vault, clipped to the underside of the board above the return tubing, never below it. Tank A's run is about 0.5 m and Tank B's about 1.5 m. *(Guess, from the scan.)*
- **Voltage drop:** about 0.2V on the 1.5 m run at 2.5A, which the valves and relays tolerate.
- **Through the board:** sensor and float leads drop through the same hole as each tank's return line, with a drip loop before they reach the vault box.
- **Height:** each tank stands about 25 cm above the board, against buildings of 4 to 13 cm, so the tanks read as the town's water towers.

The board is open underneath and hinged along its back edge, so the front lifts up at an angle. That suits the vaults, because lifting the board exposes every valve and RTU for service. But everything mounted to the board moves with it, and every cable from the pump station crosses the hinge line.

- **Cross the hinge at the back-left corner.** The pump station sits there, so all feeds to the vaults and the fill main cross close to the hinge, where lifting moves them least.
- **Service loop of about 20 cm** at the hinge for each cable bundle, with strain relief clamps on both the table side and the board side. Use stranded wire only, because solid wire cracks when flexed. The front lifts about 76 cm (2.5 ft), which tilts the board about 47 degrees. Keep the board-side clamp within 10 cm of the hinge: there, a full lift pulls about 8 cm of cable, well inside the loop.
- **A disconnect at the hinge (optional).** A lever-connector block or a 4-pin plug per vault on the board side lets the board come off completely.
- **Vault boxes and tank stands are screwed to the board** with every part fastened inside, because they tilt with the board. Use a lidded drip tray or an absorbent pad, not an open tray, since an open tray would dump when the board lifts.
- **A board-down switch** (ZS-001, a lever microswitch at the front edge, closed while the board is down) sits in series with the E-stop in the K1 chain. The pump cannot run while the board is up, so it can't spray water into tilted tanks.

## Power and hardware interlock wiring

Three hardware interlocks protect the system, and none of them goes through software. The pump runs only while relay K1 is held in, and K1 is held in only while the E-stop is released, the board is down, and the reservoir is above its low-low float. Each tank's fill valve opens only while its own relay K-201 or K-301 is held in by that tank's high-high float. A hacked controller, a crashed RTU or a cut wire can stop the pump or close a valve, but cannot overfill a tank or run the pump dry.

[embedded content: pump power path and hardware interlock]

RTU-100 can only add a second switch (relay CH1) in AUTO. It can never close K1. The board-down switch ZS-001 sits in series with the E-stop, so the drawing's E-stop box stands for both. Each tank site repeats the pattern: the tank's high-high float holds in K-201 or K-301, and that relay's contact feeds the RTU's fill-valve relay.

### Pump station circuits (RTU-100)

1. **Supply:** 12V 10A adapter, then fuse **F1 10A** at its output, then a 6-way blade fuse block. Everything after F1 is the "12V bus."
2. **Pump interlock (K1):** 12V bus, then the E-stop (NC contact), then the board-down switch ZS-001 (closed while the board is down), then LSLL-100 (closed while the float is wet), then K1 coil pin 86. Pin 85 goes to 0V. A 1N4007 sits across the coil, cathode on pin 86.
3. **Permissive bus:** fuse **F2 3A**, then K1 pin 30. K1 pin 87 (normally open) is the permissive bus.
4. **Hand-Off-Auto (pole A):** permissive bus to the toggle's common. AUTO goes to relay CH1 COM, and CH1 NO goes to pump +. HAND goes straight to pump +. Pump − goes to 0V, with a 1N4007 across the pump.
5. **Beacon:** fuse **F3 1A**, then relay CH2, then the beacon.
6. **Vault feeds:** fuse **F4 5A** to Tank A's vault and **F5 5A** to Tank B's vault, each on an 18 AWG pair.
7. **RTU power:** fuse **F6 1A**, then a 12V-to-5V buck converter, then the ESP32's 5V pin and the relay board's JD-VCC.
8. **Feedback through a 4-channel PC817 module:** input 1 senses the wire after ZS-001 (E-stop released and board down). Input 2 senses the K1 coil (whole chain OK). Input 1 OK without chain OK means LSLL-100 has tripped. Input 3 senses pump + (pump running).

HAND bypasses RTU-100 but not K1, so the presenter can always run the pump locally and the dry-run float still protects it.

### Tank site circuits (RTU-200, and RTU-300 the same)

1. **Feed:** the 5A feed from the pump station lands on a terminal block in the vault. Inline fuses split it: **Fa 2A** fill valve, **Fb 2A** supply valve, **Fc 1A** lights and RTU.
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
- **Relay board:** VCC to 3.3V, JD-VCC to the buck's 5V, jumper removed, trigger set to HIGH, so outputs stay off while the ESP32 boots or crashes.
- **A02YYUW:** 3.3V power, UART2.
- **YF-S401 (RTU-100 only):** 5V power, with a 10k pull-up from the signal to 3.3V. If the sensor turns out to have its own pull-up to 5V, use a 10k/20k divider instead.
- **Switches:** Hand-Off-Auto pole B and the Local/Remote toggle switch a GPIO to 0V.
- **Pull-ups:** GPIO34 to 39 have no internal pull-ups, so each one used gets a 10k pull-up to 3.3V.

## Pin assignments

All three RTUs use the same ESP32 DevKitC (WROOM-32) pinout, so one firmware build covers them, with a setting for the site type. The pins avoid the boot-strapping pins 0, 2, 12 and 15. GPIO34 to 39 are input-only and have no internal pull-ups. The controller host (Pi or laptop) uses no GPIO and talks to the RTUs over Modbus TCP only. Tags match Water System v0.3.

| Tag | Signal | Dir | RTU-100 pump station | RTU-200 / RTU-300 tank site | Wiring and logic |
| --- | --- | --- | --- | --- | --- |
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

## Parts list

The full water system comes to about $395, with the presenter laptop as the controller and the RTUs on Wi-Fi. Wired Ethernet adds $15 and a dedicated Pi controller adds about $90. Prices marked "sourced" come from a vendor page checked on 5 Dec 2026. The rest are guesses from typical listings and should be checked before ordering. Nothing has been bought.

| # | Item | Qty | Est. cost | Price basis | Notes |
| --- | --- | --- | --- | --- | --- |
| 1 | ESP32 DevKitC (WROOM-32) | 3 | $24 | guess | One per RTU |
| 2 | 12V-to-5V buck converter, 1A or more | 3 | $8 | guess | Powers each ESP32 and relay board |
| 3 | 2-channel 5V relay board, optocoupled, HIGH/LOW trigger jumper | 3 | $12 | guess | Must have the trigger and JD-VCC jumpers |
| 4 | 4-channel PC817 optocoupler module, 12V input | 3 | $15 | guess | Feedback inputs at each site |
| 5 | 12V 5-pin automotive relay with socket | 3 | $8 | guess | K1, K-201, K-301. Usually a 5-pack |
| 6 | Logic-level N-MOSFET module | 2 | $6 | guess | Service lights, one per sector |
| 7 | 12V brushless submersible pump, about 240 L/h | 1 | $12 | guess | Throttled to about 1.5 L/min |
| 8 | 12V NC direct-acting solenoid valve, zero minimum pressure, 1/4 in | 4 | $44 | [sourced](https://morebeer.com/products/solenoid-valve-duotight-compatible-12v-0115-psi-635-mm), out of stock | $10.99 each, 1.1A each. Check continuous-duty rating |
| 9 | Vertical float switches, reversible NO/NC, 10W 0.5A | 5 | $15 | guess | LSLL-100, LSL and LSHH on each tank |
| 10 | [DFRobot A02YYUW ultrasonic sensor](https://www.dfrobot.com/product-1935.html) | 3 | $47.70 | sourced | $15.90 each, 3 cm blind zone |
| 11 | YF-S401 flow sensor | 1 | $8 | guess | 0.3 to 6 L/min |
| 12 | Clear tub, about 40 x 30 x 10 cm | 1 | $10 | guess | T-100 reservoir |
| 13 | Clear food-safe containers with lids, about 12 x 12 x 16 cm | 2 | $10 | guess | T-200 and T-300 |
| 14 | Tubing, bulkheads, tees, 3 needle valves, 10 mm overflow tube, clips | 1 | $30 | guess |  |
| 15 | Tank stands and pipe bridge | 1 | $10 | guess | Dowel or acrylic |
| 16 | Drip trays | 3 | $12 | guess | Under the reservoir and each vault |
| 17 | 12V 10A DC power supply | 1 | $20 | guess |  |
| 18 | 6-way blade fuse block, inline holders, fuse assortment | 1 | $14 | guess | F1 to F6 at the pump station, Fa to Fc in each vault |
| 19 | DPDT ON-OFF-ON toggle, 6A | 1 | $6 | guess | Hand-Off-Auto |
| 20 | SPST toggle | 1 | $3 | guess | Local/Remote |
| 21 | 22 mm mushroom E-stop, NC contact | 1 | $9 | guess |  |
| 22 | 1N4007 diodes and resistor kit | 1 | $6 | guess | Diodes on the pump, 4 valves and 3 relay coils |
| 23 | 18 and 22 AWG wire, lever connectors, ferrules, adhesive cable clips | 1 | $20 | guess | About 4 m of runs under the board |
| 24 | Small enclosures | 3 | $20 | guess | Pump station box and two vault boxes |
| 25 | 12V beacon or buzzer | 1 | $10 | guess | Optional |
| 26 | 12V LED strings for the service lights | 2 | $12 | guess | Keep each under 0.3A |
| 27 | W5500 Ethernet module | 3 | $15 | guess | Only if the RTUs are wired |
| 28 | [Raspberry Pi 4, 2GB](https://www.omgubuntu.co.uk/2026/10/raspberry-pi-2gb-costs-how-much-now), PSU, microSD, case | 1 | $89.50 | Pi sourced ($67.50), rest guess | Only if the laptop doesn't run the controller |
| 29 | Lever microswitch, closed while the board is down (ZS-001) | 1 | $3 | guess | In the K1 chain. Included in every total |

| Build | Total |
| --- | --- |
| Items 1 to 26 and 29 (laptop controller, Wi-Fi) | about $395 |
| Plus wired Ethernet (item 27) | about $410 |
| Plus a Pi controller (item 28) | about $484 to $499 |

Ways to cut cost: make the two sector supply valves manual (saves about $22, but loses the "isolate a sector" scenario), drop LT-100 (saves $15.90, but loses the inventory balance check), or drop the beacon ($10).

## Safety notes

- **Mains stays in the wall adapters.** Plug the 12V supply and the controller into a GFCI power strip. Nothing on the model or under the board runs above 12V DC.
- **Fuse at the source, then at each branch.** F1 10A sits right at the supply's output. F2 to F6 protect the pump, beacon, vault feeds and RTU, and Fa to Fc protect each valve and the lights inside the vaults.
- **Load budget.** Worst case, with both tanks filling during a fire-reserve call: pump about 1A *(guess)*, four valves 4.4A, three relay coils 0.45A, LEDs about 0.6A, beacon and logic about 0.5A. That totals about 7A, 70% of the 10A supply. Each vault draws under 3A, inside its 5A fuse.
- **Wire sizes.** 18 AWG for the 12V bus, pump and vault feeds, 22 AWG for signals. Ferrules on stranded wire in screw terminals.
- **Flyback diodes** on the pump, all four valves and all three relay coils.
- **Valve coil heat.** The two supply valves stay energized for the whole demo at about 13W each. Confirm they are rated for continuous duty, and give each vault box ventilation slots.
- **Fail-safe defaults.** All valves are normally closed, relay boards are HIGH-trigger, and K1, K-201 and K-301 are normally open. Loss of power, a crashed RTU or a cut wire leaves the pump off and the fill valves shut.
- **Water under the board.** Each vault box sits above its drip tray, and every cable runs above the tubing, never below it. Float and sensor leads get a drip loop before entering a box. Before lifting the board, set Hand-Off-Auto to OFF. The board-down switch stops the pump anyway, and the tank draining steps are in Water System v0.3.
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
- [ ] Should the controller run on the presenter laptop or on its own Pi ($90)?
- [ ] Should the RTUs connect by Wi-Fi, or by wired Ethernet ($15 more) so the legacy VLAN 30 switch ports and the monitoring mirror port see their traffic?
- [ ] Python or OpenPLC for the controller? The software thread has a working Python version.
- [ ] Should the high-high trips latch until someone presses a reset button, like a real safety system? The draft resets by itself when the level drops.

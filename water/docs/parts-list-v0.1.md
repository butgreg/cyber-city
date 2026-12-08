# Water station parts list v0.1 (CLICK PLUS build)

Status: **one list for the v0.6 build, nothing bought.** It combines the parts list and Amazon
picks in `wiring-plan-v2.md` with the changes in `click-wiring-v0.1.md`, and adds checked
alternative sources for the parts where the specs decide whether the station works. If a wiring
or design doc changes a part, that doc wins and this list gets fixed.

Prices marked **(7 Dec)** come from a vendor page read on 7 Dec 2026 (sources at the end). Other
prices are the earlier estimates from `wiring-plan-v2.md` (**GUESS**). Amazon, DigiKey, Mouser,
Jameco, Littelfuse and McMaster block automated page reads. Prices and specs marked
**(owner, 7 Dec)** were read from those listings by hand; anything else from them is
**unverified**: check the "must meet" column against the listing before ordering.

## Buy in two stages

The valves and the pump are the biggest risk (review item M1 and the wet bench gate in
`v1-execution-risks-v0.1.md`). Buy only stage 1 first.

1. **Stage 1, bench test:** the pump, two U.S. Solid valves (one for the fill test, one for the drain test, see Valves),
   their thread adapters, 1 m of tubing, one needle valve, the flow sensor, the 12 V supply, the
   F1 and F2 fuses and holders, two relays with sockets, a few 1N4007 diodes, the PC817 module and
   10k resistors. Together with one donated CLICK kit this covers the wet bench gate and the CLICK
   bench gate.
2. **Stage 2, after both gates pass:** everything else, with the valve and pump models the bench
   proved.

## Parts where the specs decide

### Solenoid valves XV-201, XV-202, XV-301, XV-302 (4)

Must meet: normally closed; 12 V DC; **direct-acting, opening at about 0.2 psi** of gravity head
(pilot-operated valves need about 3 psi and stay shut); the coil stays energised for the whole
demo (the supply valves are always open), so a stated duty rating and low coil power (6 W or less
preferred; the load budget assumed up to 1.1 A); orifice 2.5 mm or larger if possible (a 1.5 mm
orifice may choke the fill and the drain); 1/4 in port.

No source checked states both a 0 psi minimum and a continuous-duty coil. The bench test decides:
buy two U.S. Solid valves (about $26) for stage 1.

| Candidate | What the page says | Fit | Price |
|---|---|---|---|
| U.S. Solid 1/4 in nylon body, NC, NBR, 12 V DC ([ussolid.com](https://ussolid.com/products/u-s-solid-electric-solenoid-valve-1-4-12v-dc-solenoid-valve-plastic-nylon-body-normally-closed-nbr-seal-html)) | Direct-acting, "works from zero pressure" but the minimum is given as "less than 0.1 bar"; **5 W coil**; energise for less than 8 hours at a time; 2.5 mm orifice, Cv 0.23; NPT or G thread | **Bench candidate 1**: cheap, cool coil, bigger orifice. A demo is well under 8 hours. Order the NPT thread | $13.09 (7 Dec), in stock |
| Tameson ST-DA 1/4 in nylon, EPDM, 12 V DC, ST-DA014N030E-012DC ([tameson.com](https://tameson.com/products/st-da014n030e-012dc-solenoid-valve-2way-014inch-nylon-0-8bar-epdm)) | Direct operating, "no pressure differential is required", 0-8 bar; 3 mm orifice, Kv 0.2; G 1/4 (BSP) thread, NPT on request; coil power and duty not stated | Second candidate. Sells only to registered businesses (school purchasing may qualify). Needs G-thread adapters unless NPT is requested | $40.14 (7 Dec), in stock |
| Tameson CM-DA 1/4 in brass, FKM, 12 V DC | Search listing only (page rate-limited): direct operating, 0-10 bar, 2 mm orifice | Possible; coil power and duty unknown | not read |
| ASCO 8262H series, 12 V DC (Zoro, SupplyHouse) | Search listing only (pages blocked): direct-acting, 0 psi minimum | Industrial valve; likely the most reliable and the most expensive | not read |
| Amazon B0D8XT47B2, 1/4 in brass, 1.5 mm orifice (the `wiring-plan-v2.md` pick) | In stock; "2/2-way mini Direct Acting Brass Normally closed Valve ... zero pressure start"; coil watts and duty not stated **(owner, 7 Dec)** | **Probably too small** (estimate below). Buy one only as a cheap comparison | about $11 each (**GUESS**) |

**Flow estimate (GUESS, check on the bench).** Flow through a valve is about Cv x sqrt(pressure
drop in psi), in US gal/min.

- **Fill (pump-fed).** 0.8 L/min through a Cv 0.23 valve (U.S. Solid, or Tameson's Kv 0.2) costs
  about 0.85 psi (0.6 m of water). Add that to the 0.4 m lift and the pump needs about 1 m of head
  at 0.8 L/min, before tube, HV-101 and FT-101 losses. A pump with 1 m maximum head (the ROTEK)
  would give about 0.6 L/min, so expect 0.5-0.6 L/min. That is still above the 400 mL/min
  NO_FLOW default, and HR 1047 is set from the measured flow anyway (TAG_MAP: about 60 %).
- **Drain (gravity, about 0.2 psi).** A Cv 0.23 valve passes up to about 0.4 L/min, above the
  0.15-0.25 L/min demand setting, so the needle valve stays in control.
- **1.5 mm orifice (the Amazon pick).** Its Cv is likely about 0.06-0.08 (scaled from the 2.5 and
  3 mm valves by orifice area). That gives about 0.2-0.3 L/min on fill, under the NO_FLOW default
  and barely above demand, and about 0.12 L/min on drain, under the demand setting.

Not suitable: **motorized ball valves.** They open at zero pressure and run cool, but they stay where
they are when power is lost. That breaks the fail-safe design: the LSHH relay cutting the fill
coil, or a tower PLC in STOP, must close the fill valve.

### Pump P-101 (1)

Must meet: 12 V DC, brushless, fully submersible, food-safe; at least 0.8 L/min after the HV-101
throttle against about 0.4 m static lift; 1 A or less running (F2 is 3 A); low enough to stay
primed in about 35 mm of water (bench test, review item M2).

| Candidate | What the page says | Fit | Price |
|---|---|---|---|
| Amazon B07R39RSRZ, 12 V 6 W food-grade brushless submersible (the `wiring-plan-v2.md` pick) | 12 V DC, 500 mA maximum, 6 W, 2 L/min, rated for 24-hour duty, water 0-65 °C, inlet about 9.8 mm, outlet about 6.8 mm, 64 g; **no head or lift figure** **(owner, 7 Dec)** | Meets the current and duty spec; the outlet is a stretch fit in 1/4 in ID tube. Whether it still gives 0.8 L/min at 0.4 m lift is the bench test | about $12 (**GUESS**) |
| ROTEK D01VP via IBSPOT ([ibspot.com](https://ibspot.com/products/food-grade-mini-centrifugal-pump-with-brushless-dc-motor-housing-d01vp-12vdc-2-5l-min-or-1mws)) | 12 V DC (8-14 V), 0.37 A, 2.5 L/min at 0 m, 1.0 m maximum head, "can be used permanently submerged" (IP65), food grade, 6.5 mm outlet nozzle | Meets the spec on paper: roughly 1.5 L/min at 0.4 m if the curve is straight (**GUESS**). Page partly read: confirm brand, model and dimensions; ships from Germany | $116.39 + $11.99 shipping (7 Dec) |

Fallback from `water-system-v0.5.md`: an external self-priming 12 V diaphragm pump beside the tub.

### Float switches (13)

LSLL-100, LSL-100, four per tower (LSL-x01, LSL-x02, LSH-x01, LSHH-x01) and the drip-tray floats
TF-A, TF-B, TF-S.

Must meet: reed float rated at least 0.5 A and 10 W at 12 V DC (the service lights run straight
through LSL-x01, up to 0.3 A); the switching sense can be set (closed wet or closed dry), usually
by flipping the float; vertical mounting on a stem through a ~10 mm hole in the jar lid; small
enough that four fit in a 95 mm lid with 5 mm clearance around each float's travel.

| Candidate | What is known | Fit | Price |
|---|---|---|---|
| Amazon B0DW8TT9LM float switch 10-pack, 12/24 V (the `wiring-plan-v2.md` pick), 2 packs | 10 W, 0.5 A switching, 1 A carry, 110 V DC; contact resistance given as "100 OHM" maximum **(owner, 7 Dec)** | Ratings meet the spec. 100 ohm is probably 100 milliohm: measure on arrival, because 100 ohm in series would starve a relay coil. Body size, thread and reversibility not listed: check on arrival | about $12 a pack (**GUESS**) |
| Littelfuse (Hamlin) 59630 series, DigiKey (datasheet 59630, rev. 04/29/19) | M8 x 1.25 thread with nut; float 23.7 mm diameter, body about 43.7 mm long; type 1 (NO) and type 4 (NC): 10 W, 200 V DC, 0.5 A switching, 1.2 A carry, 0.2 ohm; 300 mm 24 AWG leads. The datasheet does not describe flipping the float, so **order the sense** | Meets the spec with a datasheet. The body is short, so it screws by its M8 thread into the printed stem sleeve `water-system-v0.5.md` already calls for, with the leads up the sleeve. Check the four 23.7 mm floats, standpipe and inlet on the 1:1 lid template; the whole tree must pass the jar neck | $8.69 each at DigiKey **(owner, 7 Dec)**; 13 = about $113 |

If the 59630 is chosen, order by the sense each float needs (from `wiring-plan-v2.md` and
`click-wiring-v0.1.md`):

| Order code | Contacts | Qty | Floats |
|---|---|---|---|
| 59630-1-T-02-A | NO: closed when the float is up (wet) | 6 | LSLL-100, LSL-100, LSL-201, LSL-301, LSH-201, LSH-301 |
| 59630-4-T-02-A | NC: closed when the float is down (dry) | 7 | LSL-202, LSL-302 (lamp on below fill start), LSHH-201, LSHH-301, TF-A, TF-B, TF-S |

One or two spares of each are worth having. A drip-tray float needs enough water depth in the tray
to lift its float about 5 mm (datasheet activation figure): mount it through the tray floor or on a
low bracket.

### Flow sensor FT-101 (1)

Must meet: hall-effect pulse output; range covering 0.8 L/min; runs on 12 V (otherwise add a
5 V regulator); about 5,880 pulses per litre, which matches the FT101_K default of 17 mL per 100
pulses (HR 1056); barbs that fit 1/4 in ID tube.

| Candidate | What the page says | Fit | Price |
|---|---|---|---|
| uxcell YF-S401, 1/4 in, 0.3-6 L/min (Amazon B07WDCTY7D, the `wiring-plan-v2.md` pick) | Not readable | Supply voltage to confirm on the listing | about $8 (**GUESS**) |
| DFRobot SEN0216 ([wiki](https://wiki.dfrobot.com/SEN0216)), sold by DFRobot and DigiKey | It is a YF-S401: 0.3-6 L/min, **5-12 V**, "1L = 5880 square waves", 15 mA, barbs 4 mm ID / 7 mm OD (1/8 in) | Meets the spec. The 7 mm barb is a stretch fit in 1/4 in (6.35 mm) ID tube. Powered from 12 V, the pulse output swings close to 12 V, which suits the PC817 input with its 1k resistor | not read |

### 12 V supply (1)

Must meet: 12 V DC, at least 10 A (worst case about 7.4 A); UL listed; a desktop brick with a
mains cord or IEC inlet, because mains stays in wall adapters (an open-frame supply with screw
terminals for mains in the panel breaks that rule).

| Candidate | What the page says | Fit | Price |
|---|---|---|---|
| BINZET 12 V 10 A adapter (Amazon B00Z9X4GLW, the `wiring-plan-v2.md` pick) | The listing says it is UL listed **(owner, 7 Dec)** | Meets the spec; worst case uses 74 % of it | about $20 (**GUESS**) |
| Mean Well GST160A12-R7B ([datasheet](https://www.meanwell.com/Upload/PDF/GST160A/GST160A-SPEC.PDF)), sold by Jameco, DigiKey, Mouser | 12 V, 0-11.5 A; UL 62368-1; IEC320-C14 inlet; standard output plug R7B (4-pin DIN). A barrel plug is only a custom order | Meets the spec with margin. Needs a C13 mains cord. Cut the R7B plug and land the leads on the panel terminal block, or buy a mating 4-pin DIN jack | $52.40, 735 in stock **(owner, 7 Dec)** |

### Hand-Off-Auto switch HS-101 (1)

Must meet: DPDT; HAND springs back to OFF and AUTO stays (an (ON)-OFF-ON switch, which is an
ON-OFF-(ON) switch mounted with the momentary side as HAND); pole A carries the pump current at
12 V DC (rate it for at least 3 A DC); pole B switches 24 V signals to X001 and X002. Not
ON-OFF-ON (HAND would stay on) and not (ON)-OFF-(ON) (AUTO would spring back).

- **C&K 7207SYZQE** ($18.51 at DigiKey, **none in stock** **(owner, 7 Dec)**), built from the C&K
  7000 series datasheet's ordering code (the same pattern as
  its example 7201SYZQE): 7207 = DP On-Off-Mom., S = standard bat lever 0.420 in, Y = threaded
  keyway bushing 0.350 in (nuts supplied), Z = solder lugs, Q = silver contacts rated 5 A at
  120 V AC or 28 V DC, E = epoxy seal. Mount it with the momentary position (3) as HAND.
- **Substitutes that also meet the spec.** Any C&K 7207 with Z (solder lug) terminations and Q or G
  contacts, with whatever actuator and bushing is in stock (for example 7207SHZQE or 7207MYZQE). The
  datasheet does not offer S or R contacts with Z, and B (gold) contacts are rated 0.4 VA, too low
  for the pump. From another maker, filter DigiKey toggle switches by: DPDT, On-Off-Mom,
  solder lug, panel mount, at least 3 A at 28 V DC (silver contacts), in stock. E-Switch's 100 series
  is one such family (DPDT, solder lug, silver contacts 5 A at 28 V DC per distributor listings);
  its On-Off-Mom function code was not confirmed.
- A 22 mm industrial selector would look better on the panel. AutomationDirect's 3-position
  selectors found are spring return from both sides or maintained, not one of each. Rockwell's
  800F range has "spring return from left" versions at a much higher price.

### Emergency stop (1)

Must meet: 22 mm; twist to release; one NC contact in the K1 chain.

- Primary: uxcell 22 mm mushroom E-stop, 1NO 1NC (Amazon B008ZY5OZO), about $9 (**GUESS**).
- Checked: **AutomationDirect GCX1131** ([page](https://www.automationdirect.com/pn/GCX1131)):
  twist-to-release, (1) N.C. contact, 40 mm red mushroom, IP65, UL recognised, $17.50 (7 Dec),
  backordered until 10 Dec 2026.

### Pilot lamps XA-100, XL-203, XL-303 (3)

Must meet: 22 mm LED pilot light rated **12 V DC**.

- Primary: Alpinetech L22 12 V DC LED pilot light 2-pack (Amazon B00HU06PIY), two packs.
- AutomationDirect's GCX 22 mm LED pilot lights come in 24 V and 120 V models
  ([selection guide](https://cdn.automationdirect.com/static/specs/adcpilotselection.pdf), seen in a
  search result, guide not opened), so they do not suit these 12 V circuits.
- Check on the bench: `wiring-plan-v2.md` puts a 1k resistor in series with XL-x03. A lamp already
  rated for 12 V will be dim through it. Test it, and drop the resistor if needed.

### Service-light MOSFETs (2)

Must meet: N-channel, logic level, fully on at the ~3.8 V gate the 10k/4.7k divider gives from
12 V, switching up to 0.3 A.

- Primary: IRLZ44N. Buy genuine Infineon IRLZ44NPBF from DigiKey or Mouser rather than the Amazon
  10-pack (counterfeit IRF parts are not logic level).
- Checked: **Adafruit IRLB8721** ([page](https://www.adafruit.com/product/355)): 30 V, 62 A,
  threshold under 2.5 V, TO-220, $2.25 (7 Dec), out of stock that day.

### Board-down switch ZS-001 (1, plus spares)

Must meet: lever or roller microswitch; carries the K1 coil current (about 0.15 A) at 12 V DC.

- Primary: HiLetgo KW12-3 roller lever 10-pack (Amazon B07X142VGC).
- Checked: **Adafruit 819** roller lever micro switch ([page](https://www.adafruit.com/products/819)):
  common, NO and NC terminals; Adafruit recommends 30 V DC and 250 mA maximum (enough for the K1
  coil); $1.95 (7 Dec), in stock.

### Tower jars (2, plus 1 spare)

Must meet: clear PET or PP, not glass; screw lid that takes the four floats and the inlet; about
95 mm inside diameter and 140 mm inside height; a flat floor for two bulkheads about 55 mm apart.

- Checked: **Cary Company 30WP33** ([page](https://www.thecarycompany.com/plastic-wide-mouth-jar-30wp33)):
  32 oz clear PET wide-mouth jar, 89-400 neck, 3.858 in (98 mm) diameter x 5.75 in (146 mm) tall,
  $1.14 each (7 Dec). Caps are sold separately (89-400, for example 67W8WR). The page describes "a
  slightly rounded shoulder and base": check that the floor is flat enough for both bulkheads.
- WebstaurantStore 500PJR32CS is a similar PET jar but comes only as a case of 88.

### Tower bulkheads (2 per tower)

Must meet: watertight through a flat PET floor with a gasket; outlet flush with the floor; overflow
standpipe rising to 125 mm; holes small enough for two about 55 mm apart in a 95 mm floor.

- Checked: **U.S. Plastic push-to-connect bulkhead connectors** (Parker, black polypropylene),
  chosen by tube OD: 3/8 in OD tube for the outlet (item 29453) and 1/2 in OD for the overflow
  standpipe and tube (item 29457). The 1/4 in size (29451) is $4.79 (7 Dec), needs a 21/32 in hole
  and takes panels up to 3/8 in; hole sizes and prices for 29453 and 29457 were not shown. The
  page notes that some vinyl tubing needs a tube support insert.
- Also checked, over budget: U.S. Plastic gray PVC tank adapters, 1/4 in FNPT (81829, 1-1/16 in
  hole) and 3/8 in FNPT (81830, 1-3/16 in hole), $35.72 each (7 Dec).

### Needle valves HV-101, HV-203, HV-303 (3)

Must meet: inline, finely adjustable from about 0.1 to 1 L/min of water at under 1 psi; barbs for
1/4 in ID tube, or a thread with barb adapters.

- Not suitable: DripWorks 1/4 in micro-flow valve (fits 0.170 in ID drip tubing, not 1/4 in ID).
- Checked: McMaster-Carr 2359K22 chrome-plated brass laboratory needle valve, 3/8 in NPT male
  inlet, barbed outlet for 1/4 to 1/2 in ID hose (price not shown). It needs a 3/8 in NPT to
  1/4 in barb adapter on the inlet.
- Still open: a cheaper plastic needle valve with 1/4 in barbs on both ends (to confirm).

## Full list

Est. = an estimate (**GUESS**, mostly from `wiring-plan-v2.md`) unless marked (7 Dec). Quantities follow
`wiring-plan-v2.md` and `click-wiring-v0.1.md`.

### Controllers, network and power

| Part | Qty | Must meet | Where | Est. |
|---|---|---|---|---|
| CLICK PLUS kit (C2-01CPU, C2-08DR-6V, C0-08CDR, C0-08SIM, 24 V wall adapter) | 3 | As donated. Check each adapter's output is isolated from mains earth before tying the 0 V buses | Donated | $0 |
| atolla ZH-301 USB hub with Ethernet (programming) | 1 | | On hand (**GUESS**) | $0 |
| EdgeRouter X, Ubiquiti switch | 2 + 1 | Switch model, port count and mirroring still to confirm (IP plan) | On hand | $0 |
| 12 V supply, 10 A or more | 1 | See 12 V supply | See 12 V supply | $20-52 |
| C13 mains cord | 1 | Only for an IEC-inlet supply such as the GST160A12 | Any | $5 |
| GFCI power strip or plug-in GFCI adapter | 1 | UL listed | Hardware store (none on hand) | $20 |

### Protection and relays

| Part | Qty | Must meet | Where | Est. |
|---|---|---|---|---|
| ATC/ATO blade fuses | 13 + spares | F1 10 A; F2 3 A; F4, F5 5 A; Fa, Fb 2 A x 2 towers; F3, F6, F7, Fc x 2: 1 A. F7 depends on audit item F1 (PR #6) | Any auto parts store; a mixed kit | $5 |
| 6-way blade fuse block for F2-F7 in the panel | 1 | 12 V DC, ATC/ATO, a cover | Blue Sea 5025 (checked: 6 circuits, 30 A each, 32 V DC, ATO/ATC, negative bus, cover; $52.36 at Fisheries Supply (7 Dec), page unclear whether per block), or a generic 6-way block | $15-52 |
| Inline ATC fuse holders | 7 | F1 at the supply (rated 10 A) and Fa, Fb, Fc at each tower | Amazon B0B4JW94TK 5-pack x 2 | $10 |
| 12 V automotive relays with sockets | 11 | K1, K-FD, KP-101, K-201, K-301, K-HAND-A, K-HAND-B, KV-201, KV-202, KV-301, KV-302. 12 V DC coil drawing 0.2 A or less (floats and the PLC relays drive them); contacts 5 A or more. A relay with a built-in diode needs its coil polarity observed | Nilight 50003R 5-pack with sockets x 3 (Amazon B0748F1JK4), or any auto parts store with pigtail sockets | $27 |
| 1N4007 diodes | 18 | Across 11 relay coils, 4 valves, the pump, plus D-FD at each tower | Pack of 25 or more | $3 |
| 1N5408 diode | 1 | D-HAND (3 A) | Any | $1 |
| Resistors, 1/4 W | 10k x 12, 4.7k x 2, 100k x 2, 1k x 3 | Five 10k/10k dividers (PLC-100 AD1, each tower AD1 and AD2), the service-light gate dividers, PC817 input, XL-x03 | Assortment kit | $5 |
| Service-light MOSFETs | 2 | See MOSFETs | See MOSFETs | $3 |
| PC817 4-channel input module | 1 | Input rated up to 30 V; one channel used, for FT-101. May become unnecessary if FT-101 moves to the high-speed counter wiring (audit item R2) | Alinan PC817 4-pack (Amazon B09ZH6D7CQ) | $5 |

### Field devices

| Part | Qty | Must meet | Where | Est. |
|---|---|---|---|---|
| Solenoid valves | 4 | See Valves | See Valves | $44-160 |
| Pump P-101 | 1 | See Pump | See Pump | $12 |
| Float switches | 13 | See Float switches | See Float switches | $24-113 |
| Flow sensor FT-101 | 1 | See Flow sensor | See Flow sensor | $8 |
| HOA switch HS-101 | 1 | See HOA | See HOA | $6 |
| E-stop | 1 | See E-stop | See E-stop | $9-18 |
| Pilot lamps XA-100, XL-203, XL-303 | 3 | See Pilot lamps | See Pilot lamps | $7 |
| Horn XA-101 (optional) | 1 | 12 V DC buzzer under 1 A (Y003 is a 1 A relay); keep it quiet indoors | Any | $5 |
| Board-down switch ZS-001 | 1 + spares | See Board-down switch | See Board-down switch | $3 |
| Service-light LEDs | 2 strings | 12 V, each string under 0.3 A (it runs straight through LSL-x01). Coordinate with the lights Pi (open item in `wiring-plan-v2.md`) | Any | $6 |

### Plumbing and vessels

| Part | Qty | Must meet | Where | Est. |
|---|---|---|---|---|
| Tower jars with caps | 2 + 1 spare | See Tower jars | Cary Company 30WP33 | $6 |
| Reservoir tub with lid | 1 | Clear, about 40 x 30 x 10 cm, holds 8.9 L or more | Target, Walmart | $10 |
| Drip trays | 3 | Fit under a 100 x 80 mm valve house, and under the sleeve exit | Food containers | $6 |
| Bulkhead connectors | 2 per tower | See Tower bulkheads | U.S. Plastic 29453, 29457 | $20 |
| Clear vinyl tube, 1/4 in ID x 3/8 in OD | about 15 m (50 ft roll) | Fill main, returns | Rollerflex 50 ft (Amazon B07D9DJZCX), or a hardware store by the foot | $15 |
| Clear vinyl tube, 1/2 in OD (overflows) | about 3 m | `water-system-v0.5.md` asks for at least 10 mm ID on the overflow, but 1/2 in OD tube is usually 3/8 in (9.5 mm) ID: confirm, or use 5/8 in OD | Hardware store | $5 |
| Valve thread adapters | 8 | 1/4 in male thread to barb for 1/4 in ID tube, matching the valve thread (NPT or G) | Hardware store, U.S. Plastic | $10 |
| Barbed tee, 1/4 in ID | 1 + spare | Splits the fill main at the pump stand | Hardware store | $2 |
| Needle valves | 3 | See Needle valves | See Needle valves | $15 |
| Flexible conduit sleeve, 25 mm | about 2 m (**GUESS**) | Holds the return and overflow tubes under the board | Hardware store | $6 |
| 100 % silicone sealant, rubber grommets, threaded rod for the float stems | 1 lot | Silicone without mildewcide near the water; rod to suit the float thread | Hardware store | $10 |

### Cable and wire

| Part | Qty | Must meet | Where | Est. |
|---|---|---|---|---|
| 4-core 18 AWG stranded (W-A, W-B) | about 5 m | Stranded: it crosses the hinge | West Penn 3244 25 ft (Amazon B001N4EZVC), or any 18/4 | $12 |
| 2-core 22 AWG stranded (W-KA, W-KB) | about 9 m | Stranded | Any | $6 |
| 8-core 24 AWG stranded (float cables) | about 2 m | One per tower | Any | $5 |
| Cat5e, stranded (W-CA, W-CB) | about 6 m | **Stranded**, because it crosses the hinge; solid cable cracks. Cutting stranded patch cables is fine | Any patch cable labelled stranded | $6 |
| Cat5e patch cords, PLC to switch | 3 + spare | | Any | $8 |
| Hookup wire 18 and 22 AWG stranded, ferrules | 1 lot | Ferrules on stranded wire in screw terminals | Any | $10 |
| Ferrule crimper | 1 | Square or hex crimp for 22-18 AWG ferrules | Any (none on hand) | $20 |

### Panel, enclosures and printing

| Part | Qty | Must meet | Where | Est. |
|---|---|---|---|---|
| Panel enclosure, 35 mm DIN rail, DIN terminal blocks | 1 lot | About 40 x 30 x 10 cm (**GUESS**: check the CLICK module depth before buying) | AutomationDirect, or any electrical supplier | $20 |
| ASA filament, 1.75 mm, 1 kg | 1 | ASA, not PLA or PETG (coil heat). Print in an enclosed, ventilated printer: some teammates have printers, whether one is enclosed is open | Polymaker, Prusament, or similar | $22 |

## Not needed for the CLICK build

From `wiring-plan-v2.md`: the three ESP32 DevKitC, three buck converters, three 2-channel relay
boards, two of the three PC817 modules, the Local/Remote switch (now SIM toggle 1), the W5500
modules, the Raspberry Pi, the BZX55C3V6 zeners, the 1N4148 diodes and the 33k resistors (all
for the ESP32 inputs).

## Cost

The baseline with the `wiring-plan-v2.md` picks stays at about **$306** (**GUESS**,
`click-wiring-v0.1.md`). Choosing the checked alternatives changes it per line: the U.S. Solid
valves add about $8 over the Amazon pick, the GCX1131 E-stop about $9, a Blue Sea fuse block up to
about $50, the Mean Well supply about $37 with its cord, the Littelfuse floats about $89, and the
ROTEK pump about $116. The GFCI strip and a ferrule crimper (about $40 together, none on hand) were
not in the earlier estimate. A spare valve and a spare pump for the bench are worth budgeting.

## Open items

- [ ] Valves: bench-test both stage-1 valves (flow at gravity head, coil and cover temperature
      after 30 minutes). If neither passes, test the Tameson ST-DA.
- [ ] Pump: flow at 0.4 m lift (the listing gives no head figure) and priming at 35 mm.
- [ ] Floats: choose the Amazon packs or the 59630. If Amazon, measure contact resistance and
      check body size, thread and reversibility on arrival.
- [ ] HOA: 7207SYZQE is out of stock; pick an in-stock substitute (see HOA).
- [ ] Fill flow target: `water-system-v0.5.md` gives HV-101 as about 0.8 L/min (jar towers) and
      about 1.5 L/min (hydraulics). The valve estimate suggests 0.5-0.6 L/min is what the
      fill path can reach: set the target from the bench result.
- [ ] A plastic needle valve with 1/4 in barbs on both ends.
- [ ] Overflow tube inside diameter (at least 10 mm, or 3/8 in?).
- [ ] XL-x03 series resistor with a 12 V-rated lamp.
- [ ] An enclosed printer for ASA: ask the team.
- [ ] Panel enclosure size against the CLICK module depth.

## Sources (read 7 Dec 2026)

- Littelfuse 59630 float sensor datasheet, revised 04/29/19:
  https://www.littelfuse.com/assetdocs/littelfuse-reed-sensors-59630-datasheet?assetguid=5A4508E7-A619-4F55-B47A-4E5CC178E8D8
- C&K 7000 series toggle switch datasheet (ordering code, switch functions, contact materials):
  https://www.littelfuse.com/assetdocs/littelfuse-c-k-toggle-7000-series-datasheet?assetguid=fed01bc6-88d0-4bda-b896-13c98cf9e90e
- Amazon listings B0D8XT47B2, B07R39RSRZ, B0DW8TT9LM, B00Z9X4GLW and the DigiKey and Mouser
  prices: read by the owner, 7 Dec 2026

- U.S. Solid 1/4 in nylon NC valve: https://ussolid.com/products/u-s-solid-electric-solenoid-valve-1-4-12v-dc-solenoid-valve-plastic-nylon-body-normally-closed-nbr-seal-html
- Tameson ST-DA 1/4 in nylon EPDM 12 V DC: https://tameson.com/products/st-da014n030e-012dc-solenoid-valve-2way-014inch-nylon-0-8bar-epdm
- ROTEK D01VP pump (IBSPOT): https://ibspot.com/products/food-grade-mini-centrifugal-pump-with-brushless-dc-motor-housing-d01vp-12vdc-2-5l-min-or-1mws
- DFRobot SEN0216: https://wiki.dfrobot.com/SEN0216
- Mean Well GST160A datasheet: https://www.meanwell.com/Upload/PDF/GST160A/GST160A-SPEC.PDF
- AutomationDirect GCX1131: https://www.automationdirect.com/pn/GCX1131
- AutomationDirect GCX/ECX pilot device selection guide: https://cdn.automationdirect.com/static/specs/adcpilotselection.pdf (search result; 24 V and 120 V LED models)
- Adafruit 819 micro switch: https://www.adafruit.com/products/819
- Adafruit 355 IRLB8721: https://www.adafruit.com/product/355
- Cary Company 30WP33 jar: https://www.thecarycompany.com/plastic-wide-mouth-jar-30wp33
- WebstaurantStore 500PJR32CS jar: https://www.webstaurantstore.com/32-oz-round-pet-plastic-jar-case/500PJR32CS.html
- U.S. Plastic 81829 tank adapter: https://www.usplastic.com/catalog/item.aspx?itemid=81829
- U.S. Plastic 29451 bulkhead connector: https://www.usplastic.com/catalog/item.aspx?itemid=29451
- DripWorks micro-flow valve: https://www.dripworks.com/1-4-micro-flow-valve-barbed
- McMaster-Carr 2359K22: https://www.mcmaster.com/product/2359K22/
- Blue Sea 5025 (Fisheries Supply): https://www.fisheriessupply.com/blue-sea-systems-st-blade-fuse-blocks

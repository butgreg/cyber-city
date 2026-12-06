# Cyber City concept

## Design choices behind the list

- Two Pis: one is the "water plant" PLC and one is the "substation" PLC, on separate addresses. Each runs OpenPLC or a small Python Modbus server. Two hosts give the network something to segment and monitor, and each can be presented as its own facility.
- Presenter's laptop: it acts as the HMI and the monitoring station (the IT side), so no extra PC is needed. A mirror port on the switch feeds the monitoring VM.
- Low voltage only: 12V for the pump, valve and lights, and 5V for logic. Mains power only touches the wall adapters.

## Parts list

┌───────────────────────────────────────────────────────────────────────────────────────────────────────┬─────┬────────────┐
│                                                 Item                                                  │ Qty │ Est. cost  │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Network and compute                                                                                   │     │            │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Raspberry Pi (4 or 5, 2GB is enough) with PSU and case                                                │ 2   │ $130       │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ microSD cards, 32GB                                                                                   │ 2   │ $16        │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Managed 8-port switch with port mirroring (e.g. TP-Link TL-SG108E)                                    │ 1   │ $30        │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Small OpenWrt travel router as the IT/OT firewall (e.g. GL.iNet Mango; Beryl AX costs about $50 more) │ 1   │ $30        │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Short Ethernet patch cables                                                                           │ 5   │ $10        │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Water process                                                                                         │     │            │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Small food-safe containers, one upper and one lower tank                                              │ 2   │ $10        │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ 12V submersible pump                                                                                  │ 1   │ $12        │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ 12V normally-closed solenoid valve                                                                    │ 1   │ $12        │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Float switches, for high and low level and as the hardware safety backstop                            │ 3   │ $10        │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Waterproof ultrasonic level sensor (JSN-SR04T)                                                        │ 1   │ $9         │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Flow sensor (YF-S201)                                                                                 │ 1   │ $8         │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Tubing, barbed fittings and clamps                                                                    │ 1   │ $10        │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Power process                                                                                         │     │            │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ 5V relay boards with optocouplers, 8-channel: one for water, one for breakers                         │ 2   │ $20        │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ LEDs or 12V LED strip for the building and feeder lights                                              │ 1   │ $12        │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Power, wiring and safety                                                                              │     │            │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ 12V 5A DC supply                                                                                      │ 1   │ $12        │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Terminal blocks, wire, inline fuse, project box                                                       │ 1   │ $25        │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Drip tray to contain spills                                                                           │ 1   │ $8         │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Alarm beacon or buzzer, for a visible and audible alarm                                               │ 1   │ $12        │
├───────────────────────────────────────────────────────────────────────────────────────────────────────┼─────┼────────────┤
│ Total                                                                                                 │     │ about $376 │
└───────────────────────────────────────────────────────────────────────────────────────────────────────┴─────┴────────────┘

That leaves roughly $25 of cushion. If it runs over, make the second Pi an ESP32 (about $8) and use the travel router instead of a managed switch. That saves about $50 but drops the mirror port for monitoring, so the switch stays in the plan.

## Things to check before ordering

- Old kit: check whether the buildings, track, pfSense box, Ubiquiti switch and Windows machine from the old design are still available. Reusing them could free $60-$100 for a 7" touchscreen HMI or a rail control board.
- Laptop capacity: if monitoring runs on the presenter laptop, 16GB of RAM or more helps for Security Onion or an ELK VM. On a smaller laptop, use a lighter Zeek plus Suricata setup. A used mini PC for around $100 is a later upgrade.
- Pi 5 versus Pi 4: a Pi 4 2GB is plenty for this and usually cheaper. Check stock and price before choosing.
- Safety: use a GFCI power strip, and mount the electronics above or away from the water trays.

Next steps: the wiring plan, the code for the water and substation simulators, and the HMI screen. PLC logic options are OpenPLC or Python: Python is easier to modify, and OpenPLC looks closer to real equipment. (Decided later: OpenPLC, then on 6 Dec 2026 three donated CLICK PLUS PLCs; see `water/plc/TAG_MAP.md`.)

## Concept

The model is a miniature town where a cyber incident has a visible consequence and visitors can watch the recovery. With an under-$300 budget, no spare equipment, and a guided presentation format, the first builds are a working water station and a simulated electrical substation.

The layout has room for both beside the buildings, and the railroad gives a natural expansion path.

These are the strongest examples:

| Demonstration | What gets built | What the audience sees during an incident | Discussion it supports |
|---|---|---|---|
| Water storage and distribution | Clear tank, reservoir, small pump, tubing, level sensors, and local Auto/Off/Manual switch | An unauthorized command stops the pump, or the screen reports “normal” while the actual level falls | Remote access, unauthorized control, misleading telemetry, independent alarms |
| Electrical substation | Model transformer enclosure, LEDs representing feeders, and low-voltage switching for building lights | One neighborhood loses power; the water pump also stops because it depends on that feeder | IT-to-OT access paths, command authorization, dependencies, restoration priorities |
| Wastewater lift station | Collection container, pump, high-level alarm, and return reservoir | Pump operation is interrupted while incoming water continues; a separate alarm catches the rising level | Alarm suppression, communications failures, local autonomous control |
| Oil storage or pipeline station | Two containers, water representing product, transfer pump, and simulated pressure readings | A valve command changes, reported inventory disagrees with transferred volume, or a pressure alarm appears | Sensor integrity, inventory reconciliation, shutdown logic |
| Railroad crossing | Trackside train sensor, flashing LEDs, servo-operated gate, and crossing controller | The dispatch screen loses communications while the local crossing continues operating; a separate scenario shows faulty commands being rejected | Local interlocks, availability, remote supervision versus local protection |
| Hospital or essential building | Building lights, small fan, and a simulated backup-power controller | Utility power fails; selected essential loads recover while other buildings stay dark | Building automation, backup power, recovery priorities, third-party access |

These would be simplified teaching models. For example, the substation’s protection logic and the railroad’s signaling would be simulated rather than reproducing certified utility or railway systems.

The water station is the best first build.

Use a small transparent tank above a catch reservoir. A pump fills the tank, and an adjustable gravity return represents town water demand.

Normal operation would be:

- Low level starts the pump.
- High level stops it.
- The operator screen shows level, pump status, operating mode, alarms, and a short trend.
- A physical switch gives the presenter local control.
- A separate high-high level switch interrupts the pump’s enable circuit independently of the demonstration software.

A small peristaltic pump is one practical option: the liquid stays inside its tubing. For a current price reference, Adafruit lists a 12 V peristaltic pump at $24.95. Its flow rate and lift would determine the tank size.

On this set, the tank and reservoir go on a removable tray in the open area left of the buildings. Put the simulated substation behind the town and add LEDs inside several buildings. Keep the electronics above the tray, with only low-voltage DC wiring on the model.

The PLC imitation can be written in-house. It needs real control behavior: inputs, outputs, operating modes, timers, interlocks, and defined behavior when communications disappear.

A practical software arrangement is:

Operator screen ↔ Software controller ↔ USB-connected ESP32
                                              ↕
                                  Sensors, pump driver, lights

The operator screen and controller should run separately to demonstrate that losing the screen does not automatically stop local control.

For software:

- Python can implement the controller and presentation scenarios.
- PyModbus can give the controller a Modbus interface, to demonstrate industrial communications and inspect traffic. Its project includes a Modbus simulator.
- OpenPLC is an alternative that gives recognizable ladder logic or Structured Text. Its runtime executes PLC programs on ordinary computing hardware.

The initial plan was Python, with simple physical inputs and outputs (since replaced by OpenPLC, and then by CLICK PLUS PLCs). A MOSFET or appropriately rated relay driver would switch the pump; the microcontroller pin would only provide the control signal.

A starting budget could look like this. These are planning allowances, not a verified shopping cart:

| Item | Allowance |
|---|---:|
| Used laptop with charger for software and operator display | $100 |
| ESP32 development board and USB cable | $20 |
| Pump, tubing, containers, and level switches | $65 |
| Pump driver, DC supply, fuse, switches, wiring | $40 |
| Building LEDs and simulated substation | $15 |
| Tray and mounting materials | $15 |
| Shipping, tax, and contingency | $40 |
| Target total | $295 |

That budget depends heavily on finding a suitable used laptop. Defer train motor control, flow meters, and extra pumps until the first demonstration works reliably.

For a guided presentation, build a presenter console with repeatable scenarios:

1. Normal operation: Show the tank maintaining its level and the town receiving service.
2. Unauthorized control: Trigger a simulated vendor-account compromise that stops the pump. Show the command and its consequence.
3. Misleading display: Freeze the displayed level while the physical level changes. Let visitors compare the screen with the transparent tank.
4. Loss of supervision: Disconnect the operator screen. Demonstrate continued automatic operation and a clear communications alarm.
5. Recovery: Revoke remote control, select local operation, restore the known-good configuration, and verify the physical process.

Use scripted incident injection on the isolated demonstration system so every presentation is repeatable. Exposed operator interfaces and weak remote access are directly relevant topics: EPA and CISA identify internet-exposed HMIs as a risk to water systems.

The strongest combined story would be: a compromised remote account interrupts a simulated electrical feeder, the water station loses pumping, stored water keeps service running briefly, and local controls support recovery. That gives people across sectors something concrete to discuss: access, detection, dependencies, and continuity of operations.

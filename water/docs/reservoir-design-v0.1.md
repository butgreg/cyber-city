# Reservoir and distribution tank design (draft v0.1)

> Earlier draft, kept for history. The current design is `water-system-v0.5.md`; the controller is now three CLICK PLUS PLCs (`../plc/TAG_MAP.md`).

Status: proposal for discussion. Nothing in the code has changed yet.

Goal: grow the single-tank station into a small distribution system with one main
reservoir and two distribution tanks, each storing water for one sector of Cyber City.
It still has to fit on the model's tray, run on 12 V, and stay inside the budget.

## 1. How a real system is laid out (what we are imitating)

```
 Treatment / source ──► MAIN RESERVOIR (ground storage) ──► HIGH-SERVICE PUMP STATION
                                                                    │  transmission main
                                              ┌─────────────────────┴─────────────────────┐
                                              ▼                                           ▼
                                  ALTITUDE / CONTROL VALVE                      ALTITUDE / CONTROL VALVE
                                              ▼                                           ▼
                                  SECTOR A TANK (elevated)                     SECTOR B TANK (elevated)
                                              ▼                                           ▼
                                  Sector A customers (gravity)                 Sector B customers (gravity)
```

Real-world points worth copying:

- **Ground reservoir vs. distribution tanks.** The main reservoir is big, at ground level, next to
  the pump station. The distribution tanks are elevated and remote. Their height sets the pressure
  in their sector, so customers are fed by gravity even when the pumps are off.
- **Remote tanks have no pumps.** The pump station fills them. Each tank has a control valve
  (an altitude valve, or a motorized valve opened on a "call for water") and level telemetry.
- **Telemetry is the weak link.** Remote tank sites talk to the pump station over radio, cellular or
  leased line through an RTU, polled every few seconds or minutes. The pump station decides when to
  pump from levels it reads remotely. If the level is wrong or missing, it pumps wrong. That is the
  core of the cyber story.
- **Storage is split into bands** (AWWA M32 / Ten States Standards terms):
  - operational (equalization) storage at the top, cycled every day;
  - fire reserve below that;
  - emergency storage at the bottom.
  Operators try never to dip into the fire and emergency bands.
- **Every tank has an overflow and a vent.** The overflow returns to a drain, so a failed valve
  spills instead of bursting anything. Here it also keeps water away from the electronics.
- **Water age.** Tanks have to turn over, or the chlorine residual decays. Operators cycle the levels
  on purpose. The HMI can show this as a calculated value, with no extra sensor.
- **Lead/lag and priority.** When two zones call for water at once, the utility decides which fills
  first. A critical sector, for example the hospital, usually wins.

## 2. Proposed model layout

```
   Upper tier (~35 cm)          [ TANK A  - Sector A ]        [ TANK B  - Sector B ]
                                   LT-201  HH float              LT-301  HH float
                                   overflow ──┐                  overflow ──┐
                                      ▲  │    │                     ▲  │    │
                         XV-201 (fill)│  │FV-202 (demand)  XV-301   │  │FV-302 (demand)
                                      │  ▼    │                     │  ▼    │
                                      │  └────┼─────────┐           │  └────┼──────┐
   Pump header      P-101 ──► tee ────┘       │         │  ─────────┘       │      │
        ▲                     └───────────────┼─────────┼───────────────────┘      │
        │                                     ▼         ▼                          ▼
   Lower tier          [ MAIN RESERVOIR  (ground storage + return sump) ]  LT-101, LSL-101
```

- **One pump, two fill valves (recommended).** P-101 lifts from the main reservoir into a tee. A
  normally-closed 12 V solenoid on each branch (XV-201, XV-301) plays the altitude valve. This is how
  a single pump station feeds two zones, and it costs one valve instead of a second pump.
- **Demand by gravity.** Each tank drains back to the main reservoir through a needle valve (the
  fixed base demand) plus a solenoid or servo pinch valve (FV-202/302). The presenter or the
  scenario script switches the solenoid or pinch valve for high demand or a main break. The water
  loop stays closed, so no refilling during a show.
- **Overflows.** Each tank has an overflow tube from just above HH back to the main reservoir. This
  is the passive, last-ditch safety layer, behind the HH float relay.
- **Separate HH float per tank**, hard-wired in series with that tank's fill valve (and with the
  pump enable through a "both closed" contact, see 4). This keeps the existing software-independent
  backstop.

### Sizing (closed loop, from the current GUESS numbers)

| Item | Value | Note |
|---|---|---|
| Each distribution tank | ~2.3 L, ~120 mm working depth | same as today's tank |
| Pump | ~1.5 L/min at ~35 cm lift | with one valve open; both open splits the flow |
| Operating band 30-80 % | ~1.15 L per tank, ~45 s to refill against light demand | lively enough for a demo |
| Main reservoir | **at least 7-8 L** | must hold both tanks' full volume + pump submergence + margin, so draining both tanks never overflows it and filling both never runs the pump dry |
| Water in loop | ~5.5 L | both tanks at ~50 % plus reservoir at its low working level |

The main reservoir is the sizing constraint: it is also the drain for everything above it.

## 3. Instruments and I/O

| Tag | Device | Where | I/O |
|---|---|---|---|
| LT-101 | Ultrasonic (optional, nice to have) | Main reservoir | analog / serial |
| LSL-101 | Low float (dry-run protection) | Main reservoir | DI, also hard-wired to pump enable |
| P-101 | Pump + run feedback (current sense or flow switch) | Pump | DO + DI |
| FT-101 | Flow sensor YF-S201 (already in BOM) | Pump discharge | pulse DI |
| XV-201 / XV-301 | NC solenoid fill valves | Tank inlets | DO each |
| LT-201 / LT-301 | Ultrasonic A02YYUW / JSN-SR04T | Tank A / B | per tank |
| LSL/LSH/LSHH-201, -301 | Floats (low, high, high-high) | Tank A / B | DI, HH hard-wired |
| FV-202 / FV-302 | Demand solenoid or servo pinch | Tank outlets | DO each |

Relay channels: pump, 2 fill valves, 2 demand valves and the beacon make 6 of the water board's 8.

## 4. Control philosophy (draft)

- **Each tank has its own start/stop setpoints** (default 30/80 %). Below start, it "calls for water".
- **Valve-before-pump sequencing.** Open the fill valve, confirm it (the flow switch or rising
  level), then start the pump. To finish, stop the pump, then close the valve. Real stations
  sequence this way to avoid water hammer and dead-heading.
- **Dead-head interlock.** The pump is never allowed to run with both fill valves closed. This is
  also wired in hardware: a contact from each valve's drive relay, in parallel, sits in series with
  the pump enable. It matters most if the pump is peristaltic, because a closed outlet bursts the tubing.
- **Priority.** If both tanks call, fill the priority sector first, then the other, unless the
  other falls below its fire-reserve line. In that case, open both and share the flow.
- **Min run / min off timers** stay as today, applied to the pump.
- **Telemetry loss to a tank.** Close that tank's fill valve and raise an alarm. The tank's own HH
  float still protects it. A configurable "fill on timer" fallback is a good scenario knob, because
  real utilities do this and it can overflow a tank.
- **Main reservoir low** stops the pump (exists today as dry-run protection).

## 5. Network architecture (for the cyber story)

Model each tank site as its own remote RTU, a separate Modbus TCP device or unit ID, rather than
putting everything on one I/O image. The pump station controller polls them. In the simulator, that
means separate ports, for example 5022 for Tank A and 5023 for Tank B. This gives new things to
segment, monitor and attack:

- **Spoofed tank level:** report Sector A as full, so it is never filled and the sector runs dry.
- **Forced fill:** hold Sector B's valve open and disable its stop. The HH float and overflow catch it.
- **Priority tampering:** flip the priority so the hospital sector is starved during high demand.
- **Substation tie-in:** a feeder loss stops P-101. The two tanks keep both sectors served for a
  while, and the time to empty shows on the HMI. This is the "stored water buys time" story from
  Cyber_City.md.

## 6. Budget delta (approximate)

| Item | Qty | Cost |
|---|---|---|
| Extra food-safe container (larger main reservoir ~8 L) | 1-2 | $10 |
| Extra NC solenoid valve (fill) + 2 for demand | 3 | $30 (or servo pinch valves ~$10) |
| Extra ultrasonic sensor | 1 | $12 |
| Extra floats (second tank set) | 3 | $10 |
| Tees, extra tubing, needle valves | - | $12 |
| **Total** | | **about $65-75** |

That exceeds the ~$25 cushion in the current plan, so something has to give. Options: a servo pinch
valve or no valve on the demand side (needle valve only, demand changed by hand), floats only on Tank
B, or the ESP32-instead-of-second-Pi saving.

## 7. Real-world constraints to keep honest about

- **Cheap solenoid valves need minimum pressure.** Most 12 V ones need about 0.02 MPa to seal and open.
  That is fine on the pump side, but gravity-drain demand valves need **zero-pressure (direct-acting)**
  types, or a servo pinch valve.
- **Tank height is pressure.** With both tanks on one tier, the sectors have the same "pressure".
  Putting Tank B a few cm higher would let the HMI show a difference between the zones (optional).
- **Splitting one pump's flow** between two open valves is uneven if the tube runs differ. Keep the
  branches symmetrical, or fill one tank at a time.
- **Spill safety** comes before realism. Overflows, the drip tray and the GFCI strip stay
  non-negotiable.

## 8. Software impact (when we build it)

`tags.py` (new register maps per tank RTU), `control_logic.py` (multi-tank logic, sequencing,
priority; new unit tests), `process_sim.py` (three volumes, flow split, overflows, two RTUs),
`hmi_static` (a system overview with three tanks and storage bands, plus a per-tank detail view),
and `panel.py` (per-sector demand and faults). The existing single-tank behaviour and the five
scenarios carry over.

## Open items

1. One pump with two fill valves (recommended), or a pump per tank?
2. What are the two sectors? For example, Sector A Residential and Sector B Hospital/critical, which
   sets the priority story.
3. Should the main reservoir get its own level sensor, or only the low float?
4. Should each tank be a separate RTU on the network (recommended for the cyber story), or one shared I/O board?
5. Is the pump peristaltic or submersible? It changes the dead-head risk and the flow split.

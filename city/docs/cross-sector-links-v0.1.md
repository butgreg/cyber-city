# Cross-sector links and connection budget v0.1

Status: **proposal for team review, nothing built.** Water is the only sector being built; every
link here except the water HMI and the vendor host is for v2.x. Marked **GUESS** where a number or
choice still needs checking.

This file lists every planned link between sectors, how many Modbus TCP connections each
controller can serve, and the rules for adding a link. Addresses and VLANs come from
[`network/docs/ip-plan-v0.1.md`](../../network/docs/ip-plan-v0.1.md), which wins if the two
disagree. Register numbers come from each sector's tag map (water:
[`water/plc/TAG_MAP.md`](../../water/plc/TAG_MAP.md)), which wins for its own registers.

## Why this file exists

- Each sector has its own tag map, but no document covers the links between sectors. The EAS read
  of water is reserved in two places (`water/plc/TAG_MAP.md`,
  `emergency/docs/eas-proposal-v0.1.md`), and the power-to-water dependency in `city/concept.md`
  has no design yet.
- A CLICK PLUS C2-01CPU serves at most **3 Modbus TCP server connections** and opens at most
  **4 Modbus TCP client connections** on Ethernet Port 1
  ([CLICK help topic CL234, "Communications Ethernet"](https://cdn.automationdirect.com/static/helpfiles/click/Content/234.htm)).
  Once the EAS arrives, all three of the water controller's server connections are taken (budget below).
- The emulated CLICKs (`pyclickplc` 0.13.1 `ClickServer`, used by `water/software/clickplc.py`)
  accept any number of connections, so the simulator never shows a full controller. Only this
  budget and the bench do.

## Rules for every cross-sector link

1. **Only reads cross sectors.** A controller may read another sector's controller, never write
   to it. A command into another sector is either hard-wired (rule 2) or given by an operator
   from that sector's own HMI. Writes from outside a sector are what the attack scenarios
   demonstrate, and the monitoring sensor alerts on them.
2. **Hard-wired links only take power away.** A wire between sectors may open a circuit in
   another sector (a feeder outage). It never energises a load or bypasses another sector's
   interlocks (water's K1 chain and LSHH relays, the EAS key switch HS-401).
3. **Each sector still works alone.** A missing, unplugged or unpowered sector leaves the others
   running normally. A water-only event needs no other sector's hardware.
4. **A lost link shows as lost, never as stale data.** The reader raises "link lost" after a set
   time instead of holding the last value (the EAS proposal's `WATER_LINK_OK` is the pattern).
5. **Every link is listed here first**, with its connection slots in the budget, before anyone
   wires or codes it.

## Link inventory

| ID | From (reader or driver) | To (source) | How | What | Rate | Status |
|---|---|---|---|---|---|---|
| L1 | EAS controller `172.16.4.50` | PLC-100 `172.16.3.50` | Modbus TCP 502, FC 3, read only | HR 0 HEARTBEAT, HR 4 ALARMS1, HR 5 ALARMS2 | about 1 s | Reserved in `water/plc/TAG_MAP.md`, v2.x |
| L2 | Power sector feeder relay | Water pump feed | Hard-wired relay contact | A feeder outage stops pump P-101 | on event | Proposed here, v2.x |
| L3 | EAS controller `172.16.4.50` | Power controller `172.16.1.50` (**GUESS**) | Modbus TCP 502, read only | Feeder status per area (registers set by `power/`) | about 1 s | Named in the EAS proposal; power has no tag map yet |

Transportation has no cross-sector link planned. A railroad crossing keeps working on its own
when supervision drops (`city/concept.md`), so it needs none to run.

L1 reads HR 0, 4 and 5, which fit in one FC 3 request for HR 0-5 (6 registers): one transaction a
second. The bit meanings (west outage ALARMS1 bit 2, east bit 10, console notice ALARMS2 bit 14)
stay in `water/plc/TAG_MAP.md`.

### Supervisory, scenario and engineering connections

These stay inside one sector or the management network, but they use the same connection slots
and, after the supervisory move, cross the same firewall.

| ID | From | To | How | Status |
|---|---|---|---|---|
| S1 | Water HMI `172.16.3.20` (`172.16.0.20` after the move) | PLC-100 | Modbus TCP 502, read and write; the only allowed writer | v1 |
| S2 | Vendor host `10.99.0.50` | PLC-100 | Modbus TCP 502, scenarios 2 and 3 only; vendor rule off by default | v1 |
| S3 | EAS console screens `172.16.0.2x` | EAS controller | Modbus TCP 502 | v2.x |
| S4 | Engineering VM `172.16.99.30` | Every PLC | CLICK Programming Software, UDP 25425 (CL234) | Proposed; blocked during demos |
| S5 | LLM jump host `172.16.99.11` | Any controller | Read-only health checks, if the jump host is adopted | Proposed; none during demos |

## Connection budget

The rule is **at most two permanent connections per CLICK server**, so one slot stays free for
a scenario, a reconnect or a recovery. An HMI that restarts needs a free slot while its old
connection may still be held (how long is unknown: bench check B2).

### PLC-100, water controller (server: 3 slots)

| Slot | Holder | When |
|---|---|---|
| 1 | Water HMI (S1) | Always |
| 2 | EAS controller (L1) | Always, from v2.x |
| 3 | Vendor host (S2) | Scenarios 2 and 3 only; free the rest of the time |
| none | Anything else: a second HMI, a historian, Node-RED, the jump host (S5), the power sector, a teammate's `pymodbus` script during rehearsal | No slot. It goes through a gateway (decision D1) or waits |

As a client (4 slots), PLC-100 uses 2 for the tower PLCs' Send/Receive, assuming each target
holds one connection open (**GUESS**, bench check B4), leaving 2 spare.

### Other controllers

| Controller | Server slots used | Notes |
|---|---|---|
| PLC-200, PLC-300 (water towers) | 1 of 3 (PLC-100) | Nothing outside water reads them |
| Power controller `172.16.1.50` (CLICK PLUS, **GUESS**) | 2 of 3: power HMI, EAS (L3) | The third slot is the power sector's attack scenario. It is full from day one, so the same rule applies |
| EAS controller `172.16.4.50` | Python on the touchscreen Pi in the proposal: no fixed limit | Cap its server at a set number (**GUESS**: 3) so it behaves like a PLC. If it becomes a CLICK, the CLICK budget applies |

A full CLICK refuses the next connection. System bit SC92 is reported to turn on when every
server slot is in use (**GUESS**, bench check B1). The HMI should show a refused connection
differently from a controller that does not answer, so a full controller is not mistaken for a
dead one.

## Decision D1: direct links or one supervisory gateway

| | A. Direct (today's design) | B. One gateway for every reader | C. Hybrid (recommended) |
|---|---|---|---|
| How | Each reader connects to each controller | One poller (Node-RED or Python on the hypervisor, VLAN 50) reads each controller once and serves everyone else | HMIs and the control links (L1, L3) connect directly; every other reader (historian, dashboards, extra screens, jump host checks) goes through one gateway |
| Slots per controller | One per reader | One, plus the HMI's writes | At most 2 permanent |
| Traffic on the mirror port | Every flow is visible | Mostly gateway-to-PLC | The flows the scenarios use stay visible |
| When something fails | Each link fails on its own | Gateway down = all supervision down (control carries on) | Gateway down = extras lost; demo links unaffected |
| Work | None now | A new component and a new target | A gateway only when it is needed |

**Recommendation: C.** Keep v1 as it is and build the gateway only when a third permanent reader is
proposed for any CLICK. The gateway is also a target worth showing: the 2018 red team's Node-RED
foothold is EAS scenario E3.

## Hard-wired link L2: power feeder to the water pump

Proposal for the water and power owners (**GUESS** throughout until both agree):

- **Where.** A relay owned by `power/` but mounted in the water pump station box. Its contact
  sits between fuse F2 and K1 pin 30 (`water/docs/wiring-plan-v2.md`, pump station circuit 3).
  Opening it takes power from the permissive bus, so the pump stops in AUTO and in HAND, as in a
  real outage. K1, K-FD and the LSHH relays are untouched. Only the coil wires leave the box,
  to the power panel.
- **Which way it fails.** The power PLC energises the relay to open the feeder (a normally
  closed contact in the pump feed). An absent, unplugged or unpowered power sector leaves the
  contact closed and water runs normally (rule 3). For water-only events a jumper plug goes in
  place of the power sector's coil cable. This is energise-to-trip on purpose: the outage is a
  demo event, not a protection. Water's own protections stay de-energise-to-trip.
- **Rating.** The contact carries the F2 3 A branch. Use the same 12 V automotive relay type as
  K1, with a 1N4007 across the coil.
- **Water knows why.** A sense point after the contact, through a 10k/10k divider into PLC-100
  AD2 (unused on PLC-100; only AD1 is assigned), the same way XS101_V uses AD1. Water then reads
  "pump feeder lost" from its own wiring, with no Modbus link to the power sector.

What water's ladder would change (in a `water/` PR by its owner, not in this one):

- A new input `PumpFeedOk`: AD2 above the divider threshold (3.0 V, **GUESS** until measured).
- A new alarm "pump feeder lost" on spare ALARMS2 bit 3, and a new INTERLOCKS bit 7, so the HMI
  shows why the pump is held off.
- While the feeder is lost, the pump-failed-to-start and no-flow trips (ALARMS2 bits 5 and 6) are
  not raised, so the outage does not latch as a pump fault.
- Decision D2: when the feeder returns, AUTO restarts on its own after MIN_OFF_S, or waits for an
  operator RESET (the "restoration priorities" discussion in `city/concept.md`).
- Update `TAG_MAP.md`, `tags.py`, the HMI, `process_sim.py` (a feeder switch on the presenter
  panel) and the tests, then re-check the 8,000-step ladder memory on the real CPU.

## Network rules for the links

- When the second sector's hardware arrives, the HMIs move to the supervisory zone (VLAN 50,
  `172.16.0.0/24`), and traffic between sector subnets is denied by default (IP plan, "Reserved
  for v2.x"). Do this in one PR with the water docs and detection rules, before the second sector
  connects.
- Cross-subnet flows to allow, added to the IP plan as each link is built:

| From | To | Port | Links |
|---|---|---|---|
| HMIs `172.16.0.20`-`.29` | Each sector controller `.50` | TCP 502 | S1, S3 |
| EAS `172.16.4.50` | PLC-100 `172.16.3.50` | TCP 502 | L1 |
| EAS `172.16.4.50` | Power controller `172.16.1.50` | TCP 502 | L3 |
| Vendor `10.99.0.50` | PLC-100 `172.16.3.50` | TCP 502, off by default | S2 |
| Engineering VM `172.16.99.30` | Every PLC | UDP 25425 | S4, blocked during demos |
| Anything else | | | Denied and logged |

- The EdgeRouter filters by address and port only: it cannot tell a Modbus read from a write. A
  CLICK cannot refuse a write to a DS register either (`water/plc/TAG_MAP.md`, write rules). So
  "read only" is kept by the reader's code and checked by one Suricata rule per link that alerts
  on any write function code (FC 5, 6, 15, 16, 23) on that flow.
- Cross-sector flows cross EdgeRouter X #1, so mirroring its trunk port captures them.
  Flows inside a sector (PLC-100 to the towers) stay on the switch, so those PLC ports need mirroring too.
- Switch ports: water takes up to 8 (IP plan). One controller per new sector brings that to about
  12, more if a sector adds field PLCs like water's towers.

## Testing the links

Each link passes its simulator test before it is wired to real hardware, then a bench check, then
a rehearsal.

1. **Shared simulator pieces.** The generic parts of `water/software` (`modbus_image.py`, and the
   `VirtualNetwork` and `FieldLink` classes in `click_station.py` and `clickplc.py`) move to
   `city/software/` before a second sector copies them. Each sector keeps its own programs and
   process simulator.
2. **One launcher for the whole city.** A `city/software/city_sim.py` (proposed) starts every
   sector's emulated controllers and simulators on one PC, so L1 to L3 run together.
3. **Port blocks on one PC** (proposed; water keeps its current ports):

   | Sector | Modbus ports | Web UI |
   |---|---|---|
   | Water | 5020-5033 (as today) | 8080 (as today) |
   | Power | 5100-5199 | 8081 |
   | Transportation | 5200-5299 | 8082 |
   | Emergency | 5400-5499 | 8084 |

4. **A connection cap in the emulator.** Wrap the emulated CLICK server so it refuses a fourth
   connection, so the simulator shows a full controller the way the hardware will.
5. **One test per link**, in the reader's sector:

   | Link | Simulator test | Bench check before wiring |
   |---|---|---|
   | L1 | Drain Tank A in the water simulator: the EAS raises "water outage, west" within 3 s (**GUESS**). Stop the emulated PLC-100: the EAS shows the link lost | The EAS reads a real PLC-100 while the HMI is connected; B1 and B2 |
   | L2 | Feeder off: the pump stops, "pump feeder lost" is raised, no pump trip latches. Feeder on: the restart follows D2 | Relay and divider on the bench with the pump; AD2 read in both states |
   | L3 | A feeder trip in the power simulator: the EAS raises "power outage" for that area | As L1, on the power controller |

6. **Bench checks** (add to the CLICK bench gate in the water v1 execution-risks checklist):
   - B1: open 4 Modbus TCP clients to one C2-01CPU. Record which one is refused and whether SC92
     turns on (audit item R3).
   - B2: pull a connected client's cable. Time how long until its slot frees and a new client
     can connect.
   - B3: confirm the CLICK Programming Software (UDP 25425) does not take a Modbus server slot.
   - B4: confirm PLC-100's Send/Receive to each tower holds one client connection.
7. **Rehearsal.** Run the combined story from `city/concept.md` end to end before any audience:
   a compromised remote account trips a feeder, the water pump stops, the stored water keeps the
   town supplied, the EAS raises its alerts, and local controls bring things back.

## Adding or changing a link

1. Add a row to the link inventory with status "proposed", and its slots to the connection
   budget. Mention the `city/` change in the PR.
2. If the link would give any CLICK a third permanent connection, it goes through the gateway
   (D1) or the design changes.
3. The source sector reserves the registers in its tag map, as water did for L1. The source
   sector's owner approves.
4. Add the firewall row to `network/docs/ip-plan-v0.1.md` and a write-alert rule to the detection
   notes.
5. Write the simulator test, pass the bench check, then wire it.

## Open items

Decisions:

- [ ] D1: direct links, one gateway, or the hybrid (recommended: hybrid, with a gateway only when
      a third permanent reader appears).
- [ ] D2: after a feeder outage, water restarts on its own or waits for RESET.
- [ ] D3: L2 as proposed (contact ahead of K1 pin 30, sense on AD2), or another point in the pump
      feed.
- [ ] D4: who owns `city/software/` and the city launcher.
- [ ] D5: which sector owns the building lights once `power/` exists (today the lights Pi does).

To check:

- [ ] Bench checks B1 to B4.
- [ ] EAS controller platform (Python on the Pi or a CLICK); it changes the EAS budget.
- [ ] Power controller platform and address (`172.16.1.50` is a **GUESS** in the IP plan).
- [ ] Ubiquiti switch model, port count and multi-port mirroring (IP plan open item).

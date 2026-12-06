# Cyber City IP plan v0.1 (draft)

Status: **draft for review, nothing configured.** Every sector takes its addresses from this file.
If a sector document disagrees, this file wins once it is merged, and the sector document gets fixed.

## Scope

- **v1 (first working iteration): the water station only.** One flat subnet, `172.16.3.0/24`, with
  the addresses the water docs already use. No routing between sectors.
- **v2.x: more sectors** (power, transportation, emergency). Their subnets are reserved below so
  nothing in v1 collides with them, and the supervisory-zone design is sketched at the end.

## Why the 172.16.x scheme

The water docs already use the legacy Cyber City plan: `172.16.<sector>.0/24`, controller at `.50`,
water on VLAN 30 (`water/plc/TAG_MAP.md`, `water/docs/demo-scenarios.md`).

The old Rocky Cyber Emergency Alert System Pi confirms the pattern. Its SD card (Dec 2017 to Aug 2018)
has a static `172.16.4.50/24` with gateway `172.16.4.1`, and its shell history pings gateways
`172.16.1.1`, `172.16.2.1` and `172.16.4.1`. So the old diorama ran one /24 per sector, with the main
controller at `.50`.

## v1: water subnet 172.16.3.0/24 (VLAN 30)

These match `water/plc/TAG_MAP.md` and the scenario script.

| Address | Device |
|---|---|
| 172.16.3.1 | Gateway on the router (also where the vendor rule lives) |
| 172.16.3.20 | HMI: presenter laptop running `hmi.py` (**GUESS** in the water docs; this plan adopts it) |
| 172.16.3.21 | Optional touchscreen operator panel: the salvaged Pi and 7 in screen at the board's front-right corner, facing the audience, with a kiosk browser on the HMI (proposed by Kris, 6 Dec 2026; Pi model still to check, a Pi 2 or 3 is enough for a kiosk) |
| 172.16.3.50 | OpenPLC controller (Pi) |
| 172.16.3.51 to .53 | RTU-100, RTU-200, RTU-300 (ESP32) |
| none | Monitoring sensor (Zeek and Suricata VM) on the switch mirror port, no IP |
| 10.99.0.50 | Vendor remote-support host for scenarios 2 and 3, behind the router's vendor rule, off by default (**GUESS**) |

### Host numbers (the pattern every sector follows)

| Host part | Use |
|---|---|
| `.1` | Gateway |
| `.20` to `.29` | HMIs and operator panels |
| `.50` | Main controller |
| `.51` to `.69` | Field devices: RTUs, I/O boards |
| `.100` to `.199` | DHCP pool for lab laptops (off during demos) |
| `.200` to `.249` | Planted scenario hosts (a rogue device on the OT network) |

### Allowed traffic in v1

| From | To | Port | Why |
|---|---|---|---|
| HMI .20 (and panel .21) | Controller .50 | TCP 502 | Supervision and operator commands |
| Controller .50 | RTUs .51-.53 | TCP 502 | Polling |
| Laptop .20 | Controller .50 | OpenPLC web UI | Programming; close it during demos if a scenario needs it |
| Vendor 10.99.0.50 | Controller .50 | TCP 502 | **Off by default.** Switched on only for scenarios 2 and 3 |
| Anything | Internet | none | The demo network is never connected to venue or home Wi-Fi |

### Equipment for v1

On hand from the legacy diorama (Kris, 6 Dec 2026): **one Ubiquiti switch and two Ubiquiti
EdgeRouter X**. That covers the router and switch, so the concept's travel router and 8-port switch
(about $60) don't need buying.

| Device | Role in v1 | Notes |
|---|---|---|
| EdgeRouter X #1 | OT gateway `172.16.3.1` and firewall, VLAN 30, vendor rule | EdgeOS does VLANs and firewall rules. Its uplink port goes to the vendor side |
| EdgeRouter X #2 | "Vendor site" router for `10.99.0.0/24`, in front of the vendor host | Makes scenarios 2 and 3 a real remote connection crossing a router, not a laptop on the same wire. A spare if not needed |
| Ubiquiti switch | Access switch for VLAN 30, mirror port to the monitoring sensor | **Model still to confirm**: port count and port mirroring decide whether the RTUs can be wired |

- Port count: the Pi, the HMI laptop, the router uplink and the mirror port take 4; wired RTUs take
  3 more. Wi-Fi RTUs need an access point bridged onto VLAN 30, so the mirror port still sees their
  traffic.
- **Before reusing the legacy units, back up their configs**, then copy only the VLAN numbers and
  subnets into this file: they should settle the **GUESS** rows below. Don't commit the config files,
  since they hold the old admin passwords and keys. Then factory-reset each unit and set new
  passwords.
- Check each unit's firmware. EdgeOS on the ER-X is old and only gets occasional updates; update it
  before connecting a laptop that also goes on other networks.

## Reserved for v2.x

| VLAN | Subnet | Use | Evidence |
|---|---|---|---|
| 50 | 172.16.0.0/24 | Supervisory zone: HMIs, engineering workstation, historian | Legacy, per `water/docs/water-system-v0.5.md` (**confirm**: VLAN 50 on the `.0` subnet breaks the octet-times-ten pattern) |
| 10 | 172.16.1.0/24 | Power (**GUESS**) | Legacy gateway answered pings in 2018; its sector is unknown |
| 20 | 172.16.2.0/24 | Transportation (**GUESS**) | Same as above |
| 40 | 172.16.4.0/24 | Emergency services (see `emergency/`) | Legacy EAS Pi at `172.16.4.50` (VLAN number **GUESS**) |

When a second sector arrives, move the HMIs to the supervisory zone and deny traffic between subnets
by default, so HMI-to-controller and cross-sector traffic cross the firewall where it can be shown,
logged and blocked. That changes the water HMI's address, so do it in one pull request with the
water docs.

The legacy CyberRange PDF probably settles the **GUESS** rows. It holds lab credentials, so don't
commit it; copy only addresses and VLAN numbers into this file.

## Open questions

- [ ] Wired or Wi-Fi RTUs (also open in the water wiring plan)?
- [x] ~~Is the legacy pfSense box or Ubiquiti switch still around?~~ The Ubiquiti switch and two
      EdgeRouter X are (6 Dec 2026). The pfSense box isn't needed for v1.
- [ ] Which Ubiquiti switch model is it, and does it support port mirroring?
- [ ] Do the legacy VLAN numbers, and the sectors behind `172.16.1.0/24` and `172.16.2.0/24`, match
      the EdgeRouter and switch configs or the legacy CyberRange PDF?

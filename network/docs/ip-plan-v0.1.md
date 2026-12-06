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
| 172.16.3.20 | HMI running `hmi.py`: a VM on the Proxmox host (see Hypervisor below), or the presenter laptop if there is no hypervisor (**GUESS** in the water docs; this plan adopts it) |
| 172.16.3.21 | Optional touchscreen operator panel: the salvaged Pi and 7 in screen at the board's front-right corner, facing the audience, with a kiosk browser on the HMI (proposed 6 Dec 2026; Pi model still to check, a Pi 2 or 3 is enough for a kiosk) |
| 172.16.3.50 | OpenPLC controller (Pi) |
| 172.16.3.51 to .53 | RTU-100, RTU-200, RTU-300 (ESP32) |
| none | Monitoring sensor (Zeek and Suricata VM) on the switch mirror port, no IP on this subnet |
| 10.99.0.50 | Vendor remote-support host for scenarios 2 and 3 (a VM), behind EdgeRouter X #2 and the vendor rule, off by default (**GUESS**) |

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
| Engineering VM 172.16.99.30 | Controller .50, RTUs .51-.53 | OpenPLC web UI, firmware upload | Programming; blocked during demos unless a scenario needs it |
| Management 172.16.99.0/24 | Switch, routers, Proxmox | Their admin interfaces | Device administration (see Management VLAN). Nothing on VLAN 30 or the vendor side can reach this subnet |
| Vendor 10.99.0.50 | Controller .50 | TCP 502 | **Off by default.** Switched on only for scenarios 2 and 3 |
| Anything | Internet | none | The demo network is never connected to venue or home Wi-Fi |

### Equipment for v1

On hand from the legacy diorama (confirmed 6 Dec 2026): **one Ubiquiti switch and two Ubiquiti
EdgeRouter X**. That covers the router and switch, so the concept's travel router and 8-port switch
(about $60) don't need buying.

| Device | Role in v1 | Notes |
|---|---|---|
| EdgeRouter X #1 | OT gateway `172.16.3.1` and firewall, VLAN 30, vendor rule | EdgeOS does VLANs and firewall rules. Its uplink port goes to the vendor side |
| EdgeRouter X #2 | "Vendor site" router for `10.99.0.0/24`, in front of the vendor host | Makes scenarios 2 and 3 a real remote connection crossing a router, not a laptop on the same wire. A spare if not needed |
| Ubiquiti switch | Access switch for VLAN 30, mirror port to the monitoring sensor | **Model still to confirm**: port count, port mirroring and 802.1Q trunks |
| Wi-Fi access point | WPA2 network for the three RTUs, bridged onto VLAN 30 | Already part of Cyber City; model to confirm from the equipment inventory |

- Port count with the hypervisor: EdgeRouter X #1, EdgeRouter X #2, the OpenPLC Pi, the Proxmox
  trunk and the mirror port take 5, the RTUs' Wi-Fi access point takes 1 and the kiosk panel takes 1 if wired, so up to 7.
  The RTUs are on Wi-Fi (decided 6 Dec 2026): their access point is bridged onto VLAN 30, so the
  mirror port still sees their traffic. Wired RTUs would take 3 more ports.
- **Before reusing the legacy units, back up their configs**, then copy only the VLAN numbers and
  subnets into this file: they should settle the **GUESS** rows below. Don't commit the config files,
  since they hold the old admin passwords and keys. Then factory-reset each unit and set new
  passwords.
- Check each unit's firmware. EdgeOS on the ER-X is old and only gets occasional updates; update it
  before connecting a laptop that also goes on other networks.

## Hypervisor (proposed, 6 Dec 2026)

A Proxmox host, perhaps a laptop, runs everything that doesn't need real hardware. Classmates'
projects then share the board by adding VMs instead of more boxes, and every VM can be rolled back
to a known-good snapshot before each demo or class session, so nothing from an earlier session or
attack stays armed.

### What runs where

| VM on Proxmox | Network | Address |
|---|---|---|
| HMI (`hmi.py`) | VLAN 30 | 172.16.3.20 |
| Monitoring: Zeek and Suricata, or Security Onion | Mirror-port NIC (no IP) + management | 172.16.99.40 for its web UI |
| Vendor/attacker host for scenarios 2 and 3 | VLAN 90, to EdgeRouter X #2 | 10.99.0.50 |
| Engineering workstation (OpenPLC editor, ESP32 firmware builds) | Management | 172.16.99.30 |
| LLM jump host: the only place LLM tools reach devices from | Management | 172.16.99.11 |
| Simulator lab: soft PLC, `process_sim.py` and an HMI for classmates working without the board | `sim-lab` bridge with no physical uplink | Any; it can't reach the board |

Stays on real hardware: the ESP32 RTUs with their relays, floats and hard-wired interlocks (the
safety layer must not depend on a laptop), both EdgeRouter X, the switch and the kiosk panel.

**OpenPLC: a Pi, recommended, or a VM.** In a VM it saves the new Pi 4 (the water build drops from
about $388 to about $328), and the loss-of-supervision demo still works because closing the HMI VM
leaves the PLC VM running. On its own Pi it is a real box the audience can point at, and the water
station keeps running when the hypervisor reboots or another project overloads it. This plan keeps
`172.16.3.50` on a Pi; a VM would take the same address.

### Host hardware

- **RAM:** 32 GB. Security Onion alone wants about 16 to 24 GB; a plain Zeek and Suricata VM runs in
  4 to 8 GB.
- **Two wired network ports.** Port 1 is an 802.1Q trunk to the switch carrying VLANs 30, 90 and 99.
  Port 2 (a USB 3 Ethernet adapter on a laptop) goes only to the switch's mirror port and is passed to
  the monitoring VM. Proxmox can't bridge VMs over Wi-Fi, so the host must be wired.
- **On a laptop:** set the lid to do nothing when closed and keep it plugged in; the battery then
  works as a small UPS. A used mini PC with two network ports (roughly $150 to $300) is a sturdier
  later option.

### Management VLAN 99: 172.16.99.0/24

| Address | Device |
|---|---|
| 172.16.99.1 | Gateway on EdgeRouter X #1 |
| 172.16.99.2 | Ubiquiti switch admin |
| 172.16.99.3 | EdgeRouter X #2 admin (its management port, not its vendor-side interface) |
| 172.16.99.10 | Proxmox host web UI and API |
| 172.16.99.11 | LLM jump host |
| 172.16.99.20 to .29 | Admin laptops |
| 172.16.99.30 | Engineering workstation VM |
| 172.16.99.40 | Monitoring VM web UI |

Rules:

- Admin interfaces (switch, routers, Proxmox) answer only on this subnet. Nothing on VLAN 30, the
  vendor side or `sim-lab` can reach it, so a demo attacker can't take over the infrastructure.
- **LLM access goes through the jump host only,** with its own accounts: read-only for routine
  checks, and a separate account for changes, used only after a person approves. On Proxmox, give it
  a scoped API token (start, stop and roll back snapshots; no deleting VMs or changing the host)
  rather than the root login. Log every command.
- **Device output is data, not instructions.** Hostnames, banners, log lines and DHCP names on the
  demo network can be set by a scenario attacker, and an LLM reading them could be steered. A person
  approves every change.
- Freeze infrastructure changes during demos.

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

## Open items

- [x] ~~Wired or Wi-Fi RTUs?~~ Wi-Fi, with their own access point on VLAN 30 (settled 6 Dec 2026).
- [x] ~~Is the legacy pfSense box or Ubiquiti switch still around?~~ The Ubiquiti switch and two
      EdgeRouter X are (6 Dec 2026). The pfSense box isn't needed for v1.
- [ ] Which Ubiquiti switch model is it, and does it support port mirroring and 802.1Q VLAN trunks?
      With the hypervisor it needs up to 7 ports.
- [ ] Hypervisor: agreed by the group? Which machine (a laptop with 32 GB and two wired ports, or a
      mini PC)?
- [ ] OpenPLC on its own Pi (recommended) or in a VM?
- [ ] Do the legacy VLAN numbers, and the sectors behind `172.16.1.0/24` and `172.16.2.0/24`, match
      the EdgeRouter and switch configs or the legacy CyberRange PDF?

# Cyber City IP plan v0.1 (draft)

Status: **draft for review, nothing configured.** Every sector reads its addresses from this file.
If a sector document disagrees, this file wins once it is merged, and the sector document gets fixed.

## Why this plan

Two schemes are in the repo today:

- The **legacy Cyber City plan**: `172.16.<sector>.0/24`, controller at `.50`. Water used
  `172.16.3.50` on VLAN 30 (`water/plc/TAG_MAP.md`, `water/docs/water-system-v0.5.md`).
- A **flat `192.168.50.x` draft** in the water presenter script (`water/docs/demo-scenarios.md`).

Evidence for the legacy plan turned up on the old Rocky Cyber Emergency Alert System Pi: its SD card
(Dec 2017 to Aug 2018) has a static `172.16.4.50/24` with gateway `172.16.4.1`, and its shell history
pings gateways `172.16.1.1`, `172.16.2.1` and `172.16.4.1`. So the old diorama ran one /24 per sector,
with the main controller at `.50`.

**Recommendation: keep the legacy scheme** and retire `192.168.50.x`. It already matches the water
work, gives each sector its own subnet for the firewall and monitoring demos, and lets salvaged
legacy kit keep its addresses.

## Subnets and VLANs

| VLAN | Subnet | Zone | Sector | Evidence |
|---|---|---|---|---|
| 50 | 172.16.0.0/24 | Supervisory (HMIs, engineering, monitoring) | All | Legacy, per `water-system-v0.5.md` (**confirm**: VLAN 50 on the `.0` subnet breaks the octet-times-ten pattern) |
| 10 | 172.16.1.0/24 | Control | Power (**GUESS**) | Legacy gateway `.1` answered pings in 2018; its sector is unknown |
| 20 | 172.16.2.0/24 | Control | Transportation (**GUESS**) | Same as above |
| 30 | 172.16.3.0/24 | Control | Water | Legacy, in use by the water design |
| 40 | 172.16.4.0/24 | Control | Emergency services | Legacy EAS Pi at `172.16.4.50` (VLAN number **GUESS**) |
| 90 | 10.99.0.0/24 | Outside: vendor remote support, attacker host | Scenarios | `water/plc/TAG_MAP.md` (**GUESS**) |
| none | none | Monitoring sensor on the switch mirror port | All | No IP, so it can't be attacked over the network |

The legacy CyberRange PDF probably settles the **GUESS** rows. It holds lab credentials, so don't
commit it; copy only the addresses and VLAN numbers into this table.

## Host numbers inside every control subnet

| Host part | Use | Water example |
|---|---|---|
| `.1` | Gateway on the firewall | 172.16.3.1 |
| `.20` to `.29` | Local HMI panels in the sector, if any | spare |
| `.50` | Main controller (PLC or software controller) | OpenPLC Pi 172.16.3.50 |
| `.51` to `.69` | Field devices: RTUs, I/O boards, smart sensors | RTU-100/200/300 at .51/.52/.53 |
| `.100` to `.199` | DHCP pool for lab laptops (off during demos) | |
| `.200` to `.249` | Planted scenario hosts (rogue device on the OT network) | |

In the supervisory subnet `172.16.0.0/24`:

| Address | Device |
|---|---|
| 172.16.0.1 | Gateway |
| 172.16.0.10 | Engineering workstation (OpenPLC editor, firmware uploads) |
| 172.16.0.20 | Presenter laptop: main HMI for every sector |
| 172.16.0.21 | Touchscreen operator panel (salvaged Pi and 7 in screen), kiosk mode |
| 172.16.0.30 | Historian or alarm logger (later) |

`water/plc/TAG_MAP.md` currently guesses the water HMI at `172.16.3.20`. This plan moves it to the
supervisory subnet so that HMI-to-controller traffic crosses the firewall, where it can be shown,
logged and blocked. Change TAG_MAP once this is agreed.

## Allowed traffic (default deny between subnets)

| From | To | Port | Why |
|---|---|---|---|
| HMIs 172.16.0.20-21 | Each sector controller `.50` | TCP 502 | Supervision and operator commands |
| Engineering 172.16.0.10 | Controllers and field devices | TCP 502, SSH 22, OpenPLC web 8080 | Maintenance only; disable during demos if a scenario needs it |
| Sector controller `.50` | Its own field devices `.51-.69` | TCP 502 | Polling, same subnet, so no firewall hop |
| Emergency 172.16.4.50 | Water 172.16.3.50 | TCP 502, **read only** | Cross-sector alerting (see `emergency/docs/eas-proposal-v0.1.md`). Enforce reads with a Modbus-aware rule or a Suricata alert on any write |
| Vendor 10.99.0.50 | Water 172.16.3.50 | TCP 502 | **Off by default.** Toggled on only for the unauthorized-access scenario |
| Anything | Internet | none | The demo network is never connected to venue or home Wi-Fi |

## Equipment notes

- **Switch:** the concept's 8-port managed switch (TL-SG108E class) has 7 usable ports once the
  mirror port is taken. Three water RTUs, two Pis and the laptop already use 6 if wired, so plan a
  second switch or put the RTUs on Wi-Fi.
- **Wi-Fi:** if RTUs use Wi-Fi, give each control VLAN its own SSID on a dedicated access point, so
  Wi-Fi devices still land in their sector subnet and the mirror port still sees their traffic
  where it is bridged.
- **Firewall:** the concept's OpenWrt travel router can route and filter between the VLANs above.

## Changes this plan asks for

1. `water/docs/demo-scenarios.md`: replace `192.168.50.10` with `172.16.3.50` and `192.168.50.20`
   with `172.16.0.20`, including the Suricata and Zeek examples.
2. `water/plc/TAG_MAP.md`: HMI to `172.16.0.20`.
3. Each new sector takes its subnet and host numbers from here before buying or flashing anything.

## Open questions

- [ ] Do the legacy VLAN numbers and the sectors behind `172.16.1.0/24` and `172.16.2.0/24` match the
      legacy CyberRange PDF?
- [ ] Is VLAN 50 really `172.16.0.0/24`?
- [ ] Is the legacy pfSense box or Ubiquiti switch still around? Either one would replace the travel
      router or the second switch.
- [ ] Wired or Wi-Fi RTUs (also open in the water wiring plan)?

# Network

Shared network for every sector: subnets, VLANs, firewall rules and monitoring.

Status: **draft IP plan, nothing configured.** See [`docs/ip-plan-v0.1.md`](docs/ip-plan-v0.1.md).

In short: one `172.16.<sector>.0/24` per sector with the controller at `.50` (the legacy Cyber City
scheme). v1 is the water station alone on a flat `172.16.3.0/24` (VLAN 30) with a monitoring sensor
on the switch mirror port. Other sectors' subnets are reserved for v2.x.

Take addresses from the IP plan before using them, and mention changes to this folder in your pull
request, because they affect every sector. See [CONTRIBUTING.md](../CONTRIBUTING.md).

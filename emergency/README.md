# Emergency services

The town's Emergency Alert System (EAS): outdoor warning sirens, alert lamps and a control-centre
touchscreen console, with alerts raised from other sectors' incidents (water first).

Status: **planned for v2.x, nothing built.** The first working iteration of Cyber City is the water
station only. See [`docs/eas-proposal-v0.1.md`](docs/eas-proposal-v0.1.md).

It revives the Rocky Cyber EAS of 2017-2018 on the Cyber City 2.0 stack (Python and Modbus TCP, like
`water/`), on the legacy emergency subnet `172.16.4.0/24` with the controller at `172.16.4.50`.
Addresses come from [`network/`](../network/). See [CONTRIBUTING.md](../CONTRIBUTING.md).

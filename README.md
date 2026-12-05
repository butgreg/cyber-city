# Cyber City

A tabletop model town used for OT/ICS (operational technology / industrial control system)
security demonstrations. Each sector of the town runs real controllers, sensors and network
traffic so we can show attacks, detection and recovery on something the audience can watch.

## Sectors

| Folder | Sector | Status |
|---|---|---|
| [`water/`](water/) | Water storage and distribution: reservoir, pump, sector tanks, Python/Modbus controller and HMI | Active, v0.1 software and v0.2 design |
| [`power/`](power/) | Power distribution and building lighting | Not started |
| [`transportation/`](transportation/) | Railroad loop and train control | Not started |
| [`emergency/`](emergency/) | Emergency services and broadcast | Not started |
| [`network/`](network/) | Shared network: VLANs, IP plan, router/switch config, monitoring | Not started |
| [`city/`](city/) | Whole-city material: 3D scan of the physical board, original concept | Reference |

## Physical constraints

Everything has to fit the existing board. A railroad track circles the town, so plan placement
and cable/tubing routes around it. Check `city/cyber-city-scan.stl` (units: meters) before designing.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Safety

Keep anything near water or within reach at 12 V DC or lower. Mains power stays in wall adapters on a GFCI strip.
The demo software is deliberately insecure: only run it on an isolated lab network, never on venue or home Wi-Fi.

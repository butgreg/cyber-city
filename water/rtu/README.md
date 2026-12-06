# RTU firmware (ESP32, RTU-100 / RTU-200 / RTU-300)

`rtu_firmware/rtu_firmware.ino` is one Arduino sketch for all three RTUs. Set `SITE` (100, 200
or 300), the Wi-Fi name and password, then flash. Registers follow `../plc/TAG_MAP.md` ("RTU
side"); pins follow the wiring plan's pin table.

- Board: ESP32 Dev Module (ESP32 DevKitC, WROOM-32). Arduino-ESP32 core 2.x or 3.x.
- Library: **modbus-esp8266** by Alexander Emelianov (Library Manager). It supports the ESP32.

**Status: written, not yet compiled or bench-tested.** Compile it in the Arduino IDE first, and
fix anything the library version disagrees with.

## Failsafe (damage review H6)

| Cause | Detection | RTU-100 | RTU-200 / RTU-300 |
|---|---|---|---|
| PLC stopped or link lost | watchdog register 0 unchanged for 2 s (100) or 5 s (tanks) | pump off, alarm lamp on | fill valve closed, supply valve held |
| Wi-Fi down | `WiFi.status()` | same | same |
| Loop hang or crash | ESP32 task watchdog, 2 s, resets the board | outputs LOW from the first line of `setup()` | same |
| Recovery | watchdog changes again | outputs stay off until the PLC writes the coil again | same |

The hard-wired LSHH, LSLL, drip-tray floats and K-FD protect the plant even if this firmware is
wrong. The firmware is the second layer, not the only one.

## Bench tests before any wet run (relays and lamps only, no water)

1. Power up with no PLC: both relays stay off (RTU-100 lamp comes on after 2 s).
2. Start OpenPLC, command the pump or fill valve on, then:
   - unplug the Pi's network cable: the relay drops within 2 s (100) or 5 s (tanks);
   - stop the OpenPLC runtime: same;
   - power-cycle the access point: same, and nothing comes back on until the PLC writes again.
3. Hang test: temporarily add `while (true) {}` behind a spare input and trigger it. The board
   must reset within about 2 s and come up with every relay off.
4. Meter each float's sense and set `LSL100_CLOSED_WHEN_WET` and `LSH_CLOSED_WHEN_WET` to match.
5. Before connecting any input, measure it at its highest state with the 12 V bus at 13 V: no pin
   may see more than 3.3 V.

"""Emulated CLICK PLUS PLCs: runs the three ladder programs on one PC, for the demo without hardware.

* PLC-100 (water/plc/click/plc100.py) serves the CLICK Modbus map to the HMI on port 5020
  (holding register n = DS n+1, so the HMI's register numbers are the real ones).
* PLC-200 and PLC-300 (water/plc/click/tower.py) serve on ports 5032 and 5033. PLC-100
  polls them with its own Send/Receive instructions over real Modbus TCP on localhost,
  so the traffic looks like the real network's.
* Each PLC's field I/O is wired to process_sim.py (ports 5021-5023), every 50 ms.
* The presenter's "offline" knob (panel.py offline 100|200|300 on) pulls that PLC's
  network cable: its Modbus server stops answering. The PLC itself keeps running.

On the real build the three CLICK PLUS CPUs replace this file; the HMI, simulator and attack
scripts point at 172.16.3.50 instead.

Run:  python clickplc.py
"""

from __future__ import annotations

import argparse
import asyncio
import logging

from pyclickplc.server import ClickServer
from pymodbus.client import AsyncModbusTcpClient

from click_station import Station
from process_sim import World
from tags import N_R100, N_TANK, PLC_PORT, RTU_PORTS, TOWER_PLC_PORTS, WORLD_PORT

log = logging.getLogger("clickplc")
SCAN_S = 0.05


class FieldLink:
    """The copper between one PLC and the simulated plant."""

    def __init__(self, site: int, host: str):
        self.site = site
        n = N_R100 if site == 100 else N_TANK
        self.n_di, self.n_ir = n["n_di"], n["n_ir"]
        self.client = AsyncModbusTcpClient(host, port=RTU_PORTS[site], timeout=1, retries=0,
                                           reconnect_delay=0, reconnect_delay_max=0)
        self.alive = 0
        self.ok = None

    async def read(self):
        try:
            if not self.client.connected:
                await self.client.connect()
            di = (await self.client.read_discrete_inputs(0, count=self.n_di)).bits[:self.n_di]
            ir = (await self.client.read_input_registers(0, count=self.n_ir)).registers
            self._state(True)
            return di, ir
        except Exception as exc:  # noqa: BLE001
            self._state(False, exc)
            return None

    async def write(self, coils: list[bool]):
        if not self.ok:
            return
        try:
            self.alive = (self.alive + 1) % 30000
            await self.client.write_coils(0, coils)
            await self.client.write_register(0, self.alive)
        except Exception as exc:  # noqa: BLE001
            self._state(False, exc)

    def _state(self, ok, exc=None):
        if ok != self.ok:
            if ok:
                log.info("PLC-%d field wiring connected to the simulator", self.site)
            else:
                log.warning("PLC-%d field wiring: simulator not reachable (%s)", self.site, exc)
                self.client.close()
        self.ok = ok


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1", help="address to serve Modbus on (0.0.0.0 for the network)")
    ap.add_argument("--port", type=int, default=PLC_PORT, help="PLC-100 Modbus port")
    ap.add_argument("--sim-host", default="127.0.0.1", help="where process_sim.py runs")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("pymodbus").setLevel(logging.CRITICAL)

    towers = {s: ("127.0.0.1" if args.host == "0.0.0.0" else args.host, TOWER_PLC_PORTS[s])
              for s in (200, 300)}
    st = Station(towers, realtime=True)
    servers = {100: ClickServer(st.provider100, host=args.host, port=args.port),
               200: ClickServer(st.provider[200], host=args.host, port=TOWER_PLC_PORTS[200]),
               300: ClickServer(st.provider[300], host=args.host, port=TOWER_PLC_PORTS[300])}
    for s, srv in servers.items():
        await srv.start()
    log.info("PLC-100 on %s:%d, PLC-200 on %d, PLC-300 on %d", args.host, args.port,
             TOWER_PLC_PORTS[200], TOWER_PLC_PORTS[300])
    links = {s: FieldLink(s, args.sim_host) for s in (100, 200, 300)}
    world = AsyncModbusTcpClient(args.sim_host, port=WORLD_PORT, timeout=1, retries=0)
    offline = 0
    loop = asyncio.get_running_loop()
    next_t = loop.time()
    while True:
        reads = await asyncio.gather(*(links[s].read() for s in (100, 200, 300)))
        for s, r in zip((100, 200, 300), reads):
            if r is not None:
                st.inputs_from_plant(s, *r)
        st.step()
        await asyncio.gather(*(links[s].write(st.outputs_to_plant(s)) for s in (100, 200, 300)))
        # presenter's network knob
        try:
            if not world.connected:
                await world.connect()
            mask = (await world.read_holding_registers(World.OFFLINE, count=1)).registers[0]
        except Exception:  # noqa: BLE001
            mask = offline
        if mask != offline:
            for s, bit in ((100, 1), (200, 2), (300, 4)):
                srv = servers[s]
                if mask & bit and not offline & bit:
                    await srv.stop()
                    log.warning("PLC-%d network cable pulled", s)
                elif offline & bit and not mask & bit:
                    await srv.start()
                    log.info("PLC-%d network cable back", s)
            offline = mask
        next_t += SCAN_S
        await asyncio.sleep(max(0.0, next_t - loop.time()))
        if loop.time() - next_t > 1.0:
            next_t = loop.time()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

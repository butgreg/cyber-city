"""Soft PLC: runs water/plc/water_station.st the way OpenPLC would, for PCs without OpenPLC.

* Executes the Structured Text program every 100 ms with st_interp.py (same file OpenPLC loads).
* Polls the RTUs as a Modbus TCP master using water/plc/modbus_master.json
  (the same layout as OpenPLC v4's Modbus master plugin).
* Serves OpenPLC's Modbus slave layout to the HMI on port 5020:
    coils = %QX, discrete inputs = %IX, input registers = %IW,
    holding registers 0-1023 = %QW, 1024-2047 = %MW.

On the real build, OpenPLC replaces this file; the HMI, simulator and attack
scripts do not change.

Run:  python softplc.py
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import time
from pathlib import Path

from pymodbus.client import AsyncModbusTcpClient

from modbus_image import ImageServer, ProcessImage
from st_interp import Interpreter
from tags import MW_BASE, PLC_PORT

log = logging.getLogger("softplc")
HERE = Path(__file__).resolve().parent
PLC_DIR = HERE.parent / "plc"


class OpenPlcImage:
    """OpenPLC-style located memory backed by a Modbus process image."""

    def __init__(self):
        self.img = ProcessImage(n_co=1024, n_di=1024, n_hr=MW_BASE + 64, n_ir=256)

    def _index(self, loc: str):
        area, kind = loc[1], loc[2]
        num = loc[3:]
        if kind == "X":
            byte, bit = num.split(".")
            return area, kind, int(byte) * 8 + int(bit)
        return area, kind, int(num)

    def get(self, loc: str):
        area, kind, n = self._index(loc)
        if kind == "X":
            return (self.img.di if area == "I" else self.img.co)[n]
        if area == "I":
            return self.img.ir[n]
        if area == "M":
            return self.img.hr[MW_BASE + n]
        return self.img.hr[n]

    def set(self, loc: str, value):
        area, kind, n = self._index(loc)
        if kind == "X":
            (self.img.di if area == "I" else self.img.co)[n] = bool(value)
        elif area == "I":
            self.img.ir[n] = int(value) & 0xFFFF
        elif area == "M":
            self.img.hr[MW_BASE + n] = int(value) & 0xFFFF
        else:
            self.img.hr[n] = int(value) & 0xFFFF


class RtuLink:
    """One Modbus slave device from modbus_master.json."""

    def __init__(self, dev: dict, mem: OpenPlcImage, host_override: str | None):
        cfg = dev["config"]
        self.name = dev["name"]
        self.mem = mem
        self.unit = cfg.get("slave_id", 1)
        self.points = cfg["io_points"]
        host = host_override or cfg["host"]
        self.client = AsyncModbusTcpClient(host, port=cfg["port"], timeout=cfg["timeout_ms"] / 1000,
                                           retries=0, reconnect_delay=0, reconnect_delay_max=0)
        self.ok = None

    def _locs(self, start: str, n: int) -> list[str]:
        area, kind, idx = self.mem._index(start)
        if kind == "X":
            return [f"%{area}X{(idx + i) // 8}.{(idx + i) % 8}" for i in range(n)]
        return [f"%{area}W{idx + i}" for i in range(n)]

    async def poll(self):
        """Read inputs. On failure keep the last values (OpenPLC 'keep last value')."""
        try:
            if not self.client.connected:
                await self.client.connect()
                if not self.client.connected:
                    raise ConnectionError("no connection")
            for p in self.points:
                fc, off, n = p["fc"], int(p["offset"], 16), p["len"]
                if fc in (1, 2, 3, 4):
                    call = {1: self.client.read_coils, 2: self.client.read_discrete_inputs,
                            3: self.client.read_holding_registers, 4: self.client.read_input_registers}[fc]
                    rr = await call(off, count=n, device_id=self.unit)
                    if rr.isError():
                        raise ConnectionError(str(rr))
                    vals = rr.bits[:n] if fc in (1, 2) else rr.registers
                    for loc, v in zip(self._locs(p["iec_location"], n), vals):
                        self.mem.set(loc, v)
            self._state(True)
        except Exception as exc:  # noqa: BLE001
            self._state(False, exc)

    async def write(self):
        if not self.ok:
            return
        try:
            for p in self.points:
                fc, off, n = p["fc"], int(p["offset"], 16), p["len"]
                vals = [self.mem.get(loc) for loc in self._locs(p["iec_location"], n)]
                if fc in (5, 15):
                    rr = await self.client.write_coils(off, [bool(v) for v in vals], device_id=self.unit)
                elif fc in (6, 16):
                    rr = await self.client.write_registers(off, [int(v) & 0xFFFF for v in vals],
                                                           device_id=self.unit)
                else:
                    continue
                if rr.isError():
                    raise ConnectionError(str(rr))
        except Exception as exc:  # noqa: BLE001
            self._state(False, exc)

    def _state(self, ok, exc=None):
        if ok != self.ok:
            if ok:
                log.info("%s link up", self.name)
            else:
                log.warning("%s link down: %s", self.name, exc)
                self.client.close()
        self.ok = ok


async def scan_loop(interp: Interpreter, links: list[RtuLink]):
    period = interp.task_ms / 1000
    last = time.monotonic()
    while True:
        t0 = time.monotonic()
        await asyncio.gather(*(link.poll() for link in links))
        interp.scan(int(round((t0 - last) * 1000)))
        last = t0
        await asyncio.gather(*(link.write() for link in links))
        await asyncio.sleep(max(0.0, period - (time.monotonic() - t0)))


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--program", default=str(PLC_DIR / "water_station.st"))
    ap.add_argument("--master-config", default=str(PLC_DIR / "modbus_master.json"))
    ap.add_argument("--rtu-host", help="override every RTU host (default: as in the master config)")
    ap.add_argument("--host", default="127.0.0.1", help="address to serve Modbus on (0.0.0.0 for the network)")
    ap.add_argument("--port", type=int, default=PLC_PORT)
    ap.add_argument("--log-writes", action="store_true", help="log every Modbus write from clients")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("pymodbus").setLevel(logging.CRITICAL)

    mem = OpenPlcImage()
    interp = Interpreter(Path(args.program).read_text(), io=mem)
    links = [RtuLink(d, mem, args.rtu_host) for d in json.loads(Path(args.master_config).read_text())]

    def on_write(table, addr, values):
        if args.log_writes and not (table == "hr" and addr == MW_BASE):   # skip the HMI heartbeat
            log.info("WRITE %s[%d] = %s", table, addr, values)
        return None

    server = ImageServer(mem.img, args.host, args.port, on_write=on_write, name="softplc")
    log.info("running %s every %d ms, Modbus on %s:%d", Path(args.program).name, interp.task_ms,
             args.host, args.port)
    await asyncio.gather(server.serve_forever(), scan_loop(interp, links))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

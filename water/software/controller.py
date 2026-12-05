"""Software PLC for the water storage tank.

* Polls the field I/O board (ESP32, or process_sim.py) over Modbus TCP.
* Runs control_logic.ControlLogic every scan (default 200 ms).
* Serves its own Modbus TCP interface for the HMI (default port 5020).

Every write from a Modbus client is logged (the command audit trail) and
checked: while the station is in LOCAL, remote writes other than the HMI
heartbeat and alarm ACK are refused with Modbus exception 7
(NEGATIVE ACKNOWLEDGE), and setpoints outside sensible limits are refused
with exception 3 (ILLEGAL VALUE). Both show up in a packet capture.

Run:  python controller.py             (see --help for options)
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import time

from pymodbus.client import AsyncModbusTcpClient
from pymodbus.constants import ExcCodes

from control_logic import ControlLogic, FieldInputs
from modbus_image import ImageServer, ProcessImage
from tags import (CONTROLLER_PORT, DEFAULTS, FIELD_PORT, N_CTRL, CtrlCO,
                  CtrlHR, CtrlIR, FieldCO, FieldDI, FieldHR, FieldIR)

log = logging.getLogger("controller")

# GUESS: ACK and RESET stay allowed in LOCAL because the model has no physical reset button
ALWAYS_ALLOWED = {("hr", CtrlHR.HMI_HEARTBEAT), ("co", CtrlCO.ACK), ("co", CtrlCO.RESET)}
LIMITS = {  # register: (min, max)
    CtrlHR.MODE_REQUEST: (0, 2),
    CtrlHR.START_LEVEL_X10: (50, 900),
    CtrlHR.STOP_LEVEL_X10: (100, 950),
    CtrlHR.HI_ALARM_X10: (100, 1000),
    CtrlHR.LO_ALARM_X10: (0, 900),
    CtrlHR.MIN_RUN_S: (0, 600),
    CtrlHR.MIN_OFF_S: (0, 600),
    CtrlHR.VALVE_REQUEST: (0, 1),
    CtrlHR.VENDOR_TEST: (0, 1),
}


def make_write_hook(image: ProcessImage):
    def name(table, addr):
        enum = CtrlCO if table == "co" else CtrlHR
        try:
            return enum(addr).name
        except ValueError:
            return f"{table}{addr}"

    def on_write(table: str, address: int, values: list):
        regs = [(table, address + i, v) for i, v in enumerate(values)]
        local = bool(image.ir[CtrlIR.LOCAL])
        quiet = all((t, a) in ALWAYS_ALLOWED for t, a, _ in regs)
        if local and not quiet:
            log.warning("REFUSED (station in LOCAL): %s",
                        ", ".join(f"{name(t, a)}={v}" for t, a, v in regs))
            return ExcCodes.NEGATIVE_ACKNOWLEDGE
        if table == "hr":
            proposed = list(image.hr)
            for _, a, v in regs:
                lo, hi = LIMITS.get(a, (0, 65535))
                if not lo <= v <= hi:
                    log.warning("REFUSED (out of range %d..%d): %s=%d", lo, hi, name(table, a), v)
                    return ExcCodes.ILLEGAL_VALUE
                proposed[a] = v
            if proposed[CtrlHR.START_LEVEL_X10] + 50 > proposed[CtrlHR.STOP_LEVEL_X10]:
                log.warning("REFUSED: start level must be at least 5 % below stop level")
                return ExcCodes.ILLEGAL_VALUE
        if not quiet:
            log.info("WRITE %s", ", ".join(f"{name(t, a)}={v}" for t, a, v in regs))
        return None
    return on_write


class FieldLink:
    """Modbus client to the I/O board, with reconnect."""

    def __init__(self, host: str, port: int, timeout: float):
        self.client = AsyncModbusTcpClient(host, port=port, timeout=timeout, retries=0,
                                           reconnect_delay=0, reconnect_delay_max=0)
        self.ok = None
        self.watchdog = 0

    async def read(self) -> FieldInputs | None:
        try:
            if not self.client.connected:
                await self.client.connect()
                if not self.client.connected:
                    raise ConnectionError("not connected")
            di = await self.client.read_discrete_inputs(0, count=len(FieldDI))
            ir = await self.client.read_input_registers(0, count=len(FieldIR))
            if di.isError() or ir.isError():
                raise ConnectionError(f"exception response {di if di.isError() else ir}")
            b, r = di.bits, ir.registers
            inp = FieldInputs(
                float_low_wet=b[FieldDI.FLOAT_LOW_WET],
                float_high_wet=b[FieldDI.FLOAT_HIGH_WET],
                float_hh_wet=b[FieldDI.FLOAT_HH_WET],
                pump_running=b[FieldDI.PUMP_RUNNING],
                sel_local=b[FieldDI.SEL_LOCAL],
                hoa_hand=b[FieldDI.HOA_HAND],
                hoa_auto=b[FieldDI.HOA_AUTO],
                reservoir_low=b[FieldDI.RESERVOIR_LOW],
                hh_relay_tripped=b[FieldDI.HH_RELAY_TRIPPED],
                valve_open=b[FieldDI.VALVE_OPEN],
                ultrasonic_mm=r[FieldIR.ULTRASONIC_MM],
                outflow_ml_min=r[FieldIR.OUTFLOW_ML_MIN],
            )
            self._set_ok(True)
            return inp
        except Exception as exc:  # noqa: BLE001 - any failure is a comms failure
            self._set_ok(False, exc)
            return None

    async def write(self, out) -> None:
        if not self.ok:
            return
        try:
            self.watchdog = (self.watchdog + 1) & 0xFFFF
            await self.client.write_coils(0, [out.pump_run, out.beacon, out.outlet_valve])
            await self.client.write_register(FieldHR.WATCHDOG, self.watchdog)
        except Exception as exc:  # noqa: BLE001
            self._set_ok(False, exc)

    def _set_ok(self, ok: bool, exc=None):
        if ok != self.ok:
            if ok:
                log.info("field I/O link up")
            else:
                log.warning("field I/O link down: %s", exc)
                self.client.close()
        self.ok = ok


async def scan_loop(logic: ControlLogic, link: FieldLink, period: float):
    last = time.monotonic()
    while True:
        t0 = time.monotonic()
        inp = await link.read()
        out = logic.scan(inp, t0 - last)
        last = t0
        await link.write(out)
        await asyncio.sleep(max(0.0, period - (time.monotonic() - t0)))


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--field-host", default="127.0.0.1", help="I/O board address")
    ap.add_argument("--field-port", type=int, default=FIELD_PORT)
    ap.add_argument("--host", default="127.0.0.1",
                    help="address to serve the HMI on (use 0.0.0.0 to allow other machines)")
    ap.add_argument("--port", type=int, default=CONTROLLER_PORT)
    ap.add_argument("--scan-ms", type=int, default=200)
    ap.add_argument("--log-file", help="also write the event/audit log to this file")
    args = ap.parse_args()
    handlers = [logging.StreamHandler()]
    if args.log_file:
        handlers.append(logging.FileHandler(args.log_file))
    logging.basicConfig(level=logging.INFO, handlers=handlers,
                        format="%(asctime)s %(name)-10s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("pymodbus").setLevel(logging.CRITICAL)

    image = ProcessImage(**N_CTRL)
    for reg, val in DEFAULTS.items():
        image.hr[reg] = int(val)
    logic = ControlLogic(image)
    link = FieldLink(args.field_host, args.field_port, timeout=max(0.3, args.scan_ms / 1000))
    server = ImageServer(image, args.host, args.port, on_write=make_write_hook(image), name="controller")
    log.info("controller serving HMI on %s:%d, field I/O at %s:%d, scan %d ms",
             args.host, args.port, args.field_host, args.field_port, args.scan_ms)
    await asyncio.gather(server.serve_forever(), scan_loop(logic, link, args.scan_ms / 1000))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

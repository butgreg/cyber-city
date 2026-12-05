"""Small Modbus TCP server helper shared by the simulator and the controller.

The application owns a plain Python "process image" (four lists: coils,
discrete inputs, holding registers, input registers). A pymodbus server
serves that image to clients. Every read copies the image into pymodbus,
and every write from a client is copied into the image and reported to an
optional callback, so the application can log or reject commands.

Why this wrapper: pymodbus 3.x is moving from ModbusDeviceContext/DataBlock
to SimDevice/SimData (v4). Keeping all pymodbus-specific code here means the
rest of the project does not change if that API moves again.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Callable

from pymodbus.constants import ExcCodes
from pymodbus.server import ModbusTcpServer
from pymodbus.simulator import DataType, SimData, SimDevice
from pymodbus.simulator.simutils import SimUtils

log = logging.getLogger(__name__)

# function code -> table name
_FC_TABLE = {1: "co", 5: "co", 15: "co", 2: "di", 3: "hr", 6: "hr", 16: "hr",
             23: "hr", 4: "ir"}
WRITE_FCS = {5, 6, 15, 16, 23}

# on_write(table, address, values) -> None to accept, or an ExcCodes to reject
WriteHook = Callable[[str, int, list], "ExcCodes | None"]


class ProcessImage:
    """Plain lists the application reads and writes directly."""

    def __init__(self, n_co: int, n_di: int, n_hr: int, n_ir: int):
        # round bit tables up to whole 16-bit words (pymodbus packs bits)
        self.co = [False] * _round16(n_co)
        self.di = [False] * _round16(n_di)
        self.hr = [0] * n_hr
        self.ir = [0] * n_ir
        self.sizes = {"co": n_co, "di": n_di, "hr": n_hr, "ir": n_ir}


def _round16(n: int) -> int:
    return max(16, (n + 15) // 16 * 16)


def _u16(v: int) -> int:
    """Clamp/convert to an unsigned 16-bit register value (negatives as two's complement)."""
    return int(v) & 0xFFFF


class ImageServer:
    """Serve a ProcessImage over Modbus TCP (one device id, any id accepted)."""

    def __init__(self, image: ProcessImage, host: str, port: int,
                 on_write: WriteHook | None = None, name: str = "modbus"):
        self.image = image
        self.on_write = on_write
        self.name = name
        #: set True to make the device stop answering (simulates a dead link)
        self.offline = False
        im = image
        simdata = (
            [SimData(0, values=[False] * len(im.co), datatype=DataType.BITS)],
            [SimData(0, values=[False] * len(im.di), datatype=DataType.BITS)],
            [SimData(0, values=[0] * len(im.hr), datatype=DataType.REGISTERS)],
            [SimData(0, values=[0] * len(im.ir), datatype=DataType.REGISTERS)],
        )
        device = SimDevice(id=0, simdata=simdata, action=self._action)
        self.server = ModbusTcpServer(device, address=(host, port))

    async def _action(self, func_code, start_address, address, count,
                      current_registers, set_values):
        if self.offline:
            return ExcCodes.GATEWAY_NO_RESPONSE
        table = _FC_TABLE.get(func_code)
        if table is None:
            return ExcCodes.ILLEGAL_FUNCTION
        size = self.image.sizes[table]
        n = len(set_values) if set_values else count
        if address < 0 or address + n > size:
            return ExcCodes.ILLEGAL_ADDRESS
        if set_values is not None and func_code in WRITE_FCS:
            if table in ("di", "ir"):
                return ExcCodes.ILLEGAL_FUNCTION
            values = [bool(v) for v in set_values] if table == "co" else [int(v) for v in set_values]
            if self.on_write:
                rejected = self.on_write(table, address, values)
                if rejected:
                    return rejected
            getattr(self.image, table)[address:address + len(values)] = values
        # refresh pymodbus' copy of the whole table from the image
        src = getattr(self.image, table)
        if table in ("co", "di"):
            words = SimUtils.bitsToRegisters([bool(b) for b in src])
        else:
            words = [_u16(v) for v in src]
        current_registers[: len(words)] = words
        return None

    async def serve_forever(self):
        log.info("%s listening on %s", self.name, self.server.comm_params.source_address)
        await self.server.serve_forever()


def s16(v: int) -> int:
    """Interpret an unsigned 16-bit register as signed."""
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v

"""The three CLICK PLUS PLCs of the water station, emulated with pyrung.

Used by clickplc.py (live, on one PC) and by the tests (stepped, no network).

* Programs: water/plc/click/plc100.py (PLC-100, pump station and controller) and
  water/plc/click/tower.py (PLC-200 Tank A and PLC-300 Tank B run the same program).
* Field I/O: each PLC's inputs and outputs are wired to the simulated plant
  (process_sim.py) through FieldLink, which stands in for the copper.
* PLC-100 reaches the towers with real CLICK Send/Receive instructions. Live, they are
  Modbus TCP requests to the emulated tower PLCs. In the tests, VirtualNetwork answers them
  in memory so a run is repeatable and fast.
"""

from __future__ import annotations

import itertools
import sys
from concurrent.futures import Future
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "plc" / "click"))

import plc100 as plc100_prog  # noqa: E402
import tower as tower_prog  # noqa: E402
from pyrung import PLC  # noqa: E402
from pyrung.click import ClickDataProvider  # noqa: E402
from pyrung.core.instruction.send_receive import _core as _sr  # noqa: E402
from pyrung.core.instruction.send_receive.backends import _RequestResult  # noqa: E402

from tags import R100CO, R100DI, R100IR, TankCO, TankDI  # noqa: E402

NODE_V = 6.0        # a powered 12 V node read through the 10k/10k divider


class VirtualNetwork:
    """Answers the Send/Receive instructions of the PLCs in this process, in memory.

    Hosts registered here never reach the real network. Each answer is ready at once,
    so the instruction completes on the PLC's next scan. ``cut`` holds hosts whose
    cable is pulled: their requests fail.
    """

    _installed = False
    _hosts: dict[tuple[str, int], ClickDataProvider] = {}
    _real_send = _sr._submit_click_send_request
    _real_recv = _sr._submit_click_receive_request
    cut: set[tuple[str, int]] = set()

    @classmethod
    def install(cls):
        if cls._installed:
            return
        cls._installed = True

        def send(*, host, port, device_id, bank, addresses, values):
            prov = cls._hosts.get((host, port))
            if prov is None:
                return cls._real_send(host=host, port=port, device_id=device_id, bank=bank,
                                      addresses=addresses, values=values)
            ok = (host, port) not in cls.cut
            if ok:
                for addr, val in zip(addresses, values):
                    prov.write(f"{bank}{addr}", val)
            return _done(_RequestResult(ok=ok, exception_code=0))

        def recv(*, host, port, device_id, bank, start, end):
            prov = cls._hosts.get((host, port))
            if prov is None:
                return cls._real_recv(host=host, port=port, device_id=device_id, bank=bank,
                                      start=start, end=end)
            if (host, port) in cls.cut:
                return _done(_RequestResult(ok=False, exception_code=0))
            vals = tuple(prov.read(f"{bank}{n}") for n in range(start, end + 1))
            return _done(_RequestResult(ok=True, exception_code=0, values=vals))

        _sr._submit_click_send_request = send
        _sr._submit_click_receive_request = recv

    @classmethod
    def register(cls, host: str, port: int, provider: ClickDataProvider):
        cls.install()
        cls._hosts[(host, port)] = provider


def _done(result) -> Future:
    f: Future = Future()
    f.set_result(result)
    return f


_ids = itertools.count(1)


class Station:
    """PLC-100, PLC-200 and PLC-300 with their programs.

    ``towers``: {200: (host, port), 300: (host, port)} where PLC-100 finds the towers.
    Leave it out for an in-memory station (tests).
    """

    def __init__(self, towers: dict[int, tuple[str, int]] | None = None, *, dt: float | None = 0.1,
                 realtime: bool = False):
        virtual = towers is None
        if virtual:
            n = next(_ids)
            towers = {200: (f"sim{n}-plc200", 502), 300: (f"sim{n}-plc300", 502)}
        self.towers = towers
        kw = dict(realtime=True) if realtime else dict(dt=dt)
        logic, self.map100, self.t100 = plc100_prog.build(
            tower_a=("PLC-200", *towers[200]), tower_b=("PLC-300", *towers[300]))
        self.plc100 = PLC(logic, history=0, **kw)
        tlogic, self.map_tower, self.ttags = tower_prog.build()
        self.tower = {s: PLC(tlogic, history=0, **kw) for s in (200, 300)}
        self.provider100 = ClickDataProvider(self.plc100, tag_map=self.map100)
        self.provider = {s: ClickDataProvider(p, tag_map=self.map_tower) for s, p in self.tower.items()}
        if virtual:
            for s, (host, port) in towers.items():
                VirtualNetwork.register(host, port, self.provider[s])

    # ---------------------------------------------------------------- network helpers
    def cut(self, site: int, cut: bool = True):
        """Pull (or plug back) the Ethernet cable of tower PLC ``site`` (in-memory station)."""
        key = self.towers[site]
        if cut:
            VirtualNetwork.cut.add(key)
        else:
            VirtualNetwork.cut.discard(key)

    # ---------------------------------------------------------------- field wiring
    def inputs_from_plant(self, site: int, di, ir=None):
        """Copy one site's field signals (process_sim RTU image order) onto the PLC inputs."""
        if site == 100:
            t = self.t100
            self.plc100.patch({
                t.hand: bool(di[R100DI.HAND]), t.auto: bool(di[R100DI.AUTO]),
                t.local_sw: bool(di[R100DI.LOCAL]), t.k1_ok: bool(di[R100DI.K1_CHAIN_OK]),
                t.running: bool(di[R100DI.PUMP_RUNNING]),
                t.estop_v: NODE_V if di[R100DI.ESTOP_OK] else 0.0,
                t.lsl100: bool(di[R100DI.LSL_WET]), t.fd: bool(di[R100DI.FD]),
            })
            if ir is not None:
                # The simulator gives FT-101 as mL/min, not pulses, and a 100 ms scan cannot
                # see ~80 pulses a second. Hold the counter at the pulses one second would
                # bring, so the ladder's own rate rung turns them into mL/min.
                k = max(1, int(self.plc100.live_value(t.H[plc100_prog.FT_K])))
                ml_min = max(0, int(ir[R100IR.FT101_ML_MIN]))
                self.plc100.force(t.ft_cnt.Acc, round(ml_min * 100 / (k * 60)))
        else:
            t = self.ttags
            self.tower[site].patch({
                t["lsl"]: bool(di[TankDI.LSL_WET]), t["below"]: not bool(di[TankDI.START_WET]),
                t["stop"]: bool(di[TankDI.STOP_WET]), t["lshh"]: bool(di[TankDI.LSHH_HEALTHY]),
                t["fill_v"]: NODE_V if di[TankDI.FILL_POWERED] else 0.0,
                t["supply_v"]: NODE_V if di[TankDI.SUPPLY_POWERED] else 0.0,
            })

    def outputs_to_plant(self, site: int) -> list[bool]:
        """One site's relay outputs, in process_sim RTU coil order."""
        if site == 100:
            p, t = self.plc100, self.t100
            co = [False] * 3
            co[R100CO.P101_RUN] = bool(p.live_value(t.y_pump))
            co[R100CO.XA100_BEACON] = bool(p.live_value(t.y_beacon))
            co[R100CO.XA101_HORN] = bool(p.live_value(t.y_horn))
            return co
        p, t = self.tower[site], self.ttags
        co = [False] * 2
        co[TankCO.FILL_OPEN] = bool(p.live_value(t["fill_out"]))
        co[TankCO.SUPPLY_OPEN] = bool(p.live_value(t["supply_out"]))
        return co

    def step(self):
        # towers first, so PLC-100's requests this scan see their latest scan
        for p in (*self.tower.values(), self.plc100):
            p.step()

    # ---------------------------------------------------------------- HMI-side access (DS = HR + 1)
    def hr(self, n: int) -> int:
        return int(self.provider100.read(f"DS{n + 1}"))

    def write_hr(self, n: int, value: int):
        v = int(value) & 0xFFFF
        self.provider100.write(f"DS{n + 1}", v - 0x10000 if v > 32767 else v)

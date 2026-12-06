"""Simulated three-tank water system with the field wiring of its three CLICK PLCs.

Stands in for the physical model. Each "field I/O" image is the copper at one PLC
(its input terminals and relay outputs), not a network device:

  PLC-100 field I/O  port 5021   pump station: reservoir T-100, pump P-101, FT-101, HOA/Local, E-stop
  PLC-200 field I/O  port 5022   Tank A (west): T-200, XV-201 fill, XV-202 supply, floats
  PLC-300 field I/O  port 5023   Tank B (east): T-300, XV-301 fill, XV-302 supply, floats
  WORLD              port 5029   presenter knobs and the true levels (see panel.py)

clickplc.py (the emulated PLCs) reads and writes these images; the HMI never does.

Hard-wired behaviour modelled here, because it is wiring, not software:
  * K1 chain: E-stop released, board down and LSLL-100 float wet, in series with the pump.
  * HOA OFF: pump cannot run. HAND: pump runs without the PLC. AUTO: the PLC's coil runs it.
  * Each LSHH float drops relay K-201/K-301 and cuts its tank's fill-valve coil.
  * No pump bypass (v0.4): with no fill valve open the pump dead-heads and FT-101 reads 0.
  * Each tank overflows at 125 mm back to the reservoir. The reservoir has floats only.

PLC stopped or dead: a CLICK turns its outputs off in STOP. The PLC side writes a
changing count to holding register 0 of its image every scan; if it stops for 1 s, every
output of that site drops. (Loss of the network between PLC-100 and a tower is handled
by the tower PLC's own ladder, not here.)

Run:  python process_sim.py      (--speed 4 runs the water 4x faster)
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import math
import random
import time

from modbus_image import ImageServer, ProcessImage, s16
from tags import (N_R100, N_TANK, RES_LSL_MM, RES_LSLL_MM, RES_ML_PER_MM, RTU_PORTS, TANK_HH_MM,
                  TANK_LSL_MM, TANK_START_MM, TANK_STOP_MM, TANK_ML_PER_MM, TANK_OVERFLOW_MM, WORLD_PORT, R100CO, R100DI, R100IR, TankCO,
                  TankDI, TankIR)

log = logging.getLogger("sim")

# Hydraulics (v0.5 design numbers; GUESSES until the bench test)
PUMP_DELIVERY_ML_MIN = 800.0    # throttled delivery with a fill valve open
SPLIT_A = 0.55                  # share to Tank A when both fill valves are open (uneven on purpose)
TOTAL_WATER_ML = 8900.0         # in the loop (no line hold-up modelled)
PUMP_DRY_MM = 25.0              # below this the pump sucks air
DEMAND_REF_MM = 70.0            # needle valves set at this level
FLOAT_HYST_MM = 1.0
OVERFLOW_ML_MIN = 1500.0        # GUESS: 3/8 in bulkhead and 1/2 in OD overflow tube (prove it on the bench)
TANK_LID_MM = 140               # jar inside height: above this, water leaves through the lid holes


class World:
    """Presenter knobs (holding registers on port 5029)."""
    DEMAND_A = 0        # mL/min at 70 mm (needle valve setting)
    DEMAND_B = 1
    SEL_LOCAL = 2       # 1 = LOCAL
    HOA = 3             # 0 OFF, 1 HAND, 2 AUTO
    ESTOP = 4           # 1 = pressed
    BOARD_UP = 5        # 1 = board lifted
    PUMP_FAIL = 6       # 1 = pump will not run
    LEAK_ML_MIN = 7     # water lost from the reservoir
    REFILL = 8          # write 1: restore the inventory
    OFFLINE = 9         # bitmask: 1 PLC-100, 2 PLC-200, 4 PLC-300 network cable pulled (clickplc.py)
    STOP_STUCK_DRY = 10  # bitmask: 2 LSH-201, 4 LSH-301 fill-stop float stuck dry
    STOP_STUCK_WET = 11  # bitmask: 2 LSH-201, 4 LSH-301 fill-stop float stuck wet
    FILL_LEAK = 12      # bitmask: 2 Tank A, 4 Tank B fill tube off at the valve house (water spills)
    PUMP_WELDED = 13    # 1 = pump interposing relay KP-101 welded closed (pump commanded whatever the PLC says)
    FILL_STUCK = 14     # bitmask: 2 XV-201, 4 XV-301 will not open
    LSHH_STUCK = 15     # bitmask: 2 LSHH-201, 4 LSHH-301 stuck dry (backstop fails)
    N_HR = 16
    # input registers: true values
    TRUE_A = 0          # mm x10
    TRUE_B = 1
    TRUE_RES = 2
    OVERFLOWED_ML = 3   # total that has gone down an overflow
    TOTAL_ML = 4
    SPILLED_ML = 5      # water that left the loop onto the board (fill leak, jar over the lid)
    N_IR = 6


class Rtu:
    def __init__(self, site: int, image: ProcessImage, wd_timeout: float):
        self.site = site
        self.image = image
        self.wd_timeout = wd_timeout
        self.last_wd = None
        self.last_wd_change = time.monotonic()
        self.failsafe = False
        self.hb = 0
        self.server: ImageServer | None = None

    def watchdog(self, now: float) -> bool:
        wd = self.image.hr[0]
        if wd != self.last_wd:
            self.last_wd, self.last_wd_change = wd, now
        lost = now - self.last_wd_change > self.wd_timeout
        if lost != self.failsafe:
            log.warning("PLC-%d: %s", self.site, "stopped, outputs off" if lost else "running again")
        self.failsafe = lost
        return lost


class Plant:
    def __init__(self, speed: float):
        self.speed = speed
        self.a = 70.0                   # tank levels, mm (v0.5 jar)
        self.b = 70.0
        self.res = (TOTAL_WATER_ML - (self.a + self.b) * TANK_ML_PER_MM) / RES_ML_PER_MM
        self.overflowed = 0.0
        self.spilled = 0.0
        self.lshh_ok = {200: True, 300: True}
        self.lsll_wet = True
        self.lsl_wet = True
        self.floats = {}
        self.world = ProcessImage(n_co=1, n_di=1, n_hr=World.N_HR, n_ir=World.N_IR)
        w = self.world.hr
        w[World.DEMAND_A] = 150
        w[World.DEMAND_B] = 150
        w[World.HOA] = 2
        self.rtus = {100: Rtu(100, ProcessImage(**N_R100), 1.0),
                     200: Rtu(200, ProcessImage(**N_TANK), 1.0),
                     300: Rtu(300, ProcessImage(**N_TANK), 1.0)}
        self.rtus[200].image.co[TankCO.SUPPLY_OPEN] = True
        self.rtus[300].image.co[TankCO.SUPPLY_OPEN] = True
        self.pump_running = False
        self.flow = 0.0

    def refill(self):
        self.a = self.b = 70.0
        self.res = (TOTAL_WATER_ML - (self.a + self.b) * TANK_ML_PER_MM) / RES_ML_PER_MM
        self.overflowed = 0.0
        self.spilled = 0.0

    def float_wet(self, key, level: float, at_mm: float) -> bool:
        """Float switch with 1 mm hysteresis."""
        was = self.floats.get(key, level >= at_mm)
        wet = level >= (at_mm - FLOAT_HYST_MM if was else at_mm)
        self.floats[key] = wet
        return wet

    def step(self, dt_real: float, now: float | None = None):
        dt = dt_real * self.speed
        now = time.monotonic() if now is None else now
        w = self.world.hr
        if w[World.REFILL]:
            self.refill()
            w[World.REFILL] = 0

        r100, r200, r300 = (self.rtus[s] for s in (100, 200, 300))
        # ---- floats and hard-wired chain
        self.lsll_wet = self.res >= RES_LSLL_MM - (0 if self.lsll_wet else -FLOAT_HYST_MM)
        self.lsl_wet = self.res >= RES_LSL_MM - (0 if self.lsl_wet else -FLOAT_HYST_MM)
        estop_ok = not w[World.ESTOP] and not w[World.BOARD_UP]
        k1 = estop_ok and self.lsll_wet
        for site, lvl in ((200, self.a), (300, self.b)):
            stuck = w[World.LSHH_STUCK] & {200: 2, 300: 4}[site]
            healthy = self.lshh_ok[site]
            healthy = lvl < TANK_HH_MM - (0 if healthy else FLOAT_HYST_MM)
            self.lshh_ok[site] = healthy or bool(stuck)

        # ---- PLC relay outputs (all off while that PLC is stopped)
        if r100.watchdog(now):
            r100.image.co[:] = [False] * len(r100.image.co)      # PLC-100 stopped: outputs off
        pump_coil = r100.image.co[R100CO.P101_RUN] or bool(w[World.PUMP_WELDED])
        hoa = w[World.HOA]
        self.pump_running = k1 and not w[World.PUMP_FAIL] and (hoa == 1 or (hoa == 2 and pump_coil))
        fill = {}
        supply = {}
        for site, rtu in ((200, r200), (300, r300)):
            if rtu.watchdog(now):
                rtu.image.co[:] = [False] * len(rtu.image.co)     # tower PLC stopped: outputs off
            stuck = w[World.FILL_STUCK] & {200: 2, 300: 4}[site]
            fill[site] = rtu.image.co[TankCO.FILL_OPEN] and self.lshh_ok[site] and not stuck
            supply[site] = rtu.image.co[TankCO.SUPPLY_OPEN]
            if hoa == 1 and k1:
                fill[site] = self.lshh_ok[site] and not stuck    # K-HAND opens it in hardware
            fill[site + 1] = (rtu.image.co[TankCO.FILL_OPEN] or (hoa == 1 and k1)) and self.lshh_ok[site]
        # K-FD sits in the common feed (damage review H7): in HAND and AUTO the pump only
        # runs while a fill valve has power, so it can never dead-head
        if not (fill[201] or fill[301]):
            self.pump_running = False

        # ---- hydraulics
        primed = self.res > PUMP_DRY_MM
        delivered = PUMP_DELIVERY_ML_MIN if (self.pump_running and primed and (fill[200] or fill[300])) else 0.0
        if fill[200] and fill[300]:
            to_a, to_b = delivered * SPLIT_A, delivered * (1 - SPLIT_A)
        else:
            to_a, to_b = (delivered, 0.0) if fill[200] else (0.0, delivered)
        k = dt / 60.0
        leak = w[World.FILL_LEAK]
        if leak & 2:
            self.spilled += to_a * k
        if leak & 4:
            self.spilled += to_b * k
        # water that spills off a broken fill line leaves the reservoir but never reaches the jar
        res_spill = (to_a if leak & 2 else 0.0) + (to_b if leak & 4 else 0.0)
        if leak & 2:
            to_a = 0.0
        if leak & 4:
            to_b = 0.0
        self.flow = delivered
        dem_a = w[World.DEMAND_A] * math.sqrt(max(self.a, 0) / DEMAND_REF_MM) if supply[200] else 0.0
        dem_b = w[World.DEMAND_B] * math.sqrt(max(self.b, 0) / DEMAND_REF_MM) if supply[300] else 0.0
        da = min(dem_a * k, self.a * TANK_ML_PER_MM)
        db = min(dem_b * k, self.b * TANK_ML_PER_MM)
        a_ml = self.a * TANK_ML_PER_MM + to_a * k - da
        b_ml = self.b * TANK_ML_PER_MM + to_b * k - db
        res_ml = self.res * RES_ML_PER_MM - (to_a + to_b + res_spill) * k + da + db
        for name in ("a", "b"):
            ml = a_ml if name == "a" else b_ml
            # the overflow standpipe passes at most OVERFLOW_ML_MIN (damage review H3);
            # anything above the lid leaves through the lid holes onto the board
            over = min(max(0.0, ml - TANK_OVERFLOW_MM * TANK_ML_PER_MM), OVERFLOW_ML_MIN * k)
            if over:
                self.overflowed += over
                res_ml += over
                ml -= over
            lid = max(0.0, ml - TANK_LID_MM * TANK_ML_PER_MM)
            if lid:
                self.spilled += lid
                ml -= lid
            setattr(self, name, ml / TANK_ML_PER_MM)
        res_ml = max(0.0, res_ml - w[World.LEAK_ML_MIN] * k)
        self.res = res_ml / RES_ML_PER_MM

        # ---- publish PLC-100 field inputs
        i = r100.image
        i.di[R100DI.HAND] = hoa == 1
        i.di[R100DI.AUTO] = hoa == 2
        i.di[R100DI.LOCAL] = bool(w[World.SEL_LOCAL])
        i.di[R100DI.K1_CHAIN_OK] = k1
        i.di[R100DI.PUMP_RUNNING] = self.pump_running
        i.di[R100DI.ESTOP_OK] = estop_ok
        i.di[R100DI.LSL_WET] = self.lsl_wet
        i.di[R100DI.FD] = fill[201] or fill[301]
        i.ir[R100IR.FT101_ML_MIN] = int(delivered + random.uniform(-15, 15)) if delivered else 0
        r100.hb = (r100.hb + 1) % 30000
        i.ir[R100IR.HEARTBEAT] = r100.hb
        # ---- publish tower field inputs
        for site, rtu, lvl, bit in ((200, r200, self.a, 2), (300, r300, self.b, 4)):
            i = rtu.image
            i.di[TankDI.LSL_WET] = self.float_wet((site, "lsl"), lvl, TANK_LSL_MM)
            i.di[TankDI.START_WET] = self.float_wet((site, "start"), lvl, TANK_START_MM)
            stop = self.float_wet((site, "stop"), lvl, TANK_STOP_MM)
            if w[World.STOP_STUCK_DRY] & bit:
                stop = False
            if w[World.STOP_STUCK_WET] & bit:
                stop = True
            i.di[TankDI.STOP_WET] = stop
            i.di[TankDI.FILL_POWERED] = fill[site + 1]
            i.di[TankDI.SUPPLY_POWERED] = supply[site]
            i.di[TankDI.LSHH_HEALTHY] = self.lshh_ok[site]
            rtu.hb = (rtu.hb + 1) % 30000
            i.ir[TankIR.HEARTBEAT] = rtu.hb
        # ---- world
        wi = self.world.ir
        wi[World.TRUE_A] = int(self.a * 10)
        wi[World.TRUE_B] = int(self.b * 10)
        wi[World.TRUE_RES] = int(self.res * 10)
        wi[World.OVERFLOWED_ML] = min(int(self.overflowed), 65535)
        wi[World.TOTAL_ML] = int(a_ml + b_ml + res_ml)
        wi[World.SPILLED_ML] = min(int(self.spilled), 65535)


async def physics(plant: Plant, period: float):
    last = time.monotonic()
    last_log = 0.0
    while True:
        await asyncio.sleep(period)
        now = time.monotonic()
        plant.step(now - last)
        last = now
        if now - last_log >= 5:
            last_log = now
            log.info("A %5.1f mm | B %5.1f mm | reservoir %4.1f mm | pump %-3s | flow %4.0f mL/min",
                     plant.a, plant.b, plant.res, "ON" if plant.pump_running else "off", plant.flow)


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--speed", type=float, default=1.0, help="time multiplier for the water")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("pymodbus").setLevel(logging.CRITICAL)
    plant = Plant(args.speed)
    servers = []
    for site, rtu in plant.rtus.items():
        rtu.server = ImageServer(rtu.image, args.host, RTU_PORTS[site], name=f"PLC-{site} field I/O")
        servers.append(rtu.server)
    world = ImageServer(plant.world, args.host, WORLD_PORT, name="world",
                        on_write=lambda t, a, v: log.info("presenter set world %s[%d] = %s", t, a, v))
    servers.append(world)
    log.info("field I/O on %s ports %s, world on %d", args.host, list(RTU_PORTS.values()), WORLD_PORT)
    await asyncio.gather(*(s.serve_forever() for s in servers), physics(plant, 0.1))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

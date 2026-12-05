"""Simulated water storage tank: the "physical model" when no hardware is attached.

It plays two roles:

1. FIELD I/O board (stand-in for the ESP32 on the model), Modbus TCP on
   port 5021. Exposes float switches, ultrasonic distance, pump feedback and
   the panel switches; accepts pump / beacon / valve coil writes from the
   controller. Has its own output watchdog and failsafe.
2. WORLD server on port 5029 for the presenter: town demand, switch
   positions, fault injection, and the true tank level (see panel.py).

Hard-wired behaviour modelled here (it is wiring, not software):
  * HOA switch OFF  -> pump cannot run at all.
  * HOA switch HAND -> pump runs directly, bypassing the controller.
  * HOA switch AUTO -> the controller's PUMP_RUN coil drives the pump.
  * The HIGH-HIGH float opens a relay in the pump enable circuit, in series
    with all of the above, so it stops the pump even in HAND and even if the
    controller software is wrong or compromised.

Run:  python process_sim.py            (see --help for options)
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import math
import random
import time

from modbus_image import ImageServer, ProcessImage, s16
from tags import (FIELD_PORT, FLOAT_HH_PCT, FLOAT_HIGH_PCT, FLOAT_LOW_PCT,
                  N_FIELD, N_WORLD, SENSOR_TO_EMPTY_MM, SENSOR_TO_FULL_MM,
                  WORLD_PORT, FieldCO, FieldDI, FieldHR, FieldIR, WorldHR,
                  WorldIR)

log = logging.getLogger("sim")

# Physical constants (GUESSES for a small desktop model; adjust to the real parts)
TANK_ML = 2300.0           # 0-100 %: about 14 x 14 cm inside x 12 cm deep (wiring plan)
TANK_MAX_PCT = 105.0       # above this the overflow pipe returns water to the reservoir
PUMP_ML_MIN = 1500.0       # pump delivery against ~35 cm lift (GUESS)
MAX_DEMAND_ML_MIN = 2000.0 # gravity outflow at 100 % demand with a full tank
TOTAL_WATER_ML = 4500.0    # water in the closed loop (tank + reservoir on the table)
RESERVOIR_LOW_ML = 300.0   # below this the reservoir low switch trips
FLOAT_HYST_PCT = 0.7       # float switch hysteresis
WATCHDOG_TIMEOUT_S = 2.0   # I/O board failsafe if the controller goes quiet


class TankProcess:
    def __init__(self, failsafe: str, speed: float):
        self.failsafe = failsafe
        self.speed = speed
        self.tank_ml = 0.5 * TANK_ML
        self.reservoir_ml = TOTAL_WATER_ML - self.tank_ml
        self.floats = {"low": True, "high": False, "hh": False}
        self.frozen_mm: int | None = None
        self.last_watchdog = None
        self.last_watchdog_change = time.monotonic()
        self.failsafe_active = False
        self.failsafe_pump = False
        self.heartbeat = 0

        self.field = ProcessImage(**N_FIELD)
        self.world = ProcessImage(**N_WORLD)
        w = self.world.hr
        w[WorldHR.DEMAND_PCT] = 40
        w[WorldHR.SEL_LOCAL] = 0
        w[WorldHR.HOA] = 2          # AUTO
        self.field.co[FieldCO.OUTLET_VALVE] = True

    # ------------------------------------------------------------------
    def level_pct(self) -> float:
        return self.tank_ml / TANK_ML * 100.0

    def _float(self, name: str, trip_pct: float) -> bool:
        lvl = self.level_pct()
        was = self.floats[name]
        wet = lvl >= trip_pct - (FLOAT_HYST_PCT if was else 0.0)
        self.floats[name] = wet
        return wet

    def step(self, dt_real: float):
        dt = dt_real * self.speed
        w = self.world.hr
        f = self.field

        # ---- world-side one-shot actions
        if w[WorldHR.REFILL]:
            self.tank_ml = 0.5 * TANK_ML
            self.reservoir_ml = TOTAL_WATER_ML - self.tank_ml
            w[WorldHR.REFILL] = 0

        # ---- I/O board output watchdog
        wd = f.hr[FieldHR.WATCHDOG]
        now = time.monotonic()
        if wd != self.last_watchdog:
            self.last_watchdog = wd
            self.last_watchdog_change = now
        lost = (now - self.last_watchdog_change) > WATCHDOG_TIMEOUT_S
        if lost and not self.failsafe_active:
            log.warning("controller watchdog lost: I/O board failsafe '%s'", self.failsafe)
        if not lost and self.failsafe_active:
            log.info("controller watchdog restored: outputs back under controller")
        self.failsafe_active = lost

        # ---- sensors (computed before outputs so float failsafe can use them)
        low_wet = self._float("low", FLOAT_LOW_PCT)
        high_wet = self._float("high", FLOAT_HIGH_PCT)
        hh_wet = self._float("hh", FLOAT_HH_PCT) and not w[WorldHR.FAULT_HH_STUCK]

        # ---- effective outputs
        if self.failsafe_active:
            if self.failsafe == "float":
                # local float control: start when low float dry, stop when high float wet
                if not low_wet:
                    self.failsafe_pump = True
                elif high_wet:
                    self.failsafe_pump = False
                ctrl_pump = self.failsafe_pump
            else:  # "off"
                ctrl_pump = False
            beacon = True
            valve = f.co[FieldCO.OUTLET_VALVE]   # hold last valve position
        else:
            ctrl_pump = f.co[FieldCO.PUMP_RUN]
            beacon = f.co[FieldCO.BEACON]
            valve = f.co[FieldCO.OUTLET_VALVE]
            self.failsafe_pump = ctrl_pump

        hoa = w[WorldHR.HOA]
        hh_relay_ok = not hh_wet
        pump_demand = (hoa == 1) or (hoa == 2 and ctrl_pump)
        pump_running = pump_demand and hh_relay_ok and not w[WorldHR.FAULT_PUMP_FAIL]
        self.beacon = beacon

        # ---- hydraulics
        pump_flow = PUMP_ML_MIN if (pump_running and self.reservoir_ml > 20) else 0.0
        frac = max(self.tank_ml, 0.0) / TANK_ML
        demand = w[WorldHR.DEMAND_PCT] / 100.0
        outflow = MAX_DEMAND_ML_MIN * demand * math.sqrt(frac) if valve else 0.0
        leak = float(w[WorldHR.LEAK_ML_MIN])

        d_in = pump_flow / 60.0 * dt
        d_out = min(outflow / 60.0 * dt, self.tank_ml)
        self.tank_ml += d_in - d_out
        self.reservoir_ml += d_out - d_in
        overflow = max(0.0, self.tank_ml - TANK_MAX_PCT / 100.0 * TANK_ML)
        self.tank_ml -= overflow
        self.reservoir_ml += overflow
        self.reservoir_ml = max(0.0, self.reservoir_ml - leak / 60.0 * dt)

        # ---- ultrasonic sensor
        if w[WorldHR.FAULT_SENSOR_FREEZE] and self.frozen_mm is not None:
            mm = self.frozen_mm
        else:
            span = SENSOR_TO_EMPTY_MM - SENSOR_TO_FULL_MM
            mm = SENSOR_TO_EMPTY_MM - frac * span + random.uniform(-1.5, 1.5)
            mm += s16(w[WorldHR.FAULT_SENSOR_OFFSET])
            mm = int(round(min(max(mm, 0), 1000)))
            self.frozen_mm = mm
        if not w[WorldHR.FAULT_SENSOR_FREEZE]:
            self.frozen_mm = mm

        # ---- publish field I/O
        self.heartbeat = (self.heartbeat + 1) & 0xFFFF
        f.di[FieldDI.FLOAT_LOW_WET] = low_wet
        f.di[FieldDI.FLOAT_HIGH_WET] = high_wet
        f.di[FieldDI.FLOAT_HH_WET] = hh_wet
        f.di[FieldDI.PUMP_RUNNING] = pump_running
        f.di[FieldDI.SEL_LOCAL] = bool(w[WorldHR.SEL_LOCAL])
        f.di[FieldDI.HOA_HAND] = hoa == 1
        f.di[FieldDI.HOA_AUTO] = hoa == 2
        f.di[FieldDI.RESERVOIR_LOW] = self.reservoir_ml < RESERVOIR_LOW_ML
        f.di[FieldDI.HH_RELAY_TRIPPED] = not hh_relay_ok
        f.di[FieldDI.VALVE_OPEN] = bool(valve)
        f.ir[FieldIR.ULTRASONIC_MM] = mm
        f.ir[FieldIR.OUTFLOW_ML_MIN] = int(outflow)
        f.ir[FieldIR.IO_HEARTBEAT] = self.heartbeat

        # ---- publish world
        self.world.ir[WorldIR.TRUE_LEVEL_X10] = int(round(max(self.level_pct(), 0) * 10))
        self.world.ir[WorldIR.TANK_ML] = int(self.tank_ml)
        self.world.ir[WorldIR.RESERVOIR_ML] = int(self.reservoir_ml)
        self.pump_running = pump_running


async def physics_loop(proc: TankProcess, field_srv: ImageServer, period: float):
    last = time.monotonic()
    last_print = 0.0
    while True:
        await asyncio.sleep(period)
        now = time.monotonic()
        proc.step(now - last)
        last = now
        field_srv.offline = bool(proc.world.hr[WorldHR.FAULT_IO_OFFLINE])
        if now - last_print >= 5:
            last_print = now
            hoa = ["OFF", "HAND", "AUTO"][min(proc.world.hr[WorldHR.HOA], 2)]
            log.info("level %5.1f %% | pump %-3s | reservoir %4d mL | HOA %s%s%s",
                     proc.level_pct(), "ON" if proc.pump_running else "off",
                     proc.reservoir_ml, hoa,
                     " | FAILSAFE" if proc.failsafe_active else "",
                     " | I/O OFFLINE" if field_srv.offline else "")


async def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1", help="bind address (default 127.0.0.1)")
    ap.add_argument("--field-port", type=int, default=FIELD_PORT)
    ap.add_argument("--world-port", type=int, default=WORLD_PORT)
    ap.add_argument("--failsafe", choices=["float", "off"], default="float",
                    help="I/O board behaviour if the controller goes quiet: "
                         "'float' = local float-switch control (default), 'off' = pump off")
    ap.add_argument("--speed", type=float, default=1.0, help="time multiplier for the physics")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("pymodbus").setLevel(logging.ERROR)

    proc = TankProcess(args.failsafe, args.speed)

    def world_write(table, addr, values):
        log.info("presenter set world %s[%d] = %s", table, addr, values)
        return None

    field_srv = ImageServer(proc.field, args.host, args.field_port, name="field I/O")
    world_srv = ImageServer(proc.world, args.host, args.world_port, on_write=world_write, name="world")
    log.info("field I/O on %s:%d, world on %s:%d, failsafe=%s",
             args.host, args.field_port, args.host, args.world_port, args.failsafe)
    await asyncio.gather(field_srv.serve_forever(), world_srv.serve_forever(),
                         physics_loop(proc, field_srv, 0.1))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

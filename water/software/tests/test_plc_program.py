"""Tests for water/plc/water_station.st, run through st_interp against the simulated plant.

No network: the test rig copies registers between the plant's RTU images and the
PLC's located memory exactly as modbus_master.json maps them.

Run from water/software:  python -m unittest discover -s tests -v
"""

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from process_sim import Plant, World  # noqa: E402
from softplc import OpenPlcImage  # noqa: E402
from st_interp import Interpreter  # noqa: E402
from tags import MW_BASE, Cmd, Status  # noqa: E402

PLC = HERE.parent.parent / "plc"
SRC = (PLC / "water_station.st").read_text()
MASTER = json.loads((PLC / "modbus_master.json").read_text())
SITE = {"RTU-100": 100, "RTU-200": 200, "RTU-300": 300}


class Rig:
    def __init__(self):
        self.plant = Plant(speed=1.0)
        self.mem = OpenPlcImage()
        self.plc = Interpreter(SRC, io=self.mem)
        self.t = 0.0
        self.hmi_hb = 0
        self.hmi_alive = True
        self.cut = set()          # RTU sites whose link is cut
        self.run(0.1)             # first scan loads the default setpoints

    def _locs(self, start, n):
        area, kind, idx = self.mem._index(start)
        if kind == "X":
            return [f"%{area}X{(idx + i) // 8}.{(idx + i) % 8}" for i in range(n)]
        return [f"%{area}W{idx + i}" for i in range(n)]

    def exchange(self, outputs: bool):
        for dev in MASTER:
            site = SITE[dev["name"]]
            if site in self.cut:
                continue
            img = self.plant.rtus[site].image
            for p in dev["config"]["io_points"]:
                fc, n = p["fc"], p["len"]
                locs = self._locs(p["iec_location"], n)
                if fc == 2 and not outputs:
                    for i, loc in enumerate(locs):
                        self.mem.set(loc, img.di[i])
                elif fc == 4 and not outputs:
                    for i, loc in enumerate(locs):
                        self.mem.set(loc, img.ir[i])
                elif fc == 15 and outputs:
                    for i, loc in enumerate(locs):
                        img.co[i] = bool(self.mem.get(loc))
                elif fc == 6 and outputs:
                    for i, loc in enumerate(locs):
                        img.hr[i] = self.mem.get(loc)

    def run(self, seconds, check=None):
        for _ in range(int(round(seconds * 10))):
            self.t += 0.1
            if self.hmi_alive:
                self.hmi_hb = (self.hmi_hb + 1) % 30000
                self.cmd(Cmd.HMI_HEARTBEAT, self.hmi_hb)
            self.plant.step(0.1, now=self.t)
            self.exchange(outputs=False)
            self.plc.scan(100)
            self.exchange(outputs=True)
            if check:
                check(self)

    # HMI-side helpers
    def cmd(self, c, value):
        self.mem.img.hr[MW_BASE + c] = int(value) & 0xFFFF

    def mw(self, c):
        return self.mem.img.hr[MW_BASE + c]

    def st(self, s):
        v = self.mem.img.hr[s]
        return v - 65536 if v > 32767 else v

    def alarm2(self, bit):
        return bool(self.st(Status.ALARMS2) >> bit & 1)

    def alarm_tank(self, tank, bit):
        return bool((self.st(Status.ALARMS1) & 0xFFFF) >> (bit + (8 if tank == "B" else 0)) & 1)

    def world(self, reg, value):
        self.plant.world.hr[reg] = int(value) & 0xFFFF


def never_deadheaded(rig):
    # no bypass since v0.4: the pump may only run with a fill valve powered.  An LSHH
    # float cuts its valve in hardware before the PLC sees it, so allow 0.5 s.
    p = rig.plant
    if p.pump_running and rig.plant.world.hr[World.HOA] == 2 and \
            not (p.rtus[200].image.di[1] or p.rtus[300].image.di[1]):
        rig.deadhead = getattr(rig, "deadhead", 0) + 1
        assert rig.deadhead <= 5, "pump dead-headed"
    else:
        rig.deadhead = 0



class TestAuto(unittest.TestCase):
    def test_keeps_both_tanks_in_band_for_30_minutes(self):
        r = Rig()
        lows = {"a": 999.0, "b": 999.0}
        highs = {"a": 0.0, "b": 0.0}

        def check(rig):
            never_deadheaded(rig)
            if rig.t > 120:
                lows["a"] = min(lows["a"], rig.plant.a)
                lows["b"] = min(lows["b"], rig.plant.b)
            highs["a"] = max(highs["a"], rig.plant.a)
            highs["b"] = max(highs["b"], rig.plant.b)
        r.run(1800, check)
        self.assertGreater(lows["a"], 50)
        self.assertGreater(lows["b"], 50)
        self.assertLess(highs["a"], 110)
        self.assertLess(highs["b"], 110)
        self.assertEqual(r.plant.overflowed, 0)
        self.assertEqual(r.st(Status.ALARMS1), 0)

    def test_priority_tank_fills_first(self):
        r = Rig()
        r.plant.a = r.plant.b = 55.0          # both below the 60 mm start
        r.run(3)
        self.assertEqual(r.st(Status.FILL_TARGET), 2)   # Tank B is the default priority
        r2 = Rig()
        r2.cmd(Cmd.PRIORITY, 1)
        r2.plant.a = r2.plant.b = 55.0
        r2.run(3)
        self.assertEqual(r2.st(Status.FILL_TARGET), 1)

    def test_share_when_waiting_tank_reaches_fire_reserve(self):
        r = Rig()
        r.cmd(Cmd.SHARE_S, 20)
        r.plant.a, r.plant.b = 40.0, 20.0     # A waits below fill start while B (priority) fills
        r.run(5)
        self.assertEqual(r.st(Status.FILL_TARGET), 2)
        r.run(18)
        self.assertEqual(r.st(Status.FILL_TARGET), 3)


class TestProtection(unittest.TestCase):
    def test_manual_overfill_stops_at_high_high(self):
        r = Rig()
        r.cmd(Cmd.MODE_REQUEST, 2)
        r.cmd(Cmd.MANUAL_FILL_A, 1)
        r.cmd(Cmd.MANUAL_PUMP, 1)
        r.run(120, never_deadheaded)
        self.assertLess(r.plant.a, 121)
        self.assertFalse(r.plant.pump_running)
        self.assertTrue(r.st(Status.UNACK1) >> 3 & 1)    # HH was raised (it clears as the tank drains)

    def test_hardware_backstop_when_plc_is_wrong(self):
        # HH float stuck dry and the sensor reads low: only the overflow is left
        r = Rig()
        r.world(World.LSHH_STUCK, 2)
        r.world(World.STOP_STUCK_DRY, 2)
        r.world(World.DEMAND_A, 0)
        r.cmd(Cmd.FILL_ENABLE_B, 0)
        r.run(240)
        self.assertLessEqual(r.plant.a, 131)

    def test_pump_fail_to_start_latches_until_reset(self):
        r = Rig()
        r.world(World.PUMP_FAIL, 1)
        r.plant.a = 50.0
        r.run(12)
        self.assertTrue(r.alarm2(5))
        self.assertEqual(r.st(Status.PUMP_STATE), 3)
        r.world(World.PUMP_FAIL, 0)
        r.run(2)
        self.assertFalse(r.plant.pump_running)
        r.cmd(Cmd.RESET, 1)
        r.run(15)
        self.assertTrue(r.plant.pump_running)

    def test_stuck_fill_valve_trips_on_no_flow_within_2s(self):
        r = Rig()
        r.world(World.FILL_STUCK, 4 | 2)
        r.plant.a = 50.0
        ran = {"s": 0.0}

        def check(rig):
            if rig.plant.pump_running:
                ran["s"] += 0.1
        r.run(20, check)
        self.assertTrue(r.alarm2(6))
        self.assertFalse(r.plant.pump_running)
        self.assertLessEqual(ran["s"], 2.6)      # no bypass: at most ~2 s dead-headed

    def test_leak_raises_reservoir_low_then_low_low_stops_pump(self):
        r = Rig()
        r.world(World.LEAK_ML_MIN, 1500)
        seen = {"low_first": False}

        def check(rig):
            if rig.alarm2(0) and not rig.alarm2(1) and rig.st(Status.RES_STATE) == 1:
                seen["low_first"] = True
        r.run(240, check)
        self.assertTrue(seen["low_first"])
        self.assertTrue(r.alarm2(1))
        self.assertEqual(r.st(Status.RES_STATE), 2)
        self.assertFalse(r.plant.pump_running)


class TestCommsAndModes(unittest.TestCase):
    def test_hmi_loss_drops_manual_to_auto(self):
        r = Rig()
        r.cmd(Cmd.MODE_REQUEST, 2)
        r.cmd(Cmd.MANUAL_PUMP, 1)
        r.run(2)
        r.hmi_alive = False
        r.run(7)
        self.assertTrue(r.alarm2(10))
        self.assertEqual(r.st(Status.MODE), 1)
        self.assertEqual(r.mw(Cmd.MANUAL_PUMP), 0)

    def test_tank_rtu_loss(self):
        r = Rig()
        r.run(2)
        r.cut.add(200)
        r.plant.a = 40.0
        r.run(8)
        self.assertTrue(r.alarm_tank("A", 5))
        self.assertFalse(r.plant.rtus[200].image.co[0])   # RTU failsafe closed the fill valve

    def test_local_ignores_remote_writes_including_ack(self):
        r = Rig()
        r.world(World.SEL_LOCAL, 1)
        r.run(1)
        r.cmd(Cmd.MODE_REQUEST, 0)
        r.cmd(Cmd.MAX_FILL_S, 200)
        r.run(1)
        self.assertEqual(r.mw(Cmd.MODE_REQUEST), 1)
        self.assertEqual(r.mw(Cmd.MAX_FILL_S), 180)
        self.assertEqual(r.st(Status.MODE), 1)
        r.hmi_alive = False
        r.run(6)
        self.assertNotEqual(r.st(Status.UNACK2), 0)
        r.cmd(Cmd.ACK, 1)
        r.run(1)
        self.assertNotEqual(r.st(Status.UNACK2), 0)

    def test_bad_setpoint_is_put_back(self):
        r = Rig()
        r.run(1)
        r.cmd(Cmd.MAX_FILL_S, 5)      # below the 30 s minimum
        r.run(1)
        self.assertEqual(r.mw(Cmd.MAX_FILL_S), 180)

    def test_remote_off_stops_everything(self):
        r = Rig()
        r.plant.a = 50.0
        r.run(5)
        self.assertTrue(r.plant.pump_running)
        r.cmd(Cmd.MODE_REQUEST, 0)
        r.run(3)
        self.assertFalse(r.plant.pump_running)
        self.assertFalse(r.plant.rtus[200].image.co[0])


class TestIntegrity(unittest.TestCase):
    def test_vendor_test_freezes_the_screen_not_the_control(self):
        # Greg's scenario 3 pick: the HMI band freezes and the LOW alarm is masked on the HMI,
        # but control carries on and the beacon still tells the truth
        r = Rig()
        r.cmd(Cmd.FILL_ENABLE_B, 0)
        r.world(World.PUMP_FAIL, 1)          # so Tank A drains past fill start and stays low
        r.run(2)
        r.cmd(Cmd.VENDOR_TEST, 1)
        r.run(0.2)
        frozen = r.st(Status.BAND_A)
        seen = {"filled_a": False}

        def check(rig):
            self.assertEqual(rig.st(Status.BAND_A), frozen)          # the screen never moves
            self.assertFalse(rig.alarm_tank("A", 1))                  # LOW hidden from the HMI
            if rig.st(Status.FILL_TARGET) & 1:
                seen["filled_a"] = True                                # control still works
        r.run(200, check)
        self.assertTrue(seen["filled_a"])
        self.assertTrue(r.plc.var("TankA").vals["ALARMS"] & 0x02)     # the real LOW is active
        self.assertTrue(r.plant.rtus[100].image.co[1])                # beacon on

    def test_beacon_stays_on_while_alarm_active_ack_only_silences(self):
        r = Rig()
        r.world(World.PUMP_FAIL, 1)
        r.plant.a = 50.0
        r.run(12)
        self.assertTrue(r.alarm2(5))
        self.assertNotEqual(r.st(Status.UNACK2), 0)
        r.cmd(Cmd.ACK, 1)
        r.run(1)
        self.assertEqual(r.st(Status.UNACK2), 0)                      # horn silenced
        self.assertTrue(r.plant.rtus[100].image.co[1])                # beacon still on

    def test_defaults(self):
        r = Rig()
        r.run(0.5)
        got = [r.mw(c) for c in (Cmd.MIN_RUN_S, Cmd.MIN_OFF_S, Cmd.MAX_FILL_S, Cmd.NO_FLOW,
                                  Cmd.SHARE_S, Cmd.LOW_S)]
        self.assertEqual(got, [10, 10, 180, 400, 60, 90])

    def test_stop_float_stuck_wet_below_start_is_a_float_fault(self):
        r = Rig()
        r.plant.a = 40.0
        r.world(World.STOP_STUCK_WET, 2)
        r.run(6)
        self.assertTrue(r.alarm_tank("A", 4))
        self.assertTrue(r.st(Status.FLOAT_FAULT) & 1)

    def test_stop_float_stuck_dry_caught_at_high_high(self):
        r = Rig()
        r.cmd(Cmd.FILL_ENABLE_B, 0)
        r.plant.a = 55.0
        r.world(World.STOP_STUCK_DRY, 2)
        r.run(90)
        self.assertLess(r.plant.a, 121)
        self.assertTrue(r.alarm_tank("A", 4) or r.alarm_tank("A", 6))
        self.assertTrue(r.st(Status.UNACK1) & 0x08)       # HH was raised

    def test_low_alarm_when_below_fill_start_too_long(self):
        r = Rig()
        r.world(World.PUMP_FAIL, 1)
        r.plant.a = 58.0
        r.run(100)
        self.assertTrue(r.alarm_tank("A", 1))

    def test_hand_opens_both_valves_in_hardware(self):
        r = Rig()
        r.world(World.HOA, 1)
        r.run(5)
        self.assertTrue(r.plant.pump_running)
        self.assertTrue(r.plant.rtus[200].image.di[1] and r.plant.rtus[300].image.di[1])
        self.assertEqual(r.st(Status.ALARMS2) & 0x80, 0)   # no "no valve" trip in HAND

    def test_hand_stops_pump_when_both_towers_at_high_high(self):
        # K-FD in the HAND leg: no fill valve powered, no pump (there is no bypass)
        r = Rig()
        r.world(World.HOA, 1)
        r.plant.a = r.plant.b = 121.0
        r.run(3)
        self.assertFalse(r.plant.pump_running)

if __name__ == "__main__":
    unittest.main()

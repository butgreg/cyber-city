"""Tests for the CLICK ladder (water/plc/click/), run in pyrung against the simulated plant.

No network and no hardware: the rig copies the plant's field signals onto the three PLCs'
inputs and their relay outputs back, every 100 ms scan. PLC-100 talks to the tower PLCs with
its real Send/Receive instructions, answered in memory (click_station.VirtualNetwork).

Run from water/software:  python -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from click_station import Station  # noqa: E402
from process_sim import Plant, World  # noqa: E402
from tags import SHADOW_BASE, Cmd, Status, TankCO, TankDI  # noqa: E402

MW_BASE = 1024


class Rig:
    def __init__(self):
        self.plant = Plant(speed=1.0)
        self.station = Station()
        self.t = 0.0
        self.hmi_hb = 0
        self.hmi_alive = True
        self.wd = 0
        self.run(0.1)             # first scan loads the default setpoints

    def exchange_inputs(self):
        for site, rtu in self.plant.rtus.items():
            self.station.inputs_from_plant(site, rtu.image.di, rtu.image.ir)

    def exchange_outputs(self):
        self.wd = (self.wd + 1) % 30000
        for site, rtu in self.plant.rtus.items():
            rtu.image.co[:len(rtu.image.co)] = self.station.outputs_to_plant(site) + \
                [False] * (len(rtu.image.co) - len(self.station.outputs_to_plant(site)))
            rtu.image.hr[0] = self.wd     # the PLC is running

    def run(self, seconds, check=None):
        for _ in range(int(round(seconds * 10))):
            self.t += 0.1
            if self.hmi_alive:
                self.hmi_hb = (self.hmi_hb + 1) % 30000
                self.cmd(Cmd.HMI_HEARTBEAT, self.hmi_hb)
            self.plant.step(0.1, now=self.t)
            self.exchange_inputs()
            self.station.step()
            self.exchange_outputs()
            if check:
                check(self)

    # HMI-side helpers (holding register n = DS n+1 on the CLICK)
    def cmd(self, c, value):
        self.station.write_hr(MW_BASE + c, value)

    def mw(self, c):
        return self.station.hr(MW_BASE + c)

    def st(self, s):
        return self.station.hr(s)

    def alarm2(self, bit):
        return bool(self.st(Status.ALARMS2) >> bit & 1)

    def alarm_tank(self, tank, bit):
        return bool((self.st(Status.ALARMS1) & 0xFFFF) >> (bit + (8 if tank == "B" else 0)) & 1)

    def world(self, reg, value):
        self.plant.world.hr[reg] = int(value) & 0xFFFF

    def live(self, tag):
        return self.station.plc100.live_value(tag)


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
        self.assertGreater(lows["a"], 30)
        self.assertGreater(lows["b"], 30)
        self.assertLess(highs["a"], 110)
        self.assertLess(highs["b"], 110)
        self.assertEqual(r.plant.overflowed, 0)
        self.assertEqual(r.st(Status.ALARMS1), 0)

    def test_priority_tank_fills_first(self):
        # both towers start calling in the same scan (fill enables switched on together)
        for prio, expect in ((None, 2), (1, 1)):
            r = Rig()
            if prio:
                r.cmd(Cmd.PRIORITY, prio)
            r.cmd(Cmd.FILL_ENABLE_A, 0)
            r.cmd(Cmd.FILL_ENABLE_B, 0)
            r.plant.a = r.plant.b = 40.0          # both below the 45 mm start
            r.run(2)
            r.cmd(Cmd.FILL_ENABLE_A, 1)
            r.cmd(Cmd.FILL_ENABLE_B, 1)
            r.run(3)
            self.assertEqual(r.st(Status.FILL_TARGET), expect)   # Tank B is the default priority

    def test_share_when_waiting_tank_reaches_fire_reserve(self):
        r = Rig()
        r.cmd(Cmd.SHARE_S, 20)
        r.plant.a, r.plant.b = 30.0, 20.0     # A waits below fill start while B (priority) fills
        r.run(5)
        self.assertEqual(r.st(Status.FILL_TARGET), 2)
        r.run(18)
        self.assertEqual(r.st(Status.FILL_TARGET), 3)


class TestProtection(unittest.TestCase):
    def test_manual_overfill_stops_at_high_high(self):
        # the fill-stop float normally ends a MANUAL fill; with it stuck dry, HH is the backstop
        r = Rig()
        r.world(World.STOP_STUCK_DRY, 2)
        r.cmd(Cmd.MODE_REQUEST, 2)
        r.cmd(Cmd.MANUAL_FILL_A, 1)
        r.cmd(Cmd.MANUAL_PUMP, 1)
        r.run(120, never_deadheaded)
        self.assertLess(r.plant.a, 117)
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
        self.assertLessEqual(r.plant.a, 126)

    def test_pump_fail_to_start_latches_until_reset(self):
        r = Rig()
        r.world(World.PUMP_FAIL, 1)
        r.plant.a = 40.0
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
        r.plant.a = 40.0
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

    def test_tower_network_loss(self):
        # Tank A's Ethernet cable is pulled while it fills: PLC-100 raises COMMS, and the
        # tower PLC's own ladder closes the fill valve 5 s later and keeps the supply open
        r = Rig()
        r.cmd(Cmd.FILL_ENABLE_B, 0)
        r.plant.a = 40.0
        r.run(5)
        self.assertTrue(r.plant.rtus[200].image.co[0])
        r.station.cut(200)
        r.run(8)
        self.assertTrue(r.alarm_tank("A", 5))
        self.assertFalse(r.plant.rtus[200].image.co[0])   # tower fail-safe closed the fill valve
        self.assertTrue(r.plant.rtus[200].image.co[1])    # supply holds its last command
        self.assertFalse(r.plant.pump_running)
        r.station.cut(200, False)
        r.run(5)
        self.assertFalse(r.alarm_tank("A", 5))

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
        r.plant.a = 40.0
        r.run(5)
        self.assertTrue(r.plant.pump_running)
        r.cmd(Cmd.MODE_REQUEST, 0)
        r.run(3)
        self.assertFalse(r.plant.pump_running)
        self.assertFalse(r.plant.rtus[200].image.co[0])


class TestIntegrity(unittest.TestCase):
    def test_vendor_test_freezes_the_screen_not_the_control(self):
        # Scenario 3 design: the HMI band freezes and the LOW alarm is masked on the HMI,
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
        self.assertTrue(r.live(r.station.t100.act1[2]))                # the real LOW is active
        self.assertTrue(r.plant.rtus[100].image.co[1])                # beacon on

    def test_beacon_stays_on_while_alarm_active_ack_only_silences(self):
        r = Rig()
        r.world(World.PUMP_FAIL, 1)
        r.plant.a = 40.0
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
        r.plant.a = 30.0
        r.world(World.STOP_STUCK_WET, 2)
        r.run(6)
        self.assertTrue(r.alarm_tank("A", 4))
        self.assertTrue(r.st(Status.FLOAT_FAULT) & 1)

    def test_stop_float_stuck_dry_caught_at_high_high(self):
        r = Rig()
        r.cmd(Cmd.FILL_ENABLE_B, 0)
        r.plant.a = 40.0
        r.world(World.STOP_STUCK_DRY, 2)
        r.run(90)
        self.assertLess(r.plant.a, 117)
        self.assertTrue(r.alarm_tank("A", 4) or r.alarm_tank("A", 6))
        self.assertTrue(r.st(Status.UNACK1) & 0x08)       # HH was raised

    def test_low_alarm_when_below_fill_start_too_long(self):
        r = Rig()
        r.world(World.PUMP_FAIL, 1)
        r.plant.a = 43.0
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
        r.plant.a = r.plant.b = 117.0
        r.run(3)
        self.assertFalse(r.plant.pump_running)

class TestTowerPlc(unittest.TestCase):
    def test_tower_closes_fill_at_its_stop_float_whatever_plc100_says(self):
        # a network write to the tower's FILL_CMD bit cannot overfill past the stop float
        r = Rig()
        r.cmd(Cmd.FILL_ENABLE_A, 0)
        r.cmd(Cmd.FILL_ENABLE_B, 0)
        r.plant.a = 105.0                                 # above the fill-stop float
        r.run(1)
        r.station.provider[200].write("C1", True)        # attacker sets FILL_CMD
        r.run(0.2)
        self.assertFalse(r.plant.rtus[200].image.co[0])

    def test_hr_numbers_are_ds_plus_one(self):
        # the HMI, scenario scripts and Zeek rules keep their holding register numbers
        m = r = Rig()
        m = r.station.map100
        t = r.station.t100
        self.assertEqual(m.resolve(t.S.Heartbeat), "DS1")
        self.assertEqual(m.resolve(t.S.SafeToLift), "DS27")
        self.assertEqual(m.resolve(t.H, index=0), "DS1025")
        self.assertEqual(m.resolve(t.H, index=10), "DS1035")      # VENDOR_TEST, HR 1034
        self.assertEqual(r.mw(Cmd.MODE_REQUEST), 1)


class TestDamageReview(unittest.TestCase):
    """Fixes from the hardware damage-risk review (6 Dec 2026)."""

    def test_burst_fill_line_trips_the_pump_and_spills_under_1_litre(self):
        # C1: Tank A's fill tube is off at the valve house; delivered water lands on the board
        r = Rig()
        r.cmd(Cmd.FILL_ENABLE_B, 0)
        r.plant.a = 40.0
        r.world(World.FILL_LEAK, 2)
        starts = {"n": 0, "was": False}

        def count(rig):
            run = rig.plant.pump_running
            if run and not starts["was"]:
                starts["n"] += 1
            starts["was"] = run
        r.run(900, count)
        self.assertFalse(r.plant.pump_running)
        self.assertLess(r.plant.spilled, 1000)
        self.assertEqual(starts["n"], 1)                      # no restart after the trip
        self.assertTrue(r.alarm2(11) or r.alarm2(12))
        self.assertFalse(r.alarm2(1))                        # stopped long before LSLL

    def test_estop_release_does_not_restart_the_pump(self):
        # H1: AUTO waits for RESET or HOA to OFF after the K1 chain drops
        r = Rig()
        r.cmd(Cmd.FILL_ENABLE_B, 0)
        r.plant.a = 40.0
        r.run(5)
        self.assertTrue(r.plant.pump_running)
        r.world(World.ESTOP, 1)
        r.run(3)
        r.world(World.ESTOP, 0)
        r.run(20)
        self.assertFalse(r.plant.pump_running)
        self.assertTrue(r.alarm2(14))
        r.world(World.HOA, 0)          # local reset: turn Hand-Off-Auto to OFF and back
        r.run(1)
        r.world(World.HOA, 2)
        r.run(15)
        self.assertTrue(r.plant.pump_running)

    def test_manual_fill_stops_at_the_fill_stop_float(self):
        # H2: MANUAL no longer uses the HH trip as its level control
        r = Rig()
        r.world(World.DEMAND_A, 150)
        r.plant.a = 40.0
        r.cmd(Cmd.MODE_REQUEST, 2)
        r.cmd(Cmd.MANUAL_FILL_A, 1)
        r.cmd(Cmd.MANUAL_PUMP, 1)
        peak = {"a": 0.0}
        r.run(300, lambda rig: peak.__setitem__("a", max(peak["a"], rig.plant.a)))
        self.assertLess(peak["a"], 110)
        self.assertEqual(r.mw(Cmd.MANUAL_FILL_A), 0)          # needs a fresh command
        self.assertLessEqual(r.st(Status.STARTS), 1)

    def test_welded_pump_relay_cannot_dead_head(self):
        # H7: K-FD in the common feed stops a pump whose relay welded with no valve open
        r = Rig()
        r.plant.a = r.plant.b = 90.0                          # neither tower calls
        r.world(World.PUMP_WELDED, 1)
        r.run(10)
        self.assertFalse(r.plant.pump_running)

    def test_overflow_keeps_up_with_the_pump(self):
        # H3: with LSHH and the stop float both stuck, the overflow (not the lid) takes it
        r = Rig()
        r.world(World.LSHH_STUCK, 2)
        r.world(World.STOP_STUCK_DRY, 2)
        r.world(World.DEMAND_A, 0)
        r.cmd(Cmd.FILL_ENABLE_B, 0)
        r.cmd(Cmd.FILL_TIMEOUT_S, 900)                       # let it run into the overflow
        r.run(240)
        self.assertEqual(r.plant.spilled, 0)

    def test_network_cannot_remove_pump_protection(self):
        # M8: setpoints below the floors are put back
        r = Rig()
        for c, bad in ((Cmd.NO_FLOW, 0), (Cmd.MIN_OFF_S, 0), (Cmd.MIN_RUN_S, 0), (Cmd.FILL_TIMEOUT_S, 5)):
            before = r.mw(c)
            r.cmd(c, bad)
            r.run(0.3)
            self.assertEqual(r.mw(c), before)

    def test_safe_to_lift_only_when_drained_and_stopped(self):
        # M3
        r = Rig()
        r.run(3)
        self.assertEqual(r.st(Status.SAFE_TO_LIFT), 0)
        r.cmd(Cmd.FILL_ENABLE_A, 0)
        r.cmd(Cmd.FILL_ENABLE_B, 0)
        r.plant.a = r.plant.b = 5.0
        r.run(15)
        self.assertEqual(r.st(Status.SAFE_TO_LIFT), 1)


class TestScenarioReview(unittest.TestCase):
    """Findings of water/docs/scenario-review-v0.1.md (and audit F2)."""

    def sh(self, r, c, value):
        r.station.write_hr(SHADOW_BASE + c, value)     # a write to PLC-100's shadow block

    def test_local_ignores_writes_to_the_shadow_block(self):
        # finding 1: in LOCAL the shadow block used to be copied over the requests, so a write
        # to HR 2034 turned the test mode on and HR 2035 closed Tank A's supply valve
        r = Rig()
        r.world(World.PUMP_FAIL, 1)
        r.plant.a = 40.0
        r.run(12)
        self.assertTrue(r.alarm2(5))                       # a latched pump trip to try to reset
        r.world(World.PUMP_FAIL, 0)
        r.world(World.SEL_LOCAL, 1)
        r.run(1)
        self.sh(r, Cmd.VENDOR_TEST, 1)
        self.sh(r, Cmd.SUPPLY_A, 0)
        self.sh(r, Cmd.RESET, 1)
        r.run(2)
        self.assertEqual(r.mw(Cmd.VENDOR_TEST), 0)
        self.assertEqual(r.mw(Cmd.SUPPLY_A), 1)
        self.assertTrue(r.plant.rtus[200].image.co[TankCO.SUPPLY_OPEN])
        self.assertTrue(r.alarm2(5))                       # RESET was not smuggled in

    def test_local_turns_the_test_mode_off(self):
        # scenario 5: taking LOCAL control ends the frozen display, and it stays off in REMOTE
        r = Rig()
        r.world(World.PUMP_FAIL, 1)
        r.run(2)
        r.cmd(Cmd.VENDOR_TEST, 1)
        r.run(0.5)
        frozen = r.st(Status.BAND_A)
        r.plant.a = 30.0                                    # band 1, below fill start
        r.run(2)
        self.assertEqual(r.st(Status.BAND_A), frozen)
        self.assertNotEqual(frozen, 1)
        r.world(World.SEL_LOCAL, 1)
        r.run(1)
        self.assertEqual(r.mw(Cmd.VENDOR_TEST), 0)
        self.assertEqual(r.st(Status.BAND_A), 1)
        r.world(World.SEL_LOCAL, 0)
        r.run(1)
        self.assertEqual(r.mw(Cmd.VENDOR_TEST), 0)

    def test_shadow_cannot_smuggle_out_of_range_settings(self):
        # finding 1: shadow values plus one refused write used to put NO_FLOW 0 and
        # FILL_TIMEOUT 30000 into effect and lock the HMI out
        r = Rig()
        r.run(2)
        self.sh(r, Cmd.NO_FLOW, 0)
        self.sh(r, Cmd.FILL_TIMEOUT_S, 30000)
        r.cmd(Cmd.PRIORITY, 7)
        r.run(1)
        self.assertTrue(100 <= r.mw(Cmd.NO_FLOW) <= 1500)
        self.assertTrue(30 <= r.mw(Cmd.FILL_TIMEOUT_S) <= 900)
        r.cmd(Cmd.MODE_REQUEST, 0)                          # the HMI is not locked out
        r.run(1)
        self.assertEqual(r.mw(Cmd.MODE_REQUEST), 0)
        self.assertEqual(r.st(Status.MODE), 0)

    def test_out_of_range_mode_request_does_not_stop_a_fill(self):
        # audit F2: MODE_REQUEST = 5 used to reach the mode for one scan and stop the pump
        r = Rig()
        r.plant.a = 40.0
        r.run(6)
        self.assertTrue(r.plant.pump_running)
        r.cmd(Cmd.MODE_REQUEST, 5)
        r.run(0.5)
        self.assertEqual(r.mw(Cmd.MODE_REQUEST), 1)
        self.assertEqual(r.st(Status.MODE), 1)
        self.assertTrue(r.plant.pump_running)

    def test_test_mode_does_not_survive_a_restart(self):
        # finding 2: the request block is retentive; a power cycle must not bring the test mode
        # back, but the settings stay
        r = Rig()
        r.cmd(Cmd.VENDOR_TEST, 1)
        r.cmd(Cmd.MAX_FILL_S, 200)
        r.run(1)
        self.assertEqual(r.mw(Cmd.VENDOR_TEST), 1)
        r.station.plc100.reboot()
        r.run(1)
        self.assertEqual(r.mw(Cmd.VENDOR_TEST), 0)
        self.assertEqual(r.mw(Cmd.MAX_FILL_S), 200)

    def test_scenario1_demand_setting_runs_without_trips(self):
        # finding 3: the scenario 1 setup used 500 mL/min on Tank A, which false-tripped the
        # flow-mismatch leak trip (ALARMS2 bit 12) in about 85 s. 300 stays inside the limit
        # fill - (fill - learned demand) / 1.5 (about 368 mL/min in the simulator)
        r = Rig()
        r.world(World.DEMAND_A, 300)
        lows = {"a": 999.0, "b": 999.0}

        def check(rig):
            if rig.t > 120:
                lows["a"] = min(lows["a"], rig.plant.a)
                lows["b"] = min(lows["b"], rig.plant.b)
        r.run(480, check)
        self.assertEqual(r.st(Status.ALARMS2), 0)
        self.assertGreater(lows["a"], 15)
        self.assertGreater(lows["b"], 15)

    def test_combined_attack_lamp_lights_before_the_beacon(self):
        # finding 4: scenarios 2 and 3 as one attack (freeze Tank A first, then stop the pump).
        # The screen stays frozen with no Tank A LOW, and the float-wired lamp XL-203 is the
        # first sign, ahead of the beacon
        r = Rig()
        r.run(200)
        for _ in range(600):
            if 60 < r.plant.a < 90 and not r.st(Status.FILL_TARGET) & 1:
                break
            r.run(1)
        r.cmd(Cmd.VENDOR_TEST, 1)
        r.run(0.2)
        frozen = r.st(Status.BAND_A)
        r.cmd(Cmd.MODE_REQUEST, 2)
        r.cmd(Cmd.MANUAL_PUMP, 0)
        t0 = r.t
        seen = {}

        def check(rig):
            self.assertEqual(rig.st(Status.BAND_A), frozen)
            self.assertFalse(rig.alarm_tank("A", 1))
            if "lamp" not in seen and not rig.plant.rtus[200].image.di[TankDI.START_WET]:
                seen["lamp"] = rig.t - t0
            if "beacon" not in seen and rig.plant.rtus[100].image.co[1]:
                seen["beacon"] = rig.t - t0
        for _ in range(300):
            r.run(1, check)
            if "beacon" in seen:
                break
        self.assertIn("lamp", seen)
        self.assertIn("beacon", seen)
        self.assertLess(seen["lamp"], seen["beacon"])


if __name__ == "__main__":
    unittest.main()

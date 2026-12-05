"""Unit tests for the control program (no network needed).

Run from the project folder:  python -m unittest discover -s tests -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from control_logic import ControlLogic, FieldInputs  # noqa: E402
from modbus_image import ProcessImage  # noqa: E402
from tags import (DEFAULTS, N_CTRL, SENSOR_TO_EMPTY_MM, SENSOR_TO_FULL_MM,  # noqa: E402
                  Alarm, CtrlCO, CtrlHR, CtrlIR, Mode, PumpState)

DT = 0.2


def mm(level_pct):
    return int(SENSOR_TO_EMPTY_MM - level_pct / 100 * (SENSOR_TO_EMPTY_MM - SENSOR_TO_FULL_MM))


def field(level, **kw):
    base = dict(float_low_wet=level >= 20, float_high_wet=level >= 85, float_hh_wet=level >= 95,
                hoa_auto=True, valve_open=True, ultrasonic_mm=mm(level))
    base.update(kw)
    return FieldInputs(**base)


class Rig:
    def __init__(self):
        self.im = ProcessImage(**N_CTRL)
        for r, v in DEFAULTS.items():
            self.im.hr[r] = int(v)
        self.im.hr[CtrlHR.MIN_OFF_S] = 0
        self.im.hr[CtrlHR.MIN_RUN_S] = 0
        self.logic = ControlLogic(self.im)
        self.hb = 0

    def run(self, seconds, inp_fn, hmi=True):
        out = None
        for _ in range(int(round(seconds / DT))):
            if hmi:
                self.hb += 1
                self.im.hr[CtrlHR.HMI_HEARTBEAT] = self.hb
            inp = inp_fn() if callable(inp_fn) else inp_fn
            out = self.logic.scan(inp, DT)
        return out

    def alarm(self, a):
        return bool(self.im.ir[CtrlIR.ALARMS_ACTIVE] >> a & 1)


class TestAuto(unittest.TestCase):
    def test_low_level_starts_high_level_stops(self):
        r = Rig()
        self.assertTrue(r.run(1, field(25)).pump_run)           # below start 30 %
        self.assertTrue(r.run(1, field(60, pump_running=True)).pump_run)  # holds in the band
        self.assertFalse(r.run(1, field(81, pump_running=True)).pump_run)  # above stop 80 %
        self.assertFalse(r.run(1, field(60)).pump_run)           # stays off in the band

    def test_min_off_timer_delays_restart(self):
        r = Rig()
        r.im.hr[CtrlHR.MIN_OFF_S] = 10
        r.logic.since_cmd_change = 0.0
        self.assertFalse(r.run(5, field(25)).pump_run)
        self.assertTrue(r.im.ir[CtrlIR.TIMER_REMAINING_S] > 0)
        self.assertTrue(r.run(6, field(25)).pump_run)

    def test_min_run_timer_delays_auto_stop(self):
        r = Rig()
        r.im.hr[CtrlHR.MIN_RUN_S] = 10
        r.run(0.4, field(25))
        self.assertTrue(r.run(3, field(81, pump_running=True)).pump_run)
        self.assertFalse(r.run(8, field(81, pump_running=True)).pump_run)

    def test_off_mode_stops_immediately_despite_min_run(self):
        r = Rig()
        r.im.hr[CtrlHR.MIN_RUN_S] = 60
        r.run(1, field(25, pump_running=True))
        r.im.hr[CtrlHR.MODE_REQUEST] = Mode.OFF
        self.assertFalse(r.run(0.2, field(25, pump_running=True)).pump_run)


class TestInterlocks(unittest.TestCase):
    def test_hh_forces_pump_off_in_manual(self):
        r = Rig()
        r.im.hr[CtrlHR.MODE_REQUEST] = Mode.MANUAL
        r.im.co[CtrlCO.MANUAL_RUN] = True
        self.assertTrue(r.run(1, field(70, pump_running=True)).pump_run)
        out = r.run(0.2, field(96, pump_running=True))
        self.assertFalse(out.pump_run)
        self.assertTrue(r.alarm(Alarm.LEVEL_HH))
        self.assertTrue(out.beacon)

    def test_reservoir_low_blocks_start(self):
        r = Rig()
        self.assertFalse(r.run(1, field(10, reservoir_low=True)).pump_run)
        self.assertTrue(r.alarm(Alarm.RESERVOIR_LOW))

    def test_fail_to_start_latches_until_reset(self):
        r = Rig()
        r.run(6, field(25, pump_running=False))
        self.assertEqual(r.im.ir[CtrlIR.PUMP_STATE], PumpState.FAILED)
        self.assertFalse(r.run(1, field(25)).pump_run)
        r.im.co[CtrlCO.RESET] = True
        self.assertTrue(r.run(0.4, field(25)).pump_run)
        self.assertFalse(r.im.co[CtrlCO.RESET])  # pulse cleared by the controller

    def test_uncommanded_run_alarm(self):
        r = Rig()
        r.run(6, field(60, pump_running=True))
        self.assertTrue(r.alarm(Alarm.PUMP_UNCOMMANDED))


class TestModes(unittest.TestCase):
    def test_local_ignores_hmi_mode(self):
        r = Rig()
        r.im.hr[CtrlHR.MODE_REQUEST] = Mode.OFF
        r.run(0.4, field(25, sel_local=True))
        self.assertEqual(r.im.ir[CtrlIR.MODE_ACTIVE], Mode.AUTO)
        self.assertEqual(r.im.ir[CtrlIR.LOCAL], 1)

    def test_hoa_off_and_hand(self):
        r = Rig()
        self.assertFalse(r.run(1, field(25, hoa_auto=False)).pump_run)
        self.assertEqual(r.im.ir[CtrlIR.MODE_ACTIVE], Mode.OFF)
        r.run(6, field(60, hoa_auto=False, hoa_hand=True, pump_running=True))
        self.assertEqual(r.im.ir[CtrlIR.MODE_ACTIVE], Mode.MANUAL)
        self.assertFalse(r.alarm(Alarm.PUMP_UNCOMMANDED))   # HAND is expected to run it


class TestComms(unittest.TestCase):
    def test_hmi_loss_keeps_auto_and_drops_manual(self):
        r = Rig()
        r.im.hr[CtrlHR.MODE_REQUEST] = Mode.MANUAL
        r.im.co[CtrlCO.MANUAL_RUN] = True
        r.run(1, field(50, pump_running=True))
        r.run(6, field(50, pump_running=True), hmi=False)
        self.assertTrue(r.alarm(Alarm.HMI_COMMS))
        self.assertEqual(r.im.hr[CtrlHR.MODE_REQUEST], Mode.AUTO)
        self.assertFalse(r.im.co[CtrlCO.MANUAL_RUN])
        self.assertTrue(r.run(1, field(25), hmi=False).pump_run)   # auto still works

    def test_io_loss_alarm_and_pump_off(self):
        r = Rig()
        r.run(1, field(25, pump_running=True))
        out = r.run(1.2, None)
        self.assertTrue(r.alarm(Alarm.IO_COMMS))
        self.assertFalse(out.pump_run)


class TestSensor(unittest.TestCase):
    def test_disagreement_falls_back_to_floats(self):
        r = Rig()
        # ultrasonic says 50 % but the high float is wet: sensor is lying
        r.run(4, field(50, float_high_wet=True))
        self.assertTrue(r.alarm(Alarm.SENSOR_FAULT))
        self.assertEqual(r.im.ir[CtrlIR.LEVEL_SOURCE], 1)

    def test_stuck_reading_while_pumping(self):
        r = Rig()
        r.run(16, field(40, pump_running=True, float_low_wet=True))
        self.assertTrue(r.alarm(Alarm.SENSOR_FAULT))


class TestAlarms(unittest.TestCase):
    def test_ack_clears_unacked_but_not_active(self):
        r = Rig()
        r.run(1, field(92))
        self.assertTrue(r.im.ir[CtrlIR.ALARMS_UNACKED] >> Alarm.LEVEL_HI & 1)
        r.im.co[CtrlCO.ACK] = True
        r.run(0.2, field(92))
        self.assertEqual(r.im.ir[CtrlIR.ALARMS_UNACKED], 0)
        self.assertTrue(r.alarm(Alarm.LEVEL_HI))


class TestVendorTestMode(unittest.TestCase):
    def test_reported_level_freezes_but_control_does_not(self):
        r = Rig()
        r.run(1, field(50))
        r.im.hr[CtrlHR.VENDOR_TEST] = 1
        r.run(0.2, field(50))
        out = r.run(1, field(25))
        self.assertEqual(r.im.ir[CtrlIR.LEVEL_X10], 500)
        self.assertTrue(out.pump_run)


if __name__ == "__main__":
    unittest.main()

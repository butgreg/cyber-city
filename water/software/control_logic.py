"""The control program of the software PLC: one scan = read inputs, solve logic, set outputs.

This file has no networking in it, so it can be unit-tested and later
translated line by line into Structured Text for OpenPLC.

Inputs:  a FieldInputs snapshot (or io_ok=False) plus the HMI-written
         coils/holding registers in the controller's ProcessImage.
Outputs: FieldOutputs for the I/O board, plus status in the image's
         input registers / discrete inputs for the HMI.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from modbus_image import ProcessImage
from tags import (ALARM_TEXT, FLOAT_HH_PCT, FLOAT_HIGH_PCT, FLOAT_LOW_PCT,
                  SENSOR_TO_EMPTY_MM, SENSOR_TO_FULL_MM, Alarm, CtrlCO, CtrlDI,
                  CtrlHR, CtrlIR, Interlock, Mode, PumpState)

log = logging.getLogger("logic")

# Timers and limits (GUESSES, tune on the real model)
IO_LOSS_DELAY_S = 1.0        # field reads failing this long = IO comms alarm
HMI_LOSS_DELAY_S = 5.0       # no HMI heartbeat change this long = HMI comms alarm
PUMP_FEEDBACK_DELAY_S = 5.0  # commanded but not running this long = fail to start
UNCOMMANDED_DELAY_S = 5.0    # running but not commanded this long = alarm
SENSOR_FAULT_DELAY_S = 3.0   # disagreement must persist this long
SENSOR_STUCK_S = 15.0        # reading exactly unchanged while pumping = stuck sensor
SENSOR_VALID_MM = (30, 200)  # plausible range (A02YYUW blind zone is 30 mm)
FLOAT_DISAGREE_PCT = 10.0    # ultrasonic vs float switch tolerance
LEVEL_ALARM_DEADBAND = 2.0   # % hysteresis on HI/LO alarms


@dataclass
class FieldInputs:
    float_low_wet: bool = False
    float_high_wet: bool = False
    float_hh_wet: bool = False
    pump_running: bool = False
    sel_local: bool = False
    hoa_hand: bool = False
    hoa_auto: bool = False
    reservoir_low: bool = False
    hh_relay_tripped: bool = False
    valve_open: bool = False
    ultrasonic_mm: int = 0
    outflow_ml_min: int = 0


@dataclass
class FieldOutputs:
    pump_run: bool = False
    beacon: bool = False
    outlet_valve: bool = True


def mm_to_pct(mm: float) -> float:
    span = SENSOR_TO_EMPTY_MM - SENSOR_TO_FULL_MM
    return (SENSOR_TO_EMPTY_MM - mm) / span * 100.0


@dataclass
class _Timer:
    """On-delay timer (TON): output true once input has been true for preset seconds."""
    preset: float
    elapsed: float = 0.0

    def run(self, inp: bool, dt: float) -> bool:
        self.elapsed = self.elapsed + dt if inp else 0.0
        return inp and self.elapsed >= self.preset


@dataclass
class ControlLogic:
    image: ProcessImage
    # retained state
    last: FieldInputs = field(default_factory=FieldInputs)
    pump_cmd: bool = False
    auto_want: bool = False
    pump_failed: bool = False
    sensor_fault: bool = False
    since_cmd_change: float = 1e9
    io_lost_t: _Timer = field(default_factory=lambda: _Timer(IO_LOSS_DELAY_S))
    feedback_t: _Timer = field(default_factory=lambda: _Timer(PUMP_FEEDBACK_DELAY_S))
    uncmd_t: _Timer = field(default_factory=lambda: _Timer(UNCOMMANDED_DELAY_S))
    disagree_t: _Timer = field(default_factory=lambda: _Timer(SENSOR_FAULT_DELAY_S))
    stuck_t: _Timer = field(default_factory=lambda: _Timer(SENSOR_STUCK_S))
    last_mm: int = -1
    hmi_hb: int = 0
    hmi_quiet_s: float = 0.0     # grace period at startup
    hmi_ok: bool = True
    alarms: int = 0
    unacked: int = 0
    hi_alarm: bool = False
    lo_alarm: bool = False
    starts: int = 0
    run_s: float = 0.0
    heartbeat: int = 0
    last_mode: Mode | None = None
    frozen_level_x10: int | None = None

    # ------------------------------------------------------------------
    def scan(self, inp: FieldInputs | None, dt: float) -> FieldOutputs:
        im = self.image
        hr, co = im.hr, im.co

        # 1. field communications -------------------------------------
        io_lost = self.io_lost_t.run(inp is None, dt)
        if inp is not None:
            self.last = inp
        f = self.last            # last good values while comms are lost

        # 2. HMI heartbeat / comms-loss behaviour -------------------------
        hb = hr[CtrlHR.HMI_HEARTBEAT]
        if hb != self.hmi_hb:
            self.hmi_hb, self.hmi_quiet_s = hb, 0.0
        else:
            self.hmi_quiet_s += dt
        hmi_ok = self.hmi_quiet_s < HMI_LOSS_DELAY_S
        if self.hmi_ok and not hmi_ok:
            log.warning("HMI heartbeat lost")
            # Defined behaviour: automatic control carries on. A remote MANUAL
            # run cannot be supervised any more, so fall back to AUTO.
            if hr[CtrlHR.MODE_REQUEST] == Mode.MANUAL:
                hr[CtrlHR.MODE_REQUEST] = Mode.AUTO
                co[CtrlCO.MANUAL_RUN] = False
                log.warning("remote MANUAL dropped to AUTO because the HMI is gone")
        if hmi_ok and not self.hmi_ok:
            log.info("HMI heartbeat present")
        self.hmi_ok = hmi_ok

        # 3. level measurement and validation -----------------------------
        mm = f.ultrasonic_mm
        us_level = mm_to_pct(mm)
        out_of_range = not (SENSOR_VALID_MM[0] <= mm <= SENSOR_VALID_MM[1])
        disagree = (
            (f.float_high_wet and us_level < FLOAT_HIGH_PCT - FLOAT_DISAGREE_PCT)
            or (not f.float_high_wet and us_level > FLOAT_HIGH_PCT + FLOAT_DISAGREE_PCT)
            or (f.float_low_wet and us_level < FLOAT_LOW_PCT - FLOAT_DISAGREE_PCT)
            or (not f.float_low_wet and us_level > FLOAT_LOW_PCT + FLOAT_DISAGREE_PCT)
        )
        stuck = self.stuck_t.run(f.pump_running and mm == self.last_mm and not io_lost, dt)
        if mm != self.last_mm:
            self.last_mm = mm
        if not io_lost and (self.disagree_t.run(out_of_range or disagree, dt) or stuck):
            if not self.sensor_fault:
                log.warning("level sensor fault (mm=%d, range=%s, disagree=%s, stuck=%s)",
                            mm, out_of_range, disagree, stuck)
            self.sensor_fault = True       # latched until RESET
        if self.sensor_fault:
            # coarse level from the float switches
            level = (FLOAT_HH_PCT if f.float_hh_wet else FLOAT_HIGH_PCT if f.float_high_wet
                     else 50.0 if f.float_low_wet else 10.0)
        else:
            level = min(max(us_level, 0.0), 110.0)

        # 4. mode -------------------------------------------------------
        hand = f.hoa_hand
        hoa_off = not f.hoa_hand and not f.hoa_auto
        local = f.sel_local or not f.hoa_auto
        if hoa_off:
            mode = Mode.OFF
        elif hand:
            mode = Mode.MANUAL          # hard-wired HAND, controller only watches
        elif f.sel_local:
            mode = Mode.AUTO            # local automatic, HMI is view-only
        else:
            mode = Mode(hr[CtrlHR.MODE_REQUEST]) if hr[CtrlHR.MODE_REQUEST] in (0, 1, 2) else Mode.OFF
        if mode != self.last_mode:
            log.info("mode %s (%s)", mode.name, "LOCAL" if local else "REMOTE")
            self.last_mode = mode

        # 5. commands: ACK / RESET pulses ---------------------------------
        if co[CtrlCO.RESET]:
            co[CtrlCO.RESET] = False
            if self.pump_failed or self.sensor_fault:
                log.info("RESET: latched trips cleared")
            self.pump_failed = False
            self.sensor_fault = False
            self.feedback_t.elapsed = 0.0
            self.disagree_t.elapsed = 0.0
            self.stuck_t.elapsed = 0.0
        if co[CtrlCO.ACK]:
            co[CtrlCO.ACK] = False
            if self.unacked:
                log.info("alarms acknowledged")
            self.unacked = 0

        # 6. interlocks (force the pump off, override timers) -------------
        hh = f.float_hh_wet or f.hh_relay_tripped
        interlocks = 0
        if hh:
            interlocks |= 1 << Interlock.HH_LEVEL
        if f.reservoir_low:
            interlocks |= 1 << Interlock.RESERVOIR_LOW
        if self.pump_failed:
            interlocks |= 1 << Interlock.PUMP_FAILED
        if io_lost:
            interlocks |= 1 << Interlock.IO_COMMS

        # 7. pump demand ------------------------------------------------
        start_sp = hr[CtrlHR.START_LEVEL_X10] / 10.0
        stop_sp = hr[CtrlHR.STOP_LEVEL_X10] / 10.0
        auto_stop = False                 # a "normal" stop that honours min run time
        if mode == Mode.AUTO:
            if self.sensor_fault:
                start_now, stop_now = not f.float_low_wet, f.float_high_wet
            else:
                start_now, stop_now = level <= start_sp, level >= stop_sp
            if start_now:
                self.auto_want = True
            elif stop_now:
                self.auto_want = False
            want = self.auto_want
            auto_stop = True
        elif mode == Mode.MANUAL and not hand:
            want = bool(co[CtrlCO.MANUAL_RUN])
            self.auto_want = want
        else:
            want = False                  # OFF, or HAND (wiring runs the pump)
            self.auto_want = False

        self.since_cmd_change += dt
        timer_left = 0.0
        cmd = self.pump_cmd
        if want and not cmd:
            wait = hr[CtrlHR.MIN_OFF_S] - self.since_cmd_change
            if wait > 0:
                interlocks |= 1 << Interlock.MIN_OFF_TIMER
                timer_left = wait
            else:
                cmd = True
        elif not want and cmd:
            wait = hr[CtrlHR.MIN_RUN_S] - self.since_cmd_change
            if auto_stop and wait > 0:
                timer_left = wait
            else:
                cmd = False
        if interlocks & ~(1 << Interlock.MIN_OFF_TIMER):
            cmd = False
        if cmd and not self.pump_cmd:
            self.starts = (self.starts + 1) & 0xFFFF
            log.info("pump START (level %.1f %%)", level)
        if not cmd and self.pump_cmd:
            log.info("pump STOP (level %.1f %%)", level)
        if cmd != self.pump_cmd:
            self.since_cmd_change = 0.0
        self.pump_cmd = cmd
        if cmd and timer_left == 0.0:
            timer_left = max(0.0, hr[CtrlHR.MIN_RUN_S] - self.since_cmd_change)

        # 8. pump supervision -------------------------------------------
        supervised = f.hoa_auto and not io_lost
        if self.feedback_t.run(supervised and cmd and not f.pump_running, dt):
            if not self.pump_failed:
                log.warning("pump failed to start")
            self.pump_failed = True
            self.pump_cmd = False
            co[CtrlCO.MANUAL_RUN] = False   # no surprise restart after RESET
        uncommanded = self.uncmd_t.run(supervised and f.pump_running and not cmd, dt)
        if f.pump_running and not io_lost:
            self.run_s += dt
        if self.pump_failed:
            pstate = PumpState.FAILED
        elif f.pump_running:
            pstate = PumpState.RUNNING
        elif self.pump_cmd:
            pstate = PumpState.STARTING
        else:
            pstate = PumpState.STOPPED

        # 9. alarms -------------------------------------------------------
        hi_sp = hr[CtrlHR.HI_ALARM_X10] / 10.0
        lo_sp = hr[CtrlHR.LO_ALARM_X10] / 10.0
        if io_lost:
            self.hi_alarm = self.lo_alarm = False
        else:
            self.hi_alarm = level >= hi_sp or (self.hi_alarm and level > hi_sp - LEVEL_ALARM_DEADBAND)
            self.lo_alarm = level <= lo_sp or (self.lo_alarm and level < lo_sp + LEVEL_ALARM_DEADBAND)
        active = {
            Alarm.LEVEL_HI: self.hi_alarm,
            Alarm.LEVEL_LO: self.lo_alarm,
            Alarm.LEVEL_HH: hh,
            Alarm.PUMP_FAIL: self.pump_failed,
            Alarm.PUMP_UNCOMMANDED: uncommanded,
            Alarm.RESERVOIR_LOW: f.reservoir_low,
            Alarm.SENSOR_FAULT: self.sensor_fault,
            Alarm.IO_COMMS: io_lost,
            Alarm.HMI_COMMS: not hmi_ok,
        }
        new_bits = sum(1 << a for a, on in active.items() if on)
        for a in Alarm:
            bit = 1 << a
            if new_bits & bit and not self.alarms & bit:
                self.unacked |= bit
                log.warning("ALARM  %s", ALARM_TEXT[a])
            elif self.alarms & bit and not new_bits & bit:
                log.info("CLEAR  %s", ALARM_TEXT[a])
        self.alarms = new_bits

        # 10. outputs -----------------------------------------------------
        out = FieldOutputs(
            pump_run=self.pump_cmd,
            beacon=bool(self.unacked) or hh,
            outlet_valve=bool(hr[CtrlHR.VALVE_REQUEST]),
        )

        self.heartbeat = (self.heartbeat + 1) & 0xFFFF
        ir, di = im.ir, im.di
        level_x10 = int(round(max(level, 0.0) * 10))
        if hr[CtrlHR.VENDOR_TEST] == 1:
            # scenario 3 weakness: the screen sees a frozen value, control does not
            if self.frozen_level_x10 is None:
                self.frozen_level_x10 = level_x10
                log.warning("vendor test mode ON: reported level frozen at %.1f %%", level_x10 / 10)
            level_x10 = self.frozen_level_x10
        elif self.frozen_level_x10 is not None:
            self.frozen_level_x10 = None
            log.warning("vendor test mode OFF")
        ir[CtrlIR.LEVEL_X10] = level_x10
        ir[CtrlIR.MODE_ACTIVE] = mode
        ir[CtrlIR.LOCAL] = int(local)
        ir[CtrlIR.PUMP_STATE] = pstate
        ir[CtrlIR.ALARMS_ACTIVE] = self.alarms
        ir[CtrlIR.ALARMS_UNACKED] = self.unacked
        ir[CtrlIR.HEARTBEAT] = self.heartbeat
        ir[CtrlIR.PUMP_STARTS] = self.starts
        ir[CtrlIR.PUMP_RUN_S] = int(self.run_s) & 0xFFFF
        ir[CtrlIR.OUTFLOW_ML_MIN] = f.outflow_ml_min
        ir[CtrlIR.INTERLOCKS] = interlocks
        ir[CtrlIR.TIMER_REMAINING_S] = int(round(timer_left))
        ir[CtrlIR.LEVEL_SOURCE] = int(self.sensor_fault)
        ir[CtrlIR.ULTRASONIC_MM] = mm
        di[CtrlDI.PUMP_CMD] = self.pump_cmd
        di[CtrlDI.PUMP_RUNNING] = f.pump_running
        di[CtrlDI.FLOAT_LOW_WET] = f.float_low_wet
        di[CtrlDI.FLOAT_HIGH_WET] = f.float_high_wet
        di[CtrlDI.FLOAT_HH_WET] = f.float_hh_wet
        di[CtrlDI.IO_OK] = not io_lost
        di[CtrlDI.HMI_OK] = hmi_ok
        di[CtrlDI.VALVE_OPEN] = f.valve_open
        di[CtrlDI.RESERVOIR_LOW] = f.reservoir_low
        return out

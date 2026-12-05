"""Register maps (the "tag database") for every Modbus device in the station.

All addresses are 0-based, as pymodbus and Wireshark show them.
Scaled values: "x10" means the register holds the value times 10
(e.g. 523 = 52.3 %).

Devices and default ports (all on one PC for the simulator setup):

  FIELD I/O  127.0.0.1:5021  stand-in for the ESP32 I/O board on the model
  WORLD      127.0.0.1:5029  simulator-only "physical world" knobs for the presenter
  CONTROLLER 127.0.0.1:5020  the software PLC; the HMI talks only to this

Port 502 is the real Modbus port. 5020+ are used so nothing needs admin rights.
"""

from enum import IntEnum

FIELD_PORT = 5021
WORLD_PORT = 5029
CONTROLLER_PORT = 5020


# --------------------------------------------------------------------------
# FIELD I/O (ESP32 stand-in). The controller is its only client.
# --------------------------------------------------------------------------
class FieldDI(IntEnum):
    """Discrete inputs: wired switches and contacts on the model."""
    FLOAT_LOW_WET = 0      # low float switch is submerged (level above ~20 %)
    FLOAT_HIGH_WET = 1     # high float switch is submerged (level above ~85 %)
    FLOAT_HH_WET = 2       # high-high float (also hard-wired to cut pump power)
    PUMP_RUNNING = 3       # pump run feedback (current sense / flow switch)
    SEL_LOCAL = 4          # Local/Remote key switch is in LOCAL
    HOA_HAND = 5           # Hand-Off-Auto selector in HAND
    HOA_AUTO = 6           # Hand-Off-Auto selector in AUTO (neither = OFF)
    RESERVOIR_LOW = 7      # lower (supply) reservoir too low: pump would run dry
    HH_RELAY_TRIPPED = 8   # hard-wired HH relay has opened the pump enable circuit
    VALVE_OPEN = 9         # outlet (town supply) valve open limit switch


class FieldIR(IntEnum):
    """Input registers: analog values."""
    ULTRASONIC_MM = 0      # distance from sensor down to water surface, mm
    OUTFLOW_ML_MIN = 1     # town demand flow, mL/min
    IO_HEARTBEAT = 2       # increments every I/O cycle


class FieldCO(IntEnum):
    """Coils: outputs to the model."""
    PUMP_RUN = 0           # pump driver (MOSFET/relay) on
    BEACON = 1             # alarm beacon / buzzer
    OUTLET_VALVE = 2       # NC solenoid outlet valve energised = open


class FieldHR(IntEnum):
    """Holding registers."""
    WATCHDOG = 0           # controller writes a changing counter; if it stops
                           # changing, the I/O board applies its failsafe


N_FIELD = dict(n_co=3, n_di=10, n_hr=1, n_ir=3)


# --------------------------------------------------------------------------
# WORLD (simulator only). Not part of the real plant: it represents the
# presenter's hands on the model and a "god view" of the true tank level.
# --------------------------------------------------------------------------
class WorldHR(IntEnum):
    DEMAND_PCT = 0         # town demand / return valve opening, 0-100
    SEL_LOCAL = 1          # Local/Remote key switch: 1 = LOCAL
    HOA = 2                # 0 = OFF, 1 = HAND, 2 = AUTO
    FAULT_PUMP_FAIL = 3    # 1 = pump will not run (seized / broken driver)
    FAULT_SENSOR_FREEZE = 4  # 1 = ultrasonic reading stuck at its last value
    FAULT_SENSOR_OFFSET = 5  # signed mm added to the ultrasonic reading
    FAULT_HH_STUCK = 6     # 1 = HH float stuck dry (hardware backstop fails)
    LEAK_ML_MIN = 7        # water lost from the loop (drains the reservoir)
    REFILL = 8             # write 1: restore the water inventory
    FAULT_IO_OFFLINE = 9   # 1 = field I/O board stops answering (cable pulled)


class WorldIR(IntEnum):
    TRUE_LEVEL_X10 = 0     # actual tank level, % x10 (what the clear tank shows)
    TANK_ML = 1
    RESERVOIR_ML = 2


N_WORLD = dict(n_co=1, n_di=1, n_hr=10, n_ir=3)


# --------------------------------------------------------------------------
# CONTROLLER (software PLC), as seen by the HMI.
# --------------------------------------------------------------------------
class Mode(IntEnum):
    OFF = 0
    AUTO = 1
    MANUAL = 2


class PumpState(IntEnum):
    STOPPED = 0
    STARTING = 1           # commanded on, waiting for run feedback
    RUNNING = 2
    FAILED = 3             # latched fail-to-start, needs RESET


class Alarm(IntEnum):
    """Bit numbers in the ALARMS_ACTIVE / ALARMS_UNACKED registers."""
    LEVEL_HI = 0
    LEVEL_LO = 1
    LEVEL_HH = 2           # HH float or HH relay
    PUMP_FAIL = 3          # fail to start (latched)
    PUMP_UNCOMMANDED = 4   # running without a command (bypass / Hand at panel?)
    RESERVOIR_LOW = 5      # dry-run interlock active
    SENSOR_FAULT = 6       # ultrasonic out of range or disagrees with floats
    IO_COMMS = 7           # controller lost the field I/O board
    HMI_COMMS = 8          # controller stopped hearing the HMI heartbeat


ALARM_TEXT = {
    Alarm.LEVEL_HI: "Tank level high",
    Alarm.LEVEL_LO: "Tank level low",
    Alarm.LEVEL_HH: "Tank level HIGH-HIGH (hardware trip)",
    Alarm.PUMP_FAIL: "Pump failed to start (reset required)",
    Alarm.PUMP_UNCOMMANDED: "Pump running without a command",
    Alarm.RESERVOIR_LOW: "Supply reservoir low: pump dry-run interlock",
    Alarm.SENSOR_FAULT: "Level sensor fault: using float switches",
    Alarm.IO_COMMS: "Field I/O communications lost",
    Alarm.HMI_COMMS: "HMI communications lost",
}


class Interlock(IntEnum):
    """Bit numbers in INTERLOCKS: why the pump is being held off."""
    HH_LEVEL = 0
    RESERVOIR_LOW = 1
    PUMP_FAILED = 2
    IO_COMMS = 3
    MIN_OFF_TIMER = 4      # anti-short-cycle timer (holds a start, not a trip)


class CtrlCO(IntEnum):
    """Coils the HMI writes."""
    MANUAL_RUN = 0         # pump run request in REMOTE + MANUAL
    ACK = 1                # pulse: acknowledge all alarms (controller clears it)
    RESET = 2              # pulse: reset latched trips (controller clears it)


class CtrlHR(IntEnum):
    """Holding registers the HMI writes (setpoints and requests)."""
    HMI_HEARTBEAT = 0      # HMI increments every second
    MODE_REQUEST = 1       # Mode (used only when the station is in REMOTE)
    START_LEVEL_X10 = 2    # auto: start pump at or below this level
    STOP_LEVEL_X10 = 3     # auto: stop pump at or above this level
    HI_ALARM_X10 = 4
    LO_ALARM_X10 = 5
    MIN_RUN_S = 6          # minimum pump run time
    MIN_OFF_S = 7          # minimum pump off time before a restart
    VALVE_REQUEST = 8      # 1 = outlet valve open (town supply on)
    # 9 unused
    VENDOR_TEST = 10       # DELIBERATE WEAKNESS for scenario 3: undocumented
                           # "vendor test mode". 1 = LEVEL_X10 reported to the HMI
                           # freezes while control keeps using the real level.


class CtrlIR(IntEnum):
    """Input registers the HMI reads."""
    LEVEL_X10 = 0          # level the controller is using, % x10
    MODE_ACTIVE = 1        # Mode actually in force
    LOCAL = 2              # 1 = station in LOCAL (HMI commands ignored)
    PUMP_STATE = 3         # PumpState
    ALARMS_ACTIVE = 4      # bitmask of Alarm
    ALARMS_UNACKED = 5     # bitmask of Alarm
    HEARTBEAT = 6          # increments every scan
    PUMP_STARTS = 7        # start counter
    PUMP_RUN_S = 8         # accumulated pump run time, seconds (wraps at 65535)
    OUTFLOW_ML_MIN = 9
    INTERLOCKS = 10        # bitmask of Interlock
    TIMER_REMAINING_S = 11 # min-run or min-off time left
    LEVEL_SOURCE = 12      # 0 = ultrasonic, 1 = float switches (sensor fault)
    ULTRASONIC_MM = 13     # raw reading, for engineers


class CtrlDI(IntEnum):
    """Discrete inputs the HMI reads (mirrors of field signals)."""
    PUMP_CMD = 0
    PUMP_RUNNING = 1
    FLOAT_LOW_WET = 2
    FLOAT_HIGH_WET = 3
    FLOAT_HH_WET = 4
    IO_OK = 5
    HMI_OK = 6
    VALVE_OPEN = 7
    RESERVOIR_LOW = 8


N_CTRL = dict(n_co=3, n_di=9, n_hr=11, n_ir=14)

# Default setpoints (GUESSES, tune on the real model)
DEFAULTS = {
    CtrlHR.MODE_REQUEST: Mode.AUTO,
    CtrlHR.START_LEVEL_X10: 300,   # 30 %
    CtrlHR.STOP_LEVEL_X10: 800,    # 80 %
    CtrlHR.HI_ALARM_X10: 900,      # 90 %
    CtrlHR.LO_ALARM_X10: 150,      # 15 %
    CtrlHR.MIN_RUN_S: 10,
    CtrlHR.MIN_OFF_S: 10,
    CtrlHR.VALVE_REQUEST: 1,
}

# Tank geometry for the ultrasonic sensor. Sized to the wiring plan: upper tank
# about 15 cm square, about 20 cm tall overall, DFRobot A02YYUW sensor (3 cm
# blind zone). GUESS: 120 mm of usable water depth, sensor 40 mm above the
# full mark. Shared by simulator and controller.
SENSOR_TO_FULL_MM = 40
SENSOR_TO_EMPTY_MM = 160
FLOAT_LOW_PCT = 20.0
FLOAT_HIGH_PCT = 85.0
FLOAT_HH_PCT = 95.0

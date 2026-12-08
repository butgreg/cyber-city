"""Tag database for the three-tank water system on CLICK PLUS PLCs.

This mirrors water/plc/TAG_MAP.md, which is the single source of truth.
Every address here is 0-based, as sent on the wire.

Devices (one PC / real addresses on the demo network):

  PLC-100    127.0.0.1:5020  / 172.16.3.50:502   CLICK PLUS, pump station and controller (the HMI's PLC)
  PLC-200    127.0.0.1:5032  / 172.16.3.52:502   CLICK PLUS, Tank A (west) tower
  PLC-300    127.0.0.1:5033  / 172.16.3.53:502   CLICK PLUS, Tank B (east) tower
  field I/O  127.0.0.1:5021-5023                 simulator only: the copper at PLC-100/200/300
  WORLD      127.0.0.1:5029                      simulator only: the presenter's hands and the true water levels

On one PC, clickplc.py runs the three PLC programs (water/plc/click/) in pyrung.
"""

from enum import IntEnum

PLC_PORT = 5020
TOWER_PLC_PORTS = {200: 5032, 300: 5033}
RTU_PORTS = {100: 5021, 200: 5022, 300: 5023}     # simulated field I/O of each PLC
WORLD_PORT = 5029


# ---------------------------------------------------------------- field I/O images (simulator side, 0-based)
# Kept in the order of the retired ESP32 RTUs; the PLC terminals are in TAG_MAP.md.
class R100DI(IntEnum):
    HAND = 0            # HS-101 in HAND
    AUTO = 1            # HS-101 in AUTO (neither = OFF)
    LOCAL = 2           # HS-102 in LOCAL
    K1_CHAIN_OK = 3     # E-stop, board-down switch and LSLL-100 all healthy
    PUMP_RUNNING = 4    # YS-101
    ESTOP_OK = 5        # E-stop released and board down (XS-101)
    LSL_WET = 6         # LSL-100 reservoir low float (38 mm) wet
    FD = 7              # fill demand: a fill valve has power (hard-wired, diode-OR from both towers)


class R100IR(IntEnum):
    FT101_ML_MIN = 0    # delivered flow (LT-100 dropped in v0.4: reservoir has floats only)
    HEARTBEAT = 1


class R100CO(IntEnum):
    P101_RUN = 0
    XA100_BEACON = 1    # on while any alarm is active
    XA101_HORN = 2      # optional buzzer: on while unacknowledged


class TankDI(IntEnum):
    LSL_WET = 0         # LSL-x01 float (15 mm) wet: service lights / emergency floor
    FILL_POWERED = 1    # XV-x01 coil has power (after the HH relay)
    SUPPLY_POWERED = 2  # XV-x02 coil has power
    LSHH_HEALTHY = 3    # LSHH-x01 float (115 mm) dry, HH relay energised
    START_WET = 4       # LSL-x02 float (45 mm) wet: fill start
    STOP_WET = 5        # LSH-x01 float (100 mm) wet: fill stop


class TankIR(IntEnum):
    HEARTBEAT = 0       # float-only towers (v0.4): no level transmitter


class TankCO(IntEnum):
    FILL_OPEN = 0
    SUPPLY_OPEN = 1


RTU_WATCHDOG_HR = 0     # the PLC writes a changing counter here
N_R100 = dict(n_co=3, n_di=8, n_hr=1, n_ir=2)
N_TANK = dict(n_co=2, n_di=6, n_hr=1, n_ir=1)


# ---------------------------------------------------------------- PLC-100 (what the HMI sees)
# CLICK's fixed Modbus map: holding register n = DS(n+1), coil 16384 + n = C(n+1).
# Status HR 0-26 = DS1-DS27, requests HR 1024-1063 = DS1025-DS1064 (same numbers as before).
# The HMI's view of the field I/O, in the old RTU layout (8 bits per site), as C bits read
# with FC 1: outputs C1001-C1024, inputs C1101-C1124.
COIL_MIRROR = {100: 17384, 200: 17392, 300: 17400}     # C1001, C1009, C1017
INPUT_MIRROR = {100: 17484, 200: 17492, 300: 17500}    # C1101, C1109, C1117
MW_BASE = 1024
# PLC-100's last accepted copy of the request block (Shadow, DS2025-DS2064). Internal: only
# the ladder writes it. A Modbus write here from any host is an attack (detection rule W5).
SHADOW_BASE = 2024


class Status(IntEnum):
    """Holding registers 0-26 = DS1-DS27, written by PLC-100."""
    HEARTBEAT = 0
    MODE = 1            # 0 OFF, 1 AUTO, 2 MANUAL
    LOCAL = 2
    PUMP_STATE = 3      # 0 stopped, 1 starting, 2 running, 3 failed/tripped
    ALARMS1 = 4         # Tank A bits 0-7, Tank B bits 8-15
    ALARMS2 = 5         # station
    UNACK1 = 6
    UNACK2 = 7
    INTERLOCKS = 8
    FILL_TARGET = 9     # 0 none, 1 A, 2 B, 3 both
    BAND_A = 10         # 0 <15, 1 15-45, 2 45-100, 3 100-115, 4 HH (frozen while VENDOR_TEST = 1)
    BAND_B = 11
    RES_STATE = 12      # 0 OK, 1 LOW (LSL-100), 2 LOW-LOW (LSLL-100), 3 unknown
    FLOW = 13           # mL/min
    STORED = 14         # mL in both towers
    TTE_A = 15          # s to emergency floor, 32767 = n/a
    TTE_B = 16
    DEMAND_A = 17       # mL/min estimate
    DEMAND_B = 18
    STARTS = 19
    RUN_MIN = 20
    TIMER_S = 21
    COMMS = 22          # bit 0 pump station I/O (always 1, local to PLC-100), 1 PLC-200, 2 PLC-300, 3 HMI
    FLOAT_FAULT = 23    # bit 0 Tank A floats disagree, bit 1 Tank B
    FILL_TIME_S = 24
    FLOATS = 25         # HMI-facing tower inputs (frozen by VENDOR_TEST): A bits 0-5, B bits 8-13,
                        # each in TankDI order: LSL, fill powered, supply powered, LSHH ok, start, stop
    SAFE_TO_LIFT = 26   # 1 = pump stopped, fill valves shut, both towers below their low float


N_STATUS = 27


class Cmd(IntEnum):
    """Holding register 1024 + n = DS(1025 + n), written by the HMI."""
    HMI_HEARTBEAT = 0
    MODE_REQUEST = 1
    MANUAL_PUMP = 2
    MANUAL_FILL_A = 3
    MANUAL_FILL_B = 4
    ACK = 5
    RESET = 6
    FILL_ENABLE_A = 7
    FILL_ENABLE_B = 8
    PRIORITY = 9        # 1 = Tank A first, 2 = Tank B first
    VENDOR_TEST = 10    # deliberate weakness (scenario 3)
    SUPPLY_A = 11
    SUPPLY_B = 12
    MIN_RUN_S = 20
    MIN_OFF_S = 21
    MAX_FILL_S = 22
    NO_FLOW = 23        # mL/min the pump must reach within 2 s
    SHARE_S = 24        # waiting tower below fill start this long: fill both
    LOW_S = 25          # LOW alarm: below fill start this long while calling
    LSL_MM = 26         # float heights (mm) and vessel area: estimates and HMI drawing only
    START_MM = 27
    STOP_MM = 28
    HH_MM = 29
    ML_PER_MM_X100 = 30
    FILL_TIMEOUT_S = 31  # filling with no float change for this long: leak trip (30-900 s)
    FT101_K = 32        # FT-101 mL per 100 pulses (GUESS 17 until calibrated)


N_CMD = 40


class Mode(IntEnum):
    OFF = 0
    AUTO = 1
    MANUAL = 2


TANK_ALARMS = ["High level", "Low level (below fill start too long)", "Emergency floor (sector lights out)",
               "HIGH-HIGH (fill valve tripped)", "Float switches disagree",
               "Tower PLC communications lost", "Flow/level mismatch", "Fill valve fault"]
STATION_ALARMS = ["Reservoir low (LSL-100): water missing from the loop",
                  "Reservoir low-low or drip-tray leak (LSLL-100 / TF chain): pump blocked in hardware",
                  "LSLL chain open with LSL-100 wet: drip-tray leak or float fault", "",
                  "E-stop pressed or board up",
                  "Pump failed to start", "Pump no-flow trip (no flow within 2 s)",
                  "Pump tripped: no fill valve open",
                  "Pump running without a command", "",
                  "HMI communications lost",
                  "Leak trip: filling with no float change (fill timeout)",
                  "Leak trip: delivered water did not reach the tower",
                  "Pump tripped: reservoir low (LSL-100)",
                  "K1 chain dropped (E-stop, board up, LSLL or wet drip tray): RESET or turn HOA to OFF"]
INTERLOCKS = ["E-stop / board up / LSLL / drip tray", "Reservoir low-low or drip tray wet", "Pump tripped (RESET or HOA to OFF)",
              "No fill valve proven open", "Anti-short-cycle timer", "", "HOA not in AUTO"]
BANDS = ["empty (below low float)", "low (below fill start)", "normal", "full (above fill stop)", "HIGH-HIGH"]
RES_STATES = ["OK", "LOW", "LOW-LOW", "unknown"]

# Geometry (v0.5 design: screw-lid jar, 95 mm ID; GUESS until the jar is measured)
TANK_ML_PER_MM = 7.1        # ~71 cm2
RES_ML_PER_MM = 120.0       # 40 x 30 cm tub
TANK_OVERFLOW_MM = 125      # standpipe top
TANK_HH_MM = 115
TANK_LSL_MM = 15
TANK_START_MM = 45
TANK_STOP_MM = 100
RES_LSL_MM = 38
RES_LSLL_MM = 32

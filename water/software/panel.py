"""Presenter's panel for the simulator: flip the 'physical' switches and inject faults.

This talks to the simulator's WORLD port (5029), which stands for the presenter's
hands on the model. It is not part of the control system.

Examples:
  python panel.py status
  python panel.py demand a 400           Tank A sector demand, mL/min at 70 mm (B the same)
  python panel.py local on|off           Local/Remote key switch at the pump station
  python panel.py hoa off|hand|auto      Hand-Off-Auto selector
  python panel.py estop on|off           E-stop pressed
  python panel.py board up|down          lift the hinged board (ZS-001)
  python panel.py fault pump on|off      pump will not run
  python panel.py fault valve a on|off   XV-201 (or b: XV-301) will not open
  python panel.py fault hh a on|off      LSHH-201 stuck dry (hardware backstop fails)
  python panel.py fault stopdry a on|off fill-stop float LSH-201 stuck dry
  python panel.py fault stopwet a on|off fill-stop float LSH-201 stuck wet
  python panel.py offline 100|200|300 on|off   pull that PLC's network cable (it keeps running)
  python panel.py leak 300               lose 300 mL/min from the reservoir (0 stops)
  python panel.py refill                 put the water back and reset the levels
  python panel.py clear                  remove all faults: AUTO, REMOTE, demand 150/150
"""

import sys

from pymodbus.client import ModbusTcpClient

from process_sim import World
from tags import WORLD_PORT

ONOFF = {"on": 1, "off": 0, "1": 1, "0": 0, "up": 1, "down": 0}
TANK_BIT = {"a": 2, "b": 4}
MASKS = {"valve": World.FILL_STUCK, "hh": World.LSHH_STUCK,
         "stopdry": World.STOP_STUCK_DRY, "stopwet": World.STOP_STUCK_WET}


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    host = "127.0.0.1"
    c = ModbusTcpClient(host, port=WORLD_PORT, timeout=2)
    if not c.connect():
        print(f"cannot reach the simulator at {host}:{WORLD_PORT}")
        return 1

    def rd(reg):
        return c.read_holding_registers(reg, count=1).registers[0]

    def wr(reg, val):
        c.write_register(reg, int(val) & 0xFFFF)

    def setbit(reg, bit, on):
        v = rd(reg)
        wr(reg, (v | bit) if on else (v & ~bit))

    cmd, args = argv[0], argv[1:]
    if cmd == "status":
        hr = c.read_holding_registers(0, count=World.N_HR).registers
        ir = c.read_input_registers(0, count=World.N_IR).registers
        print(f"true levels: Tank A {ir[World.TRUE_A] / 10:.1f} mm, Tank B {ir[World.TRUE_B] / 10:.1f} mm, "
              f"reservoir {ir[World.TRUE_RES] / 10:.1f} mm; total {ir[World.TOTAL_ML]} mL, "
              f"overflowed {ir[World.OVERFLOWED_ML]} mL")
        print(f"demand A {hr[World.DEMAND_A]} B {hr[World.DEMAND_B]} mL/min | "
              f"HOA {['OFF', 'HAND', 'AUTO'][hr[World.HOA]]} | local {hr[World.SEL_LOCAL]} | "
              f"E-stop {hr[World.ESTOP]} | board up {hr[World.BOARD_UP]} | leak {hr[World.LEAK_ML_MIN]} mL/min")
        print(f"faults: pump {hr[World.PUMP_FAIL]} valve {hr[World.FILL_STUCK]} hh {hr[World.LSHH_STUCK]} "
              f"stopdry {hr[World.STOP_STUCK_DRY]} stopwet {hr[World.STOP_STUCK_WET]} offline {hr[World.OFFLINE]}"
              "  (masks: 1 PLC-100, 2 PLC-200 Tank A, 4 PLC-300 Tank B)")
    elif cmd == "demand":
        wr(World.DEMAND_A if args[0].lower() == "a" else World.DEMAND_B, int(args[1]))
    elif cmd == "local":
        wr(World.SEL_LOCAL, ONOFF[args[0]])
    elif cmd == "hoa":
        wr(World.HOA, {"off": 0, "hand": 1, "auto": 2}[args[0]])
    elif cmd == "estop":
        wr(World.ESTOP, ONOFF[args[0]])
    elif cmd == "board":
        wr(World.BOARD_UP, ONOFF[args[0]])
    elif cmd == "fault" and args[0] == "pump":
        wr(World.PUMP_FAIL, ONOFF[args[1]])
    elif cmd == "fault" and args[0] in MASKS:
        setbit(MASKS[args[0]], TANK_BIT[args[1].lower()], ONOFF[args[2]])
    elif cmd == "offline":
        setbit(World.OFFLINE, {"100": 1, "200": 2, "300": 4}[args[0]], ONOFF[args[1]])
    elif cmd == "leak":
        wr(World.LEAK_ML_MIN, int(args[0]))
    elif cmd == "refill":
        wr(World.REFILL, 1)
    elif cmd == "clear":
        for reg in (World.SEL_LOCAL, World.ESTOP, World.BOARD_UP, World.PUMP_FAIL, World.LEAK_ML_MIN,
                    World.OFFLINE, World.STOP_STUCK_DRY, World.STOP_STUCK_WET, World.FILL_STUCK,
                    World.LSHH_STUCK):
            wr(reg, 0)
        wr(World.HOA, 2)
        wr(World.DEMAND_A, 150)
        wr(World.DEMAND_B, 150)
    else:
        print(__doc__)
        return 2
    c.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

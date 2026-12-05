"""Presenter's panel for the simulator: flip the 'physical' switches and inject faults.

This talks to the simulator's WORLD port (5029), which stands for the
presenter's hands on the model. It is not part of the control system.

Examples:
  python panel.py status
  python panel.py demand 70          town demand / return valve 0-100 %
  python panel.py local on|off       Local/Remote key switch
  python panel.py hoa off|hand|auto  Hand-Off-Auto selector
  python panel.py fault pump on|off            pump will not run
  python panel.py fault freeze on|off          ultrasonic reading stuck
  python panel.py fault offset -60             ultrasonic reads 60 mm short (0 clears)
  python panel.py fault hh on|off              HH float stuck dry
  python panel.py fault io on|off              field I/O board stops answering
  python panel.py leak 300                     lose 300 mL/min from the loop (0 stops)
  python panel.py refill                       restore the water inventory
  python panel.py clear                        remove all faults, AUTO, REMOTE, demand 40
"""

import sys

from pymodbus.client import ModbusTcpClient

from tags import WORLD_PORT, WorldHR, WorldIR

ONOFF = {"on": 1, "off": 0, "1": 1, "0": 0}
FAULTS = {"pump": WorldHR.FAULT_PUMP_FAIL, "freeze": WorldHR.FAULT_SENSOR_FREEZE,
          "offset": WorldHR.FAULT_SENSOR_OFFSET, "hh": WorldHR.FAULT_HH_STUCK,
          "io": WorldHR.FAULT_IO_OFFLINE}


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    host = "127.0.0.1"
    c = ModbusTcpClient(host, port=WORLD_PORT, timeout=2)
    if not c.connect():
        print(f"cannot reach the simulator at {host}:{WORLD_PORT}")
        return 1
    w = lambda reg, val: c.write_register(reg, int(val) & 0xFFFF)  # noqa: E731
    cmd, args = argv[0], argv[1:]
    if cmd == "demand":
        w(WorldHR.DEMAND_PCT, max(0, min(100, int(args[0]))))
    elif cmd == "local":
        w(WorldHR.SEL_LOCAL, ONOFF[args[0]])
    elif cmd == "hoa":
        w(WorldHR.HOA, {"off": 0, "hand": 1, "auto": 2}[args[0]])
    elif cmd == "fault":
        name, val = args[0], args[1]
        w(FAULTS[name], int(val) if name == "offset" else ONOFF[val])
    elif cmd == "leak":
        w(WorldHR.LEAK_ML_MIN, int(args[0]))
    elif cmd == "refill":
        w(WorldHR.REFILL, 1)
    elif cmd == "clear":
        for reg in FAULTS.values():
            w(reg, 0)
        w(WorldHR.LEAK_ML_MIN, 0)
        w(WorldHR.SEL_LOCAL, 0)
        w(WorldHR.HOA, 2)
        w(WorldHR.DEMAND_PCT, 40)
    elif cmd != "status":
        print(__doc__)
        return 2
    hr = c.read_holding_registers(0, count=len(WorldHR)).registers
    ir = c.read_input_registers(0, count=len(WorldIR)).registers
    print(f"TRUE tank level {ir[WorldIR.TRUE_LEVEL_X10] / 10:.1f} %  "
          f"(tank {ir[WorldIR.TANK_ML]} mL, reservoir {ir[WorldIR.RESERVOIR_ML]} mL)")
    hoa = ["OFF", "HAND", "AUTO"][min(hr[WorldHR.HOA], 2)]
    print(f"demand {hr[WorldHR.DEMAND_PCT]} %  | panel: {'LOCAL' if hr[WorldHR.SEL_LOCAL] else 'REMOTE'}, HOA {hoa}"
          f"  | leak {hr[WorldHR.LEAK_ML_MIN]} mL/min")
    active = [n for n, r in FAULTS.items() if hr[r]]
    print("faults:", ", ".join(f"{n}={hr[FAULTS[n]] if n != 'offset' else hr[FAULTS[n]] - (65536 if hr[FAULTS[n]] > 32767 else 0)}"
                                for n in active) or "none")
    c.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""PLC-200 / PLC-300: sector tower CLICK PLUS (one program, loaded into both tower PLCs).

Hardware per tower (one donated kit): C2-01CPU, C2-08DR-6V in the option slot,
C0-08CDR (stack slot 1), C0-08SIM (stack slot 2), 24 V wall adapter.

The tower PLC is the field station for one water tower. It reads the floats and valve
feedback, drives the fill and supply valve relays, and serves both to PLC-100 over
Modbus TCP. PLC-100 runs the control strategy. The tower PLC adds two local protections
that no network write can remove:

* Fill valve closes 5 s after PLC-100's heartbeat bit stops changing (fail-safe).
  The supply valve holds its last command, so the sector keeps its water.
* Fill valve stays closed while the fill-stop float (LSH-x01) is wet.

The LSHH relay K-x01 still cuts the fill valve coil in hardware, below this program.

Exchange with PLC-100 (CLICK C bits, Modbus coils 16385+):
  C1  FILL_CMD      written by PLC-100      C11 LSL_WET (low float)
  C2  SUPPLY_CMD    written by PLC-100      C12 FILL_POWERED
  C3  MASTER_BEAT   toggled by PLC-100      C13 SUPPLY_POWERED
                                            C14 LSHH_HEALTHY
                                            C15 START_WET (fill start float)
                                            C16 STOP_WET (fill stop float)
                                            C17 TOWER_BEAT (toggles every 0.5 s)
                                            C18 FAILSAFE (PLC-100 lost, fill held shut)
"""

from __future__ import annotations

from pyrung import Program, rung, out, on_delay, rise, fall, Or, toggle, system

try:
    from .alloc import Alloc
except ImportError:  # run as a script
    from alloc import Alloc

# Analog inputs read a 12 V node through a 10k/10k divider (about 6 V when powered).
# GUESS: threshold until the divider is measured on the bench.
POWERED_V = 3.0


def build():
    a = Alloc(prefix="Tw_")

    # ---- physical inputs (C0-08CDR, 12-24 V inputs: all 12 V float circuits)
    lsl = a.input(101, "LSL_x01", "low float wet: sector lights / emergency floor")
    below = a.input(102, "LSL_x02_Below", "12 V lamp node: level below fill-start float (45 mm)")
    stop = a.input(103, "LSH_x01", "fill-stop float wet")
    lshh = a.input(104, "LSHH_ok", "LSHH dry, K-x01 energised")
    # ---- analog inputs (C2-08DR-6V AD1/AD2, 0-10 V) on valve coil nodes via 10k/10k dividers
    fill_v = a.real("XVx01_V", "fill valve coil node, volts after divider", addr=1)
    supply_v = a.real("XVx02_V", "supply valve coil node, volts after divider", addr=2)
    # ---- outputs (C2-08DR-6V relays, each drives a 12 V interposing relay)
    fill_out = a.output(1, "KVx01", "fill valve interposing relay")
    supply_out = a.output(2, "KVx02", "supply valve interposing relay")

    # ---- exchange bits (see module docstring)
    fill_cmd = a.bit("FillCmd", "from PLC-100", addr=1)
    supply_cmd = a.bit("SupplyCmd", "from PLC-100", addr=2)
    master_beat = a.bit("MasterBeat", "toggled by PLC-100", addr=3)
    st = a.bits("St", 8, addr=11)
    # internal
    master_chg = a.bit("MasterChg", "PLC-100 heartbeat changed this scan", addr=21)
    loss = a.timer("MasterLoss")

    with Program(strict=False) as logic:
        # inputs to the exchange block, in the order PLC-100 reads them
        with rung(lsl):
            out(st[1])
        with rung(fill_v > POWERED_V):
            out(st[2])
        with rung(supply_v > POWERED_V):
            out(st[3])
        with rung(lshh):
            out(st[4])
        with rung(~below):
            out(st[5])
        with rung(stop):
            out(st[6])
        with rung(rise(system.sys.clock_500ms)):
            toggle(st[7])
        # PLC-100 watchdog: its beat bit must change at least every 5 s
        with rung(Or(rise(master_beat), fall(master_beat))):
            out(master_chg)
        with rung(~master_chg):
            on_delay(loss, 5000)
        with rung(loss.Done):
            out(st[8])
        # outputs
        with rung(fill_cmd, ~st[8], ~stop):
            out(fill_out)
        with rung(supply_cmd):
            out(supply_out)

    tags = dict(lsl=lsl, below=below, stop=stop, lshh=lshh, fill_v=fill_v, supply_v=supply_v,
                fill_out=fill_out, supply_out=supply_out, fill_cmd=fill_cmd,
                supply_cmd=supply_cmd, master_beat=master_beat, st=st)
    return logic, a.tagmap(), tags

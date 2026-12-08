"""PLC-100: pump station CLICK PLUS and water station controller.

Hardware (one donated kit): C2-01CPU, C2-08DR-6V in the option slot, C0-08CDR (stack
slot 1), C0-08SIM (stack slot 2), 24 V wall adapter. Address 172.16.3.50, Modbus TCP 502.

This is the ladder version of the former OpenPLC program (water_station.st, retired 6 Dec
2026, commit c7d78b9). The behaviour is the same, rung for rung where possible; the
differences are listed in water/plc/TAG_MAP.md under "Changes from the OpenPLC program".

The HMI sees the same holding registers as before: on a CLICK, holding register n is DS(n+1),
so status HR 0-26 is DS1-DS27 and requests HR 1024-1063 are DS1025-DS1064.

PLC-100 polls the two tower PLCs round robin with Receive and Send instructions (one
request at a time). Values marked GUESS come from the v0.5 design and need commissioning.
"""

from __future__ import annotations

from types import SimpleNamespace

from pyrung import (And, ModbusTcpTarget, Or, Program, blockcopy, copy, count_up, fall, latch, math,
                    on_delay, out, pack_bits, receive, reset, rise, rung, send, system, toggle)

try:
    from .alloc import Alloc
except ImportError:  # run as a script
    from alloc import Alloc

# Real network (export); the simulator passes its own targets
TOWER_A = ("PLC-200", "172.16.3.52", 502)
TOWER_B = ("PLC-300", "172.16.3.53", 502)

ESTOP_OK_V = 3.0          # GUESS: XS-101 node through a 10k/10k divider reads about 6 V when healthy
FT101_ML_PER_100P = 17    # GUESS: mL per 100 pulses of FT-101; setting HR 1056

# HMI request block index (= %MW number of the OpenPLC program, = HR - 1024)
HB, MODE_REQ, MAN_PUMP, MAN_FILL_A, MAN_FILL_B, ACK, RESET = 0, 1, 2, 3, 4, 5, 6
FILL_EN_A, FILL_EN_B, PRIORITY, VENDOR_TEST, SUPPLY_A, SUPPLY_B = 7, 8, 9, 10, 11, 12
MIN_RUN, MIN_OFF, MAX_FILL, NO_FLOW, SHARE_S, LOW_S = 20, 21, 22, 23, 24, 25
LSL_MM, START_MM, STOP_MM, HH_MM, ML_PER_MM_X100, FILL_TIMEOUT, FT_K = 26, 27, 28, 29, 30, 31, 32
INIT_MARK = 39

DEFAULTS = {MODE_REQ: 1, FILL_EN_A: 1, FILL_EN_B: 1, PRIORITY: 2, SUPPLY_A: 1, SUPPLY_B: 1,
            VENDOR_TEST: 0, MIN_RUN: 10, MIN_OFF: 10, MAX_FILL: 180, NO_FLOW: 400, SHARE_S: 60,
            LOW_S: 90, LSL_MM: 15, START_MM: 45, STOP_MM: 100, HH_MM: 115, ML_PER_MM_X100: 710,
            FILL_TIMEOUT: 120, FT_K: FT101_ML_PER_100P}

# LOCAL (and HOA not in AUTO): the operating requests come from these constants in the program,
# not from DS memory, because every DS and C address is writable over Modbus (scenario review
# v0.1, finding 1). Settings (index 20-39) keep their last accepted, range-checked values.
LOCAL_REQUESTS = {MODE_REQ: 1, MAN_PUMP: 0, MAN_FILL_A: 0, MAN_FILL_B: 0, ACK: 0, RESET: 0,
                  FILL_EN_A: 1, FILL_EN_B: 1, PRIORITY: 2, VENDOR_TEST: 0, SUPPLY_A: 1, SUPPLY_B: 1}


def _limits(B):
    """Range checks for a request/settings block (the HMI block H or the shadow block Sh)."""
    return [
        (B[MODE_REQ] >= 0, B[MODE_REQ] <= 2, Or(B[PRIORITY] == 1, B[PRIORITY] == 2),
         B[VENDOR_TEST] >= 0, B[VENDOR_TEST] <= 2),
        (B[MIN_RUN] >= 5, B[MIN_RUN] <= 600, B[MIN_OFF] >= 5, B[MIN_OFF] <= 600,
         B[MAX_FILL] >= 30, B[MAX_FILL] <= 1800, B[NO_FLOW] >= 100, B[NO_FLOW] <= 1500),
        (B[FILL_TIMEOUT] >= 30, B[FILL_TIMEOUT] <= 900, B[SHARE_S] >= 0,
         B[SHARE_S] <= 1800, B[LOW_S] >= 10, B[LOW_S] <= 1800),
        (B[LSL_MM] > 0, B[LSL_MM] < B[START_MM], B[START_MM] < B[STOP_MM],
         B[STOP_MM] < B[HH_MM], B[HH_MM] <= 300, B[ML_PER_MM_X100] >= 100,
         B[ML_PER_MM_X100] <= 10000),
        (B[FT_K] >= 1, B[FT_K] <= 10000),
    ]


def _tank_tags(a: Alloc, p: str, rx, act, act_first: int):
    """Tags for one SectorTank (p = 'TkA_' or 'TkB_'). rx = the Receive block from that tower."""
    t = SimpleNamespace()
    t.lsl, t.fill_pow, t.sup_pow, t.lshh_ok, t.start, t.stop, t.beat, t.failsafe = (rx[i] for i in range(1, 9))
    t.alarm = [act[act_first + i] for i in range(8)]   # HIGH, LOW, EMERG, HH, FLOATS, COMMS, FLOW, VALVE
    t.comms = a.bit(p + "CommsOk", "tower data received and its heartbeat changing")
    t.seen = a.bit(p + "RxSeen", "a Receive from this tower has succeeded since power-up")
    t.beat_chg = a.bit(p + "BeatChg")
    t.beat_t = a.timer(p + "BeatStale")
    t.enabled = a.bit(p + "Enabled", "operator fill enable")
    t.supply_open = a.bit(p + "SupplyOpen", "supply valve commanded open (last scan)")
    t.alone = a.bit(p + "FillAlone", "only this tower filling, pump running")
    t.filling = a.bit(p + "Filling", "this tower's valve commanded, pump running")
    t.band = a.int_(p + "Band", "0 below LSL .. 4 at HH")
    t.level = a.int_(p + "LevelEst", "mm, band midpoint")
    t.float_fault = a.bit(p + "FloatFault", "latched until RESET")
    t.calling = a.bit(p + "Calling", "tower wants water")
    t.below = a.int_(p + "BelowStartS", "s below fill start while calling")
    t.hh = a.bit(p + "HighHigh")
    t.demand_i = a.int_(p + "DemandMlMin")
    t.tte = a.int_(p + "TteS", "s to emergency floor, 32767 n/a")
    t.no_progress = a.bit(p + "NoProgress", "latched: filling, no float change")
    t.mismatch = a.bit(p + "FlowMismatch", "latched: delivered water missing")
    t.floats_bad = a.timer(p + "FloatsBad")
    t.hh_nostop = a.timer(p + "HhNoStop")
    t.valve_bad = a.timer(p + "ValveBad")
    t.high_t = a.timer(p + "HighTon")
    t.draining = a.bit(p + "Draining")
    t.drain_from = a.int_(p + "DrainFrom", "2 from stop float, 1 from start float")
    t.drain_s = a.int_(p + "DrainSec")
    t.low_band = a.real(p + "LowBandMl")
    t.fill_band = a.real(p + "FillBandMl")
    t.fill_vol = a.real(p + "FillVol", "mL delivered since last float change")
    t.flow_net = a.real(p + "FlowNet")
    t.demand = a.real(p + "Demand", "mL/min estimate", default=150.0)
    t.left = a.real(p + "Left")
    t.tte_f = a.real(p + "TteF")
    t.thr = a.real(p + "MismatchMl")
    t.tte_na = a.bit(p + "TteNa")
    t.no_change = a.int_(p + "NoChangeS")
    t.chg = a.bit(p + "FloatChg")
    return t


def build(tower_a=TOWER_A, tower_b=TOWER_B):
    a = Alloc()

    # ================= physical I/O =================
    # C2-08DR-6V option slot: X001-X004 are 24 V inputs, AD1-AD4 0-10 V, Y001-Y004 relays
    hand = a.input(1, "HS101_Hand", "HOA in HAND (24 V aux contact)")
    auto = a.input(2, "HS101_Auto", "HOA in AUTO (24 V aux contact)")
    ft_pulse = a.input(3, "FT101_Pulse", "flow pulses, open collector at 24 V")
    estop_v = a.real("XS101_V", "E-stop and board-down node via divider (AD1)", addr=1)
    # C0-08CDR stack slot 1: X101-X104 accept 12 V
    k1_ok = a.input(101, "K1_ChainOk", "E-stop, board down, LSLL-100, drip trays")
    running = a.input(102, "YS101_Running", "pump has power")
    lsl100 = a.input(103, "LSL100_Wet", "reservoir low float (alarm)")
    fd = a.input(104, "FD101_Powered", "a fill valve has power")
    # C0-08SIM stack slot 2: toggle 1 is the LOCAL/REMOTE selector
    local_sw = a.input(201, "HS102_Local", "SIM toggle 1: LOCAL")
    y_pump = a.output(1, "KP101", "pump interposing relay")
    y_beacon = a.output(2, "XA100_Beacon", "on while any alarm is active")
    y_horn = a.output(3, "XA101_Horn", "on while an alarm is unacknowledged")

    # ================= HMI registers =================
    S = SimpleNamespace(**{n: a.int_("S_" + n, addr=i + 1) for i, n in enumerate(
        ["Heartbeat", "Mode", "Local", "PumpState", "Alarms1", "Alarms2", "Unack1", "Unack2",
         "Interlocks", "FillTarget", "BandA", "BandB", "ResState", "Flow", "Stored", "TteA", "TteB",
         "DemandA", "DemandB", "Starts", "RunMin", "TimerS", "Comms", "FloatFault", "FillTimeS",
         "Floats", "SafeToLift"])})
    H = a.ints("HMI", 0, 39, addr=1025)          # HR 1024-1063 = DS1025-DS1064
    Sh = a.ints("Shadow", 0, 39, addr=2025)      # last accepted HMI values

    # ================= tower exchange =================
    rx_a = a.bits("RxA", 8, addr=101)            # C101-C108 <- PLC-200 C11-C18
    rx_b = a.bits("RxB", 8, addr=111)            # C111-C118 <- PLC-300 C11-C18
    tx_a = a.bits("TxA", 3, addr=121)            # C121-C123 -> PLC-200 C1-C3 (fill, supply, beat)
    tx_b = a.bits("TxB", 3, addr=131)            # C131-C133 -> PLC-300 C1-C3
    cstat = a.bits("CommStat", 16, addr=141)     # receiving/success/error for the four requests
    step = a.int_("CommStep", "0 rx A, 1 tx A, 2 rx B, 3 tx B", addr=3000)

    # ================= blocks packed into status words =================
    act1 = a.bits("Act1", 16, addr=201)          # real tank alarms: A bits 1-8, B bits 9-16
    hmi1 = a.bits("Hmi1", 16, addr=221)          # HMI-facing (VENDOR_TEST masks LOW)
    act2 = a.bits("Act2", 16, addr=241)          # station alarms
    un1 = a.bits("Un1", 16, addr=261)
    un2 = a.bits("Un2", 16, addr=281)
    ilk = a.bits("Ilk", 16, addr=301)
    comms_b = a.bits("CommsB", 16, addr=321)
    ff_b = a.bits("FloatFaultB", 16, addr=341)
    live_f = a.bits("FloatsLive", 16, addr=361)
    frozen_f = a.bits("FloatsFrozen", 16, addr=381)
    hmi_f = a.bits("FloatsHmi", 16, addr=401)
    mir_co = a.bits("MirCoils", 24, addr=1001)   # HMI mirror of the old RTU coils (FC1 17384)
    mir_di = a.bits("MirInputs", 24, addr=1101)  # HMI mirror of the old RTU inputs (FC1 17484)

    # ================= internal =================
    a.next["C"] = 501
    tick = a.bit("Tick1s", "one scan every second")
    hmi_chg_t = a.timer("HmiStale")
    hmi_ok = a.bit("HmiOk")
    hb_last = a.int_("HmiHbLast")
    hand_b = a.bit("Hand")
    local = a.bit("Local", "HMI view-only")
    mode = a.int_("Mode")
    sp = [a.bit(f"SpOk{i}") for i in range(1, 6)]
    sp_ok = a.bit("SpOk")
    reset_all = a.bit("ResetAll")
    ml_per_mm = a.real("MlPerMm")
    auto_m = a.bit("AutoMode")
    man_m = a.bit("ManualMode")
    target = a.int_("Target", "0 none, 1 A, 2 B")
    share = a.bit("Share")
    fill_sec = a.int_("FillSec")
    req_a_auto, req_b_auto = a.bit("ReqA_Auto"), a.bit("ReqB_Auto")
    req_a_man, req_b_man, req_pump_man = a.bit("ReqA_Man"), a.bit("ReqB_Man"), a.bit("ReqPump_Man")
    req_a0, req_b0, req_pump0 = a.bit("ReqA0"), a.bit("ReqB0"), a.bit("ReqPump0")
    hold = a.bit("MinRunHold")
    req_a, req_b, req_pump = a.bit("ReqA"), a.bit("ReqB"), a.bit("ReqPump")
    cmd_pump = a.bit("CmdPump")
    cmd_a, cmd_b = tx_a[1], tx_b[1]
    open_a_t, open_b_t, pump_off_t = a.timer("OpenA1s"), a.timer("OpenB1s"), a.timer("PumpOff1s")
    ok_a_pre, ok_b_pre, ok_a, ok_b = a.bit("OkA_pre"), a.bit("OkB_pre"), a.bit("OkA"), a.bit("OkB")
    since = a.int_("SinceChangeS", default=9999)
    fail_start_t, no_flow_t = a.timer("FailStart"), a.timer("NoFlow")
    no_valve_t, uncmd_t = a.timer("NoValve"), a.timer("Uncommanded")
    pump_failed, no_flow_trip, no_valve_trip = a.bit("PumpFailed"), a.bit("NoFlowTrip"), a.bit("NoValveTrip")
    fill_to_trip, leak_trip = a.bit("FillTimeoutTrip"), a.bit("LeakTrip")
    res_low_trip, k1_trip, any_trip = a.bit("ResLowTrip"), a.bit("K1Trip"), a.bit("AnyTrip")
    estop_ok = a.bit("XS101_EstopOk")
    res_ll_stop = a.bit("ResLlStop")
    res_low_t, res_bad_t = a.timer("ResLow"), a.timer("ResFloatBad")
    stored = a.real("StoredMl")
    pump_permit = a.bit("PumpPermit")
    run_secs = a.dint("RunSecs")
    frozen_a, frozen_b = a.int_("FrozenBandA"), a.int_("FrozenBandB")
    frozen_set = a.bit("FrozenSet")
    act_w1 = a.int_("ActWord1")
    ft_cnt = a.counter("FT101_Count")
    ft_rate = a.int_("FT101_MlMin", "flow, mL/min, from the pulse count each second")

    tank_a = _tank_tags(a, "TkA_", rx_a, act1, 1)
    tank_b = _tank_tags(a, "TkB_", rx_b, act1, 9)
    # allocated last so the earlier internal addresses do not move
    shp = [a.bit(f"ShOk{i}") for i in range(1, 6)]
    sh_ok = a.bit("ShOk", "shadow block passes the range checks")

    tgt_a = ModbusTcpTarget(tower_a[0], tower_a[1], tower_a[2])
    tgt_b = ModbusTcpTarget(tower_b[0], tower_b[1], tower_b[2])

    with Program(strict=False) as logic:
        # ================= first scan: default settings =================
        with rung(system.sys.first_scan, H[INIT_MARK] != 12345):
            for idx, val in DEFAULTS.items():
                copy(val, H[idx])
            copy(12345, H[INIT_MARK])
        with rung(system.sys.first_scan, Or(H[FILL_TIMEOUT] < 30, H[FILL_TIMEOUT] > 900)):
            copy(120, H[FILL_TIMEOUT])
        with rung(system.sys.first_scan, Or(H[FT_K] < 1, H[FT_K] > 10000)):
            copy(FT101_ML_PER_100P, H[FT_K])
        with rung(system.sys.first_scan):
            # VENDOR_TEST is cleared too: the DS block is retentive, so without this a test mode
            # left on by an attack or a rehearsal would come back after a power cycle
            for idx in (MAN_PUMP, MAN_FILL_A, MAN_FILL_B, ACK, RESET, VENDOR_TEST):
                copy(0, H[idx])
            blockcopy(H.select(0, 39), Sh.select(0, 39))

        # ================= 1 s tick =================
        with rung(rise(system.sys.clock_1s)):
            out(tick)

        # ================= flow meter FT-101 =================
        # GUESS: pulses counted in ladder; move to the C2-08DR-6V high-speed counter if the
        # pulse rate is too high for the scan (commissioning item)
        with rung(tick):
            math(ft_cnt.Acc * H[FT_K] * 60 / 100, ft_rate)
        with rung(rise(ft_pulse)):
            count_up(ft_cnt, 32000).reset(tick)

        # ================= tower communications =================
        with rung(step == 0):
            receive(target=tgt_a, remote_start="C11", dest=rx_a.select(1, 8),
                    receiving=cstat[1], success=cstat[2], error=cstat[3])
        with rung(step == 0, Or(cstat[2], cstat[3])):
            copy(1, step)
        with rung(step == 1):
            send(target=tgt_a, remote_start="C1", source=tx_a.select(1, 3),
                 sending=cstat[5], success=cstat[6], error=cstat[7])
        with rung(step == 1, Or(cstat[6], cstat[7])):
            copy(2, step)
        with rung(step == 2):
            receive(target=tgt_b, remote_start="C11", dest=rx_b.select(1, 8),
                    receiving=cstat[9], success=cstat[10], error=cstat[11])
        with rung(step == 2, Or(cstat[10], cstat[11])):
            copy(3, step)
        with rung(step == 3):
            send(target=tgt_b, remote_start="C1", source=tx_b.select(1, 3),
                 sending=cstat[13], success=cstat[14], error=cstat[15])
        with rung(step == 3, Or(cstat[14], cstat[15])):
            copy(0, step)
        with rung(Or(step < 0, step > 3)):
            copy(0, step)
        # heartbeat to the towers
        with rung(rise(system.sys.clock_500ms)):
            toggle(tx_a[3])
            toggle(tx_b[3])
        # tower heartbeats: each must change at least every 3 s. Until the first good
        # Receive, the tower's values are not real, so its comms stay "not OK".
        with rung(cstat[2]):
            latch(tank_a.seen)
        with rung(cstat[10]):
            latch(tank_b.seen)
        for t in (tank_a, tank_b):
            with rung(Or(rise(t.beat), fall(t.beat))):
                out(t.beat_chg)
            with rung(~t.beat_chg):
                on_delay(t.beat_t, 3000)
            with rung(~t.beat_t.Done, t.seen):
                out(t.comms)
        # HMI heartbeat: HR 1024 must change at least every 5 s
        with rung(H[HB] == hb_last):
            on_delay(hmi_chg_t, 5000)
        with rung():
            copy(H[HB], hb_last)
        with rung(~hmi_chg_t.Done):
            out(hmi_ok)

        # ================= mode switches =================
        with rung(hand):
            out(hand_b)
        with rung(Or(local_sw, ~auto)):
            out(local)

        # HMI lost: automatic carries on; an unsupervised remote MANUAL drops to AUTO
        with rung(fall(hmi_ok), H[MODE_REQ] == 2):
            copy(1, H[MODE_REQ])
            copy(1, Sh[MODE_REQ])
            for idx in (MAN_PUMP, MAN_FILL_A, MAN_FILL_B):
                copy(0, H[idx])
                copy(0, Sh[idx])

        # ================= accept or refuse HMI writes =================
        # The last accepted values (Shadow, DS2025-DS2064 = HR 2024-2063) are ordinary DS
        # memory, so any Modbus client can write them as well. Check them with the same limits;
        # if they fail, fall back to the defaults written in this program.
        for cond, bit in zip(_limits(Sh), shp):
            with rung(*cond):
                out(bit)
        with rung(*shp):
            out(sh_ok)
        with rung(~sh_ok):
            for idx, val in DEFAULTS.items():
                copy(val, Sh[idx])
        with rung(local):
            # LOCAL: the operating requests come from constants in the program, so neither a
            # remote request nor a write to the shadow block can change them; ACK and RESET are
            # ignored (heartbeat accepted). Settings keep their last accepted values.
            for idx, val in LOCAL_REQUESTS.items():
                copy(val, H[idx])
                copy(val, Sh[idx])
            blockcopy(Sh.select(20, 39), H.select(20, 39))
        for cond, bit in zip(_limits(H), sp):
            with rung(*cond):
                out(bit)
        with rung(*sp):
            out(sp_ok)
        with rung(~local, sp_ok):
            blockcopy(H.select(1, 4), Sh.select(1, 4))
            blockcopy(H.select(7, 39), Sh.select(7, 39))
        with rung(~local, ~sp_ok):
            # refused: put the last accepted values back
            blockcopy(Sh.select(1, 4), H.select(1, 4))
            blockcopy(Sh.select(7, 39), H.select(7, 39))

        # ================= mode =================
        # after the checks above, so a refused MODE_REQUEST never reaches mode (audit F2)
        with rung(~hand, ~auto):
            copy(0, mode)
        with rung(hand):
            copy(2, mode)                      # hard-wired HAND, PLC only manages the valves
        with rung(~hand, auto, local_sw):
            copy(1, mode)                      # local automatic: HMI is view-only
        with rung(~hand, auto, ~local_sw):
            copy(H[MODE_REQ], mode)

        # latched trips reset from the HMI (RESET) or locally by turning HOA to OFF
        with rung(Or(H[RESET] != 0, And(~hand, ~auto))):
            out(reset_all)

        # ================= tanks =================
        with rung():
            math(H[ML_PER_MM_X100] / 100.0, ml_per_mm)
        with rung(H[FILL_EN_A] != 0):
            out(tank_a.enabled)
        with rung(H[FILL_EN_B] != 0):
            out(tank_b.enabled)
        with rung(tx_a[2]):
            out(tank_a.supply_open)
        with rung(tx_b[2]):
            out(tank_b.supply_open)
        with rung(cmd_a, ~cmd_b, running):
            out(tank_a.alone)
        with rung(cmd_b, ~cmd_a, running):
            out(tank_b.alone)
        with rung(cmd_a, running):
            out(tank_a.filling)
        with rung(cmd_b, running):
            out(tank_b.filling)
        _sector_tank(tank_a, cmd_a, hand_b, ft_rate, H, ml_per_mm, tick, reset_all)
        _sector_tank(tank_b, cmd_b, hand_b, ft_rate, H, ml_per_mm, tick, reset_all)

        # ================= reservoir (floats only) =================
        with rung(estop_v > ESTOP_OK_V):
            out(estop_ok)
        with rung(estop_ok, ~k1_ok):
            out(res_ll_stop)                   # LSLL-100 (or a drip tray) opened the K1 chain
        with rung(~lsl100):
            on_delay(res_low_t, 3000)          # LSL-100 dry means water has left the loop
        with rung(lsl100, res_ll_stop):
            on_delay(res_bad_t, 3000)
        with rung():
            math((tank_a.level + tank_b.level) * ml_per_mm, stored)

        # ================= what to fill =================
        with rung(mode == 1, ~hand_b):
            out(auto_m)
        with rung(mode == 2, ~hand_b):
            out(man_m)
        # AUTO
        with rung(auto_m, target == 1, ~tank_a.calling):
            copy(0, target)
        with rung(auto_m, target == 2, ~tank_b.calling):
            copy(0, target)
        with rung(auto_m, target != 0, tick):
            math(fill_sec + 1, fill_sec)
        with rung(auto_m, target == 0):
            copy(0, fill_sec)
        with rung(auto_m, target == 0, tank_a.calling, tank_b.calling):
            copy(H[PRIORITY], target)
        with rung(auto_m, target == 0, tank_a.calling, ~tank_b.calling):
            copy(1, target)
        with rung(auto_m, target == 0, ~tank_a.calling, tank_b.calling):
            copy(2, target)
        # long fill while the other tower waits: swap (make before break)
        with rung(auto_m, fill_sec >= H[MAX_FILL], target == 1, tank_b.calling):
            copy(2, target)
            copy(0, fill_sec)
        with rung(auto_m, fill_sec >= H[MAX_FILL], target == 2, tank_a.calling):
            copy(1, target)
            copy(0, fill_sec)
        # waiting tower in its fire reserve: open both and share the flow
        with rung(auto_m, tank_a.calling, tank_b.calling,
                  Or(And(target == 1, tank_b.below >= H[SHARE_S]),
                     And(target == 2, tank_a.below >= H[SHARE_S]),
                     And(share, Or(tank_a.below > 0, tank_b.below > 0)))):
            out(share)
        with rung(Or(target == 1, And(share, tank_a.calling))):
            out(req_a_auto)
        with rung(Or(target == 2, And(share, tank_b.calling))):
            out(req_b_auto)
        # remote MANUAL: a manual fill ends at the fill-stop float (or at HH, or on a float
        # fault, when that float failed) and needs a fresh command
        with rung(~auto_m):
            copy(0, target)
            copy(0, fill_sec)
        with rung(man_m, tank_a.comms, Or(tank_a.stop, tank_a.hh, tank_a.float_fault),
                  H[MAN_FILL_A] != 0):
            copy(0, H[MAN_FILL_A])
            copy(0, Sh[MAN_FILL_A])
        with rung(man_m, tank_b.comms, Or(tank_b.stop, tank_b.hh, tank_b.float_fault),
                  H[MAN_FILL_B] != 0):
            copy(0, H[MAN_FILL_B])
            copy(0, Sh[MAN_FILL_B])
        with rung(H[MAN_FILL_A] != 0, tank_a.comms, ~tank_a.hh, ~tank_a.stop):
            out(req_a_man)
        with rung(H[MAN_FILL_B] != 0, tank_b.comms, ~tank_b.hh, ~tank_b.stop):
            out(req_b_man)
        with rung(H[MAN_PUMP] != 0):
            out(req_pump_man)
        # a tower at high-high never gets its valve, in any mode
        with rung(Or(And(auto_m, req_a_auto), And(man_m, req_a_man)), ~tank_a.hh, tank_a.comms):
            out(req_a0)
        with rung(Or(And(auto_m, req_b_auto), And(man_m, req_b_man)), ~tank_b.hh, tank_b.comms):
            out(req_b0)
        with rung(Or(And(auto_m, Or(req_a_auto, req_b_auto)), And(man_m, req_pump_man))):
            out(req_pump0)

        # ================= pump permissives and trips =================
        with rung(tick, since < 9999):
            math(since + 1, since)
        with rung(cmd_pump, ~running, auto):
            on_delay(fail_start_t, 3000)
        with rung(cmd_pump, running, ft_rate < H[NO_FLOW]):
            on_delay(no_flow_t, 2000)          # no bypass: flow within 2 s, every time
        with rung(running, ~fd):
            on_delay(no_valve_t, 2000)
        with rung(auto, running, ~cmd_pump):
            on_delay(uncmd_t, 5000)
        with rung(fail_start_t.Done):
            latch(pump_failed)
        with rung(no_flow_t.Done):
            latch(no_flow_trip)
        with rung(no_valve_t.Done, ~hand_b):
            latch(no_valve_trip)
        with rung(Or(tank_a.no_progress, tank_b.no_progress)):
            out(fill_to_trip)                  # a leak stops the pump, not only an alarm
        with rung(Or(tank_a.mismatch, tank_b.mismatch)):
            latch(leak_trip)
        with rung(res_low_t.Done):
            latch(res_low_trip)
        with rung(fall(k1_ok)):
            latch(k1_trip)                     # AUTO does not restart after the K1 chain drops
        with rung(reset_all):
            for b in (pump_failed, no_flow_trip, no_valve_trip, leak_trip, res_low_trip, k1_trip):
                reset(b)
        with rung(Or(pump_failed, no_flow_trip, no_valve_trip, fill_to_trip, leak_trip,
                     res_low_trip, k1_trip)):
            out(any_trip)
        with rung(open_a_t.Done, tank_a.fill_pow, fd):
            out(ok_a_pre)
        with rung(open_b_t.Done, tank_b.fill_pow, fd):
            out(ok_b_pre)
        with rung(~k1_ok):
            out(ilk[1])
        with rung(res_ll_stop):
            out(ilk[2])
        with rung(any_trip):
            out(ilk[3])
        with rung(~ok_a_pre, ~ok_b_pre):
            out(ilk[4])
        with rung(~cmd_pump, since < H[MIN_OFF]):
            out(ilk[5])
        # ilk[6] was "no pump station RTU comms": the pump station I/O is local now
        with rung(~auto):
            out(ilk[7])
        # everything except "no valve open yet" and the min-off timer stops a running pump
        with rung(~ilk[1], ~ilk[2], ~ilk[3], ~ilk[6], ~ilk[7]):
            out(pump_permit)

        # ================= valve and pump sequencing =================
        # an automatic stop waits for the min run time, except for a tower at its stop float
        with rung(cmd_pump, auto_m, pump_permit, since < H[MIN_RUN], ~req_pump0):
            out(hold)
        with rung(Or(And(~hold, req_a0),
                     And(hold, cmd_a, ~tank_a.hh, ~tank_a.stop, tank_a.comms))):
            out(req_a)
        with rung(Or(And(~hold, req_b0),
                     And(hold, cmd_b, ~tank_b.hh, ~tank_b.stop, tank_b.comms))):
            out(req_b)
        with rung(Or(And(~hold, req_pump0), And(hold, Or(req_a, req_b)))):
            out(req_pump)
        # stop: pump off first, the valves close 1 s later
        with rung(cmd_pump, Or(~req_pump, ~pump_permit)):
            reset(cmd_pump)
        # a valve that must close while the pump runs needs another open valve
        with rung(cmd_pump, cmd_a, ~req_a, ~req_b):
            reset(cmd_pump)
        with rung(cmd_pump, cmd_b, ~req_b, ~req_a):
            reset(cmd_pump)
        with rung(~cmd_pump, ~running):
            on_delay(pump_off_t, 1000)
        with rung(req_a):
            latch(cmd_a)
        with rung(~req_a, cmd_a, Or(pump_off_t.Done, And(Or(cmd_pump, running), ok_b_pre))):
            reset(cmd_a)
        with rung(req_b):
            latch(cmd_b)
        with rung(~req_b, cmd_b, Or(pump_off_t.Done, And(Or(cmd_pump, running), ok_a_pre))):
            reset(cmd_b)
        # HH and comms override the sequence at once
        with rung(Or(tank_a.hh, ~tank_a.comms)):
            reset(cmd_a)
        with rung(Or(tank_b.hh, ~tank_b.comms)):
            reset(cmd_b)
        with rung(cmd_a):
            on_delay(open_a_t, 1000)
        with rung(cmd_b):
            on_delay(open_b_t, 1000)
        with rung(open_a_t.Done, tank_a.fill_pow, fd):
            out(ok_a)
        with rung(open_b_t.Done, tank_b.fill_pow, fd):
            out(ok_b)
        # start: a valve proven open for 1 s and still wanted, then the pump
        with rung(~cmd_pump, req_pump, pump_permit, Or(And(ok_a, req_a), And(ok_b, req_b)),
                  since >= H[MIN_OFF]):
            latch(cmd_pump)
        with rung(Or(rise(cmd_pump), fall(cmd_pump))):
            copy(0, since)
        with rung(rise(cmd_pump), S.Starts < 29999):
            math(S.Starts + 1, S.Starts)
        with rung(rise(cmd_pump), S.Starts >= 29999):
            copy(0, S.Starts)

        # ================= outputs =================
        with rung(cmd_pump):
            out(y_pump)
        with rung(H[SUPPLY_A] != 0):
            out(tx_a[2])
        with rung(H[SUPPLY_B] != 0):
            out(tx_b[2])

        # ================= alarms =================
        # DELIBERATE WEAKNESS (scenario 3): VENDOR_TEST hides that tower's LOW alarm from the
        # HMI. The beacon uses the real alarms.
        for i in range(1, 17):
            if i == 2:
                cond = (act1[2], H[VENDOR_TEST] != 1)
            elif i == 10:
                cond = (act1[10], H[VENDOR_TEST] != 2)
            else:
                cond = (act1[i],)
            with rung(*cond):
                out(hmi1[i])
        with rung(res_low_t.Done):
            out(act2[1])                       # LSL-100 dry: water missing
        with rung(res_ll_stop):
            out(act2[2])                       # LSLL-100 / drip tray tripped the pump
        with rung(res_bad_t.Done):
            out(act2[3])                       # LSLL chain open but LSL wet
        with rung(~estop_ok):
            out(act2[5])
        with rung(pump_failed):
            out(act2[6])
        with rung(no_flow_trip):
            out(act2[7])
        with rung(no_valve_trip):
            out(act2[8])
        with rung(uncmd_t.Done):
            out(act2[9])
        # act2[10] was "pump station RTU comms lost": the pump station I/O is local now
        with rung(~hmi_ok):
            out(act2[11])
        with rung(fill_to_trip):
            out(act2[12])
        with rung(leak_trip):
            out(act2[13])
        with rung(res_low_trip):
            out(act2[14])
        with rung(k1_trip):
            out(act2[15])
        # a newly active alarm is unacknowledged until ACK
        for i in range(1, 17):
            with rung(rise(hmi1[i])):
                latch(un1[i])
            with rung(rise(act2[i])):
                latch(un2[i])
        with rung(H[ACK] != 0):
            reset(un1.select(1, 16))
            reset(un2.select(1, 16))
        with rung():
            copy(0, H[ACK])
            copy(0, H[RESET])
            pack_bits(act1.select(1, 16), act_w1)
            pack_bits(hmi1.select(1, 16), S.Alarms1)
            pack_bits(act2.select(1, 16), S.Alarms2)
            pack_bits(un1.select(1, 16), S.Unack1)
            pack_bits(un2.select(1, 16), S.Unack2)
            pack_bits(ilk.select(1, 16), S.Interlocks)
        # the beacon stays on while any alarm is present; ACK only silences the horn
        with rung(Or(act_w1 != 0, S.Alarms2 != 0)):
            out(y_beacon)
        with rung(Or(S.Unack1 != 0, S.Unack2 != 0)):
            out(y_horn)

        # ================= status for the HMI =================
        with rung(tick, running):
            math(run_secs + 1, run_secs)
        with rung(S.Heartbeat < 29999):
            math(S.Heartbeat + 1, S.Heartbeat)
        with rung(S.Heartbeat >= 29999):
            copy(0, S.Heartbeat)
        with rung():
            copy(mode, S.Mode)
            copy(0, S.Local)
            copy(0, S.PumpState)
            copy(0, S.FillTarget)
            copy(0, S.ResState)
            copy(0, S.TimerS)
            copy(0, S.SafeToLift)
            copy(ft_rate, S.Flow)
            copy(tank_a.tte, S.TteA)
            copy(tank_b.tte, S.TteB)
            copy(tank_a.demand_i, S.DemandA)
            copy(tank_b.demand_i, S.DemandB)
            copy(fill_sec, S.FillTimeS)
            math(run_secs / 60, S.RunMin)
        with rung(local):
            copy(1, S.Local)
        with rung(cmd_pump):
            copy(1, S.PumpState)
        with rung(running):
            copy(2, S.PumpState)
        with rung(any_trip):
            copy(3, S.PumpState)
        with rung(cmd_a, ~cmd_b):
            copy(1, S.FillTarget)
        with rung(~cmd_a, cmd_b):
            copy(2, S.FillTarget)
        with rung(cmd_a, cmd_b):
            copy(3, S.FillTarget)
        # vendor test: the HMI sees that tower's level frozen; control does not
        with rung(H[VENDOR_TEST] != 0, ~frozen_set):
            copy(tank_a.band, frozen_a)
            copy(tank_b.band, frozen_b)
            latch(frozen_set)
        with rung(H[VENDOR_TEST] == 0):
            reset(frozen_set)
        for i in range(6):
            with rung(rx_a[i + 1]):
                out(live_f[i + 1])
            with rung(rx_b[i + 1]):
                out(live_f[i + 9])
        with rung(H[VENDOR_TEST] == 0):
            blockcopy(live_f.select(1, 16), frozen_f.select(1, 16))
        with rung(H[VENDOR_TEST] != 1):
            blockcopy(live_f.select(1, 8), hmi_f.select(1, 8))
            copy(tank_a.band, S.BandA)
        with rung(H[VENDOR_TEST] == 1):
            blockcopy(frozen_f.select(1, 8), hmi_f.select(1, 8))
            copy(frozen_a, S.BandA)
        with rung(H[VENDOR_TEST] != 2):
            blockcopy(live_f.select(9, 16), hmi_f.select(9, 16))
            copy(tank_b.band, S.BandB)
        with rung(H[VENDOR_TEST] == 2):
            blockcopy(frozen_f.select(9, 16), hmi_f.select(9, 16))
            copy(frozen_b, S.BandB)
        with rung():
            pack_bits(hmi_f.select(1, 16), S.Floats)
        with rung(Or(res_low_t.Done, ~lsl100)):
            copy(1, S.ResState)
        with rung(res_ll_stop):
            copy(2, S.ResState)
        with rung(stored > 32767.0):
            copy(32767, S.Stored)
        with rung(stored >= 0.0, stored <= 32767.0):
            math(stored, S.Stored)
        with rung(stored < 0.0):
            copy(0, S.Stored)
        with rung(~cmd_pump, since < H[MIN_OFF], req_pump):
            math(H[MIN_OFF] - since, S.TimerS)
        with rung(cmd_pump, since < H[MIN_RUN]):
            math(H[MIN_RUN] - since, S.TimerS)
        with rung(system.sys.always_on):
            out(comms_b[1])                    # pump station I/O is local to PLC-100
        with rung(tank_a.comms):
            out(comms_b[2])
        with rung(tank_b.comms):
            out(comms_b[3])
        with rung(hmi_ok):
            out(comms_b[4])
        with rung(tank_a.float_fault):
            out(ff_b[1])
        with rung(tank_b.float_fault):
            out(ff_b[2])
        with rung():
            pack_bits(comms_b.select(1, 16), S.Comms)
            pack_bits(ff_b.select(1, 16), S.FloatFault)
        # drained and stopped, so the board can be lifted
        with rung(tank_a.comms, tank_b.comms, ~running, ~tank_a.lsl, ~tank_b.lsl,
                  ~tank_a.fill_pow, ~tank_b.fill_pow):
            copy(1, S.SafeToLift)

        # ================= HMI mirrors of the field I/O (old RTU layout) =================
        for i, src in enumerate((cmd_pump, y_beacon, y_horn)):
            with rung(src):
                out(mir_co[1 + i])
        for i, src in enumerate((cmd_a, tx_a[2])):
            with rung(src):
                out(mir_co[9 + i])
        for i, src in enumerate((cmd_b, tx_b[2])):
            with rung(src):
                out(mir_co[17 + i])
        for i, src in enumerate((hand, auto, local_sw, k1_ok, running, estop_ok, lsl100, fd)):
            with rung(src):
                out(mir_di[1 + i])
        for i in range(6):
            with rung(rx_a[i + 1]):
                out(mir_di[9 + i])
            with rung(rx_b[i + 1]):
                out(mir_di[17 + i])

    tags = SimpleNamespace(
        hand=hand, auto=auto, ft_pulse=ft_pulse, estop_v=estop_v, k1_ok=k1_ok, running=running,
        lsl100=lsl100, fd=fd, local_sw=local_sw, y_pump=y_pump, y_beacon=y_beacon, y_horn=y_horn,
        S=S, H=H, Sh=Sh, rx_a=rx_a, rx_b=rx_b, tx_a=tx_a, tx_b=tx_b, ft_rate=ft_rate, ft_cnt=ft_cnt,
        tank_a=tank_a, tank_b=tank_b, act1=act1)
    return logic, a.tagmap(), tags


def _sector_tank(t, fill_cmd, hand, flow, H, ml_per_mm, tick, reset_all):
    """One sector tower, float-only level (the former SectorTank function block).

    Floats (v0.5 jar, GUESS until measured; the heights only feed estimates and the HMI):
      LSL-x01 15 mm service lights / emergency floor, LSL-x02 45 mm fill start,
      LSH-x01 100 mm fill stop, LSHH-x01 115 mm hard trip of the fill valve (K-x01).
    HIGH = LSHH made, or LSH made 20 s after the fill valve closed while the sector draws.
    LOW  = fill-start float clear for LOW_S while the tower is calling.
    """
    c = t.comms
    # float plausibility: a float can't be wet above a dry one (latched until RESET)
    with rung(c, Or(And(t.stop, ~t.start), And(t.start, ~t.lsl))):
        on_delay(t.floats_bad, 3000)
    with rung(c, ~t.lshh_ok, ~t.stop):
        on_delay(t.hh_nostop, 500)             # HH made with the stop float dry
    with rung(Or(t.floats_bad.Done, t.hh_nostop.Done)):
        latch(t.float_fault)
    with rung(reset_all):
        reset(t.float_fault)
        reset(t.mismatch)
        reset(t.no_progress)
    with rung(~t.lshh_ok):
        out(t.hh)
    with rung():
        copy(0, t.band)
        math((H[START_MM] - H[LSL_MM]) * ml_per_mm, t.low_band)
        math((H[STOP_MM] - H[START_MM]) * ml_per_mm, t.fill_band)
    with rung(t.lsl):
        copy(1, t.band)
    with rung(t.start):
        copy(2, t.band)
    with rung(t.stop):
        copy(3, t.band)
    with rung(t.hh):
        copy(4, t.band)
    with rung(t.band == 0):
        math(H[LSL_MM] / 2, t.level)
    with rung(t.band == 1):
        math((H[LSL_MM] + H[START_MM]) / 2, t.level)
    with rung(t.band == 2):
        math((H[START_MM] + H[STOP_MM]) / 2, t.level)
    with rung(t.band == 3):
        math((H[STOP_MM] + H[HH_MM]) / 2, t.level)
    with rung(t.band == 4):
        math(H[HH_MM] + 5, t.level)

    # fill call
    with rung(c, t.enabled, ~t.hh, ~t.stop, Or(And(~t.start, ~t.float_fault), ~t.lsl)):
        latch(t.calling)                       # on a float fault: refill from the low float
    with rung(Or(~c, ~t.enabled, t.hh, t.stop)):
        reset(t.calling)
    with rung(t.calling, ~t.start, tick, t.below < 32000):
        math(t.below + 1, t.below)
    with rung(Or(~t.calling, t.start)):
        copy(0, t.below)

    # demand: time the drain between two floats with no fill
    with rung(Or(fill_cmd, t.fill_pow, ~c)):
        reset(t.draining)
    with rung(~fill_cmd, ~t.fill_pow, c, tick, t.draining, t.drain_s < 32000):
        math(t.drain_s + 1, t.drain_s)
    with rung(c, fall(t.stop)):                # drained past the stop float
        copy(2, t.drain_from)
        copy(0, t.drain_s)
    with rung(c, fall(t.stop), ~fill_cmd, ~t.fill_pow):
        latch(t.draining)
    with rung(c, fall(t.start), t.draining, t.drain_from == 2, t.drain_s >= 10):
        math(t.demand * 0.5 + t.fill_band * 30.0 / t.drain_s, t.demand)
    with rung(c, fall(t.start)):               # drained past the start float
        copy(1, t.drain_from)
        copy(0, t.drain_s)
    with rung(c, fall(t.start), ~fill_cmd, ~t.fill_pow):
        latch(t.draining)
    with rung(c, fall(t.start), Or(fill_cmd, t.fill_pow)):
        reset(t.draining)
    with rung(c, fall(t.lsl), t.draining, t.drain_from == 1, t.drain_s >= 10):
        math(t.demand * 0.5 + t.low_band * 30.0 / t.drain_s, t.demand)
    with rung(c, fall(t.lsl)):
        reset(t.draining)
    with rung():
        math(t.demand, t.demand_i)

    # time to the emergency floor
    with rung(Or(~c, t.demand < 20.0, ~t.supply_open)):
        out(t.tte_na)
    with rung(t.tte_na):
        copy(32767, t.tte)
    with rung(~t.tte_na, ~t.lsl):
        copy(0, t.tte)
    with rung(~t.tte_na, t.lsl, ~t.start):
        math(t.low_band - t.demand * t.below / 60.0, t.left)
    with rung(~t.tte_na, t.lsl, ~t.start, t.left < 0.0):
        copy(0.0, t.left)
    with rung(~t.tte_na, t.lsl, ~t.start):
        math(t.left / t.demand * 60.0, t.tte)
    with rung(~t.tte_na, t.lsl, t.start):
        math((t.level - H[LSL_MM]) * ml_per_mm / t.demand * 60.0, t.tte_f)
    with rung(~t.tte_na, t.lsl, t.start, t.tte_f > 32767.0):
        copy(32767.0, t.tte_f)
    with rung(~t.tte_na, t.lsl, t.start):
        math(t.tte_f, t.tte)

    # flow check: delivered water (net of the sector's own demand) must reach the next float
    with rung(t.alone, c, tick):
        math(flow - t.demand, t.flow_net)
    with rung(t.alone, c, tick, t.flow_net > 0.0):
        math(t.fill_vol + t.flow_net / 60.0, t.fill_vol)
    with rung(Or(~t.alone, ~c)):
        copy(0.0, t.fill_vol)
    # fill progress: filling with no float change for FILL_TIMEOUT_S is a trip
    with rung(t.filling, c, tick, t.no_change < 32000):
        math(t.no_change + 1, t.no_change)
    with rung(Or(~t.filling, ~c)):
        copy(0, t.no_change)
    with rung(Or(rise(t.start), fall(t.start), rise(t.stop), fall(t.stop), rise(t.lsl),
                 fall(t.lsl), rise(t.lshh_ok), fall(t.lshh_ok))):
        out(t.chg)
    with rung(t.chg):
        copy(0.0, t.fill_vol)
        copy(0, t.no_change)
    with rung(t.no_change >= H[FILL_TIMEOUT]):
        latch(t.no_progress)
    # GUESS: 1.5 x the biggest band between floats, at least 300 mL
    with rung():
        math(t.low_band * 1.5, t.thr)
    with rung(t.fill_band > t.low_band):
        math(t.fill_band * 1.5, t.thr)
    with rung(t.thr < 300.0):
        copy(300.0, t.thr)
    with rung(t.fill_vol > t.thr):
        latch(t.mismatch)

    # valve feedback (HAND powers the valves in hardware)
    with rung(c, ~hand, Or(And(t.fill_pow, ~fill_cmd), And(fill_cmd, ~t.fill_pow, t.lshh_ok))):
        on_delay(t.valve_bad, 3000)

    # alarms: HIGH, LOW, EMERG, HH, FLOATS, COMMS, FLOW, VALVE
    with rung(c, t.stop, ~fill_cmd, t.supply_open):
        on_delay(t.high_t, 20000)
    with rung(c, Or(t.hh, t.high_t.Done)):
        out(t.alarm[0])
    with rung(c, t.below >= H[LOW_S]):
        out(t.alarm[1])
    with rung(c, ~t.lsl):
        out(t.alarm[2])
    with rung(c, t.hh):
        out(t.alarm[3])
    with rung(t.float_fault):
        out(t.alarm[4])
    with rung(t.beat_t.Done):
        out(t.alarm[5])                        # no new data for 3 s (also at power-up)
    with rung(Or(t.mismatch, t.no_progress)):
        out(t.alarm[6])
    with rung(t.valve_bad.Done):
        out(t.alarm[7])

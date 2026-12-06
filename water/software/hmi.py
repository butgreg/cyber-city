"""Operator screen (HMI) for the three-tank water system.

A separate program from the PLC. It talks only to PLC-100 (the CLICK PLUS, or clickplc.py on one PC)
over Modbus TCP and serves a web page to the operator's browser. Closing it does not
stop the plant: the PLC raises "HMI communications lost" and automatic carries on.

A CLICK cannot refuse a Modbus write to a DS register, so the PLC puts a refused request back
(station in LOCAL, or a setpoint out of range). The HMI reads the value back and
reports "not accepted".

Run:  python hmi.py     then open http://127.0.0.1:8080
"""

from __future__ import annotations

import argparse
import json
import logging
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from pymodbus.client import ModbusTcpClient

from tags import (BANDS, COIL_MIRROR, INPUT_MIRROR, INTERLOCKS, MW_BASE, N_CMD, N_STATUS, PLC_PORT,
                  RES_STATES, STATION_ALARMS, TANK_ALARMS, Cmd, Mode, R100CO, R100DI, Status, TankCO,
                  TankDI)

log = logging.getLogger("hmi")
STATIC = Path(__file__).with_name("hmi_static")
TREND_S = 900
POLL_S = 0.5
PUMP_STATES = ["STOPPED", "STARTING", "RUNNING", "TRIPPED"]
SETPOINTS = {"min_run": Cmd.MIN_RUN_S, "min_off": Cmd.MIN_OFF_S, "max_fill": Cmd.MAX_FILL_S,
             "no_flow": Cmd.NO_FLOW, "share_s": Cmd.SHARE_S, "low_s": Cmd.LOW_S,
             "lsl_mm": Cmd.LSL_MM, "start_mm": Cmd.START_MM, "stop_mm": Cmd.STOP_MM, "hh_mm": Cmd.HH_MM,
             "ml_per_mm_x100": Cmd.ML_PER_MM_X100, "fill_timeout": Cmd.FILL_TIMEOUT_S}


def s16(v: int) -> int:
    return v - 65536 if v > 32767 else v


class Station:
    def __init__(self, host: str, port: int):
        self.client = ModbusTcpClient(host, port=port, timeout=1, retries=0)
        self.lock = threading.Lock()
        self.state: dict = {"connected": False}
        self.last_ok = 0.0
        self.trend: deque = deque(maxlen=TREND_S)
        self.events: deque = deque(maxlen=60)
        self.prev = None
        self.hb = 0
        self.last_trend = 0.0

    def _ensure(self):
        if not self.client.connected:
            self.client.connect()
        if not self.client.connected:
            raise ConnectionError("PLC unreachable")

    @staticmethod
    def _ok(rr):
        if rr.isError():
            raise ConnectionError(str(rr))
        return rr

    def poll(self):
        with self.lock:
            try:
                self._ensure()
                self.hb = (self.hb + 1) % 30000
                self._ok(self.client.write_register(MW_BASE + Cmd.HMI_HEARTBEAT, self.hb))
                st = self._ok(self.client.read_holding_registers(0, count=N_STATUS)).registers
                mw = self._ok(self.client.read_holding_registers(MW_BASE, count=N_CMD)).registers
                co = self._ok(self.client.read_coils(COIL_MIRROR[100], count=24)).bits
                di = self._ok(self.client.read_coils(INPUT_MIRROR[100], count=24)).bits
            except Exception as exc:  # noqa: BLE001
                if self.state.get("connected"):
                    self._event("COMMS", f"Lost connection to the PLC ({exc})")
                self.client.close()
                self.state = {**self.state, "connected": False}
                return
        now = time.time()
        if not self.state.get("connected") and self.last_ok:
            self._event("COMMS", "Connection to the PLC restored")
        self.last_ok = now
        a1, a2, u1, u2 = (st[Status.ALARMS1], st[Status.ALARMS2], st[Status.UNACK1], st[Status.UNACK2])
        alarms = []
        for i, text in enumerate(TANK_ALARMS):
            for tank, shift in (("Tank A", 0), ("Tank B", 8)):
                bit = 1 << (i + shift)
                if (a1 | u1) & bit:
                    alarms.append({"id": f"1.{i + shift}", "text": f"{tank}: {text}",
                                   "active": bool(a1 & bit), "unacked": bool(u1 & bit)})
        for i, text in enumerate(STATION_ALARMS):
            bit = 1 << i
            if (a2 | u2) & bit:
                alarms.append({"id": f"2.{i}", "text": text, "active": bool(a2 & bit), "unacked": bool(u2 & bit)})

        def tank(band_reg, tte_reg, dem_reg, site, shift, fill_en, supply_req):
            # tower inputs come from the PLC's HMI-facing copy (Status.FLOATS), not the raw
            # field I/O mirrors, so the screen shows what the PLC chooses to show
            base = (site - 100) // 100 * 8
            f = st[Status.FLOATS] >> shift
            bit = lambda n: bool(f >> n & 1)
            band = st[band_reg] if st[band_reg] < len(BANDS) else 0
            return {
                "band": band,
                "band_text": BANDS[band],
                "tte": st[tte_reg],
                "demand": st[dem_reg],
                "float_fault": bool(st[Status.FLOAT_FAULT] >> (shift // 8) & 1),
                "fill_cmd": bool(co[base + TankCO.FILL_OPEN]),
                "supply_cmd": bool(co[base + TankCO.SUPPLY_OPEN]),
                "fill_powered": bit(TankDI.FILL_POWERED),
                "supply_powered": bit(TankDI.SUPPLY_POWERED),
                "lsl_wet": bit(TankDI.LSL_WET),
                "start_wet": bit(TankDI.START_WET),
                "stop_wet": bit(TankDI.STOP_WET),
                "lshh_ok": bit(TankDI.LSHH_HEALTHY),
                "lights": bit(TankDI.LSL_WET) and bit(TankDI.SUPPLY_POWERED),
                "comms": bool(st[Status.COMMS] >> (site // 100 - 1) & 1),
                "fill_enabled": bool(mw[fill_en]),
                "supply_request": bool(mw[supply_req]),
            }
        s = {
            "connected": True,
            "time": now,
            "plc_heartbeat": st[Status.HEARTBEAT],
            "mode": Mode(st[Status.MODE]).name if st[Status.MODE] in (0, 1, 2) else "?",
            "mode_request": Mode(mw[Cmd.MODE_REQUEST]).name if mw[Cmd.MODE_REQUEST] in (0, 1, 2) else "?",
            "local": bool(st[Status.LOCAL]),
            "hoa": "HAND" if di[R100DI.HAND] else "AUTO" if di[R100DI.AUTO] else "OFF",
            "estop_ok": bool(di[R100DI.ESTOP_OK]),
            "k1_ok": bool(di[R100DI.K1_CHAIN_OK]),
            "pump_state": PUMP_STATES[st[Status.PUMP_STATE]] if st[Status.PUMP_STATE] < 4 else "?",
            "pump_cmd": bool(co[0]),
            "pump_running": bool(di[R100DI.PUMP_RUNNING]),
            "flow": st[Status.FLOW],
            "reservoir": RES_STATES[st[Status.RES_STATE]] if st[Status.RES_STATE] < 4 else "?",
            "stored": st[Status.STORED],
            "beacon": bool(co[R100CO.XA100_BEACON]),
            "horn": bool(st[Status.UNACK1] or st[Status.UNACK2]),
            "fill_target": st[Status.FILL_TARGET],
            "fill_time": st[Status.FILL_TIME_S],
            "timer": st[Status.TIMER_S],
            "starts": st[Status.STARTS],
            "run_min": st[Status.RUN_MIN],
            "safe_to_lift": bool(st[Status.SAFE_TO_LIFT]),
            "rtu100": bool(st[Status.COMMS] & 1),
            "interlocks": [t for i, t in enumerate(INTERLOCKS) if st[Status.INTERLOCKS] >> i & 1],
            "A": tank(Status.BAND_A, Status.TTE_A, Status.DEMAND_A, 200, 0, Cmd.FILL_ENABLE_A, Cmd.SUPPLY_A),
            "B": tank(Status.BAND_B, Status.TTE_B, Status.DEMAND_B, 300, 8, Cmd.FILL_ENABLE_B, Cmd.SUPPLY_B),
            "priority": mw[Cmd.PRIORITY],
            "manual": {"pump": bool(mw[Cmd.MANUAL_PUMP]), "fill_a": bool(mw[Cmd.MANUAL_FILL_A]),
                       "fill_b": bool(mw[Cmd.MANUAL_FILL_B])},
            "alarms": alarms,
            "setpoints": {k: mw[r] for k, r in SETPOINTS.items()},
        }
        self._diff(s)
        if now - self.last_trend >= 1.0:
            self.last_trend = now
            self.trend.append([round(now, 1), s["A"]["band"], s["B"]["band"],
                               RES_STATES.index(s["reservoir"]) if s["reservoir"] in RES_STATES else 3,
                               int(s["pump_running"])])
        self.state = s

    def _event(self, kind, text):
        self.events.appendleft({"t": time.time(), "kind": kind, "text": text})
        log.info("%s %s", kind, text)

    def _diff(self, s):
        p, self.prev = self.prev, s
        if p is None:
            return
        if (s["mode"], s["local"]) != (p["mode"], p["local"]):
            self._event("MODE", f"Mode {s['mode']} ({'LOCAL' if s['local'] else 'REMOTE'})")
        if s["pump_running"] != p["pump_running"]:
            self._event("PUMP", "P-101 running" if s["pump_running"] else "P-101 stopped")
        if s["fill_target"] != p["fill_target"]:
            names = {0: "no tank", 1: "Tank A", 2: "Tank B", 3: "both tanks"}
            self._event("FILL", f"Filling {names.get(s['fill_target'], '?')}")
        for t in ("A", "B"):
            if s[t]["lights"] != p[t]["lights"]:
                self._event("SERVICE", f"Sector {t} service {'restored' if s[t]['lights'] else 'LOST'}")
        before = {a["id"]: a for a in p["alarms"]}
        now_active = {a["id"] for a in s["alarms"] if a["active"]}
        for a in s["alarms"]:
            if a["active"] and not before.get(a["id"], {}).get("active"):
                self._event("ALARM", a["text"])
        for aid, a in before.items():
            if a["active"] and aid not in now_active:
                self._event("CLEAR", a["text"])

    # ---- commands: write, then read back to see whether the PLC accepted it
    def command(self, body: dict) -> dict:
        cmd, v = body.get("cmd"), body.get("value")
        writes: dict[int, int] = {}
        if cmd == "mode":
            writes[Cmd.MODE_REQUEST] = int(Mode[v])
            if Mode[v] != Mode.MANUAL:
                writes.update({Cmd.MANUAL_PUMP: 0, Cmd.MANUAL_FILL_A: 0, Cmd.MANUAL_FILL_B: 0})
            text = f"Operator requested mode {v}"
        elif cmd in ("manual_pump", "manual_fill_a", "manual_fill_b"):
            writes[{"manual_pump": Cmd.MANUAL_PUMP, "manual_fill_a": Cmd.MANUAL_FILL_A,
                    "manual_fill_b": Cmd.MANUAL_FILL_B}[cmd]] = int(bool(v))
            text = f"Operator {cmd.replace('_', ' ')} {'ON' if v else 'OFF'}"
        elif cmd in ("fill_enable_a", "fill_enable_b", "supply_a", "supply_b"):
            writes[{"fill_enable_a": Cmd.FILL_ENABLE_A, "fill_enable_b": Cmd.FILL_ENABLE_B,
                    "supply_a": Cmd.SUPPLY_A, "supply_b": Cmd.SUPPLY_B}[cmd]] = int(bool(v))
            text = f"Operator {cmd.replace('_', ' ')} {'ON' if v else 'OFF'}"
        elif cmd == "priority":
            writes[Cmd.PRIORITY] = 1 if v == "A" else 2
            text = f"Operator set fill priority to Tank {v}"
        elif cmd == "ack":
            writes[Cmd.ACK] = 1
            text = "Operator acknowledged alarms"
        elif cmd == "reset":
            writes[Cmd.RESET] = 1
            text = "Operator reset trips"
        elif cmd == "setpoints":
            for k, r in SETPOINTS.items():
                if k in v:
                    writes[r] = int(v[k])
            text = "Operator changed setpoints"
        else:
            return {"ok": False, "error": f"unknown command {cmd!r}"}
        try:
            with self.lock:
                self._ensure()
                for reg, val in writes.items():
                    self._ok(self.client.write_register(MW_BASE + reg, val & 0xFFFF))
            if cmd not in ("ack", "reset"):
                time.sleep(0.5)       # two PLC scans
                with self.lock:
                    back = self._ok(self.client.read_holding_registers(MW_BASE, count=N_CMD)).registers
                bad = [r for r, val in writes.items() if back[r] != (val & 0xFFFF)]
                if bad:
                    why = "station is in LOCAL" if self.state.get("local") else "value out of range"
                    self._event("REFUSED", f"{text}: not accepted by the PLC ({why})")
                    return {"ok": False, "error": f"not accepted by the PLC ({why})"}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": str(exc)}
        self._event("OPERATOR", text)
        return {"ok": True}

    def snapshot(self) -> dict:
        s = dict(self.state)
        s["stale_s"] = round(time.time() - self.last_ok, 1) if self.last_ok else None
        s["trend"] = list(self.trend)
        s["events"] = list(self.events)
        return s

    def run(self):
        while True:
            t0 = time.monotonic()
            self.poll()
            time.sleep(max(0.0, POLL_S - (time.monotonic() - t0)))


def make_handler(station: Station):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def _send(self, code, body: bytes, ctype: str):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/api/state":
                self._send(200, json.dumps(station.snapshot()).encode(), "application/json")
            else:
                self._send(404, b"not found", "text/plain")

        def do_POST(self):
            if self.path != "/api/cmd":
                return self._send(404, b"not found", "text/plain")
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            except ValueError:
                return self._send(400, b'{"ok":false,"error":"bad json"}', "application/json")
            result = station.command(body)
            self._send(200 if result["ok"] else 409, json.dumps(result).encode(), "application/json")
    return Handler


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plc", default="127.0.0.1", help="PLC address (172.16.3.50 on the demo network)")
    ap.add_argument("--plc-port", type=int, default=PLC_PORT, help="5020 for clickplc.py, 502 for the real PLC-100")
    ap.add_argument("--bind", default="127.0.0.1", help="web address; 0.0.0.0 exposes it (no login)")
    ap.add_argument("--web-port", type=int, default=8080)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("pymodbus").setLevel(logging.CRITICAL)
    station = Station(args.plc, args.plc_port)
    threading.Thread(target=station.run, daemon=True).start()
    httpd = ThreadingHTTPServer((args.bind, args.web_port), make_handler(station))
    log.info("HMI on http://%s:%d  (PLC %s:%d)", args.bind, args.web_port, args.plc, args.plc_port)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

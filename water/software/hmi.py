"""Operator screen (HMI) for the water storage tank.

A separate program from the controller: it only talks to the controller over
Modbus TCP (port 5020) and serves a web page to the operator's browser.
Killing it does not stop the plant; the controller notices the missing
heartbeat, raises an alarm and carries on in automatic.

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

from tags import (ALARM_TEXT, CONTROLLER_PORT, N_CTRL, Alarm, CtrlCO, CtrlDI,
                  CtrlHR, CtrlIR, Interlock, Mode, PumpState)

log = logging.getLogger("hmi")
STATIC = Path(__file__).with_name("hmi_static")
TREND_SECONDS = 600
POLL_S = 0.5

EXC_TEXT = {
    3: "refused by controller: value out of range",
    7: "refused by controller: station is in LOCAL control",
}
INTERLOCK_TEXT = {
    Interlock.HH_LEVEL: "High-high level",
    Interlock.RESERVOIR_LOW: "Supply reservoir low",
    Interlock.PUMP_FAILED: "Pump failed (reset required)",
    Interlock.IO_COMMS: "No field I/O",
    Interlock.MIN_OFF_TIMER: "Anti-short-cycle timer",
}
SP_KEYS = {
    "start": CtrlHR.START_LEVEL_X10, "stop": CtrlHR.STOP_LEVEL_X10,
    "hi": CtrlHR.HI_ALARM_X10, "lo": CtrlHR.LO_ALARM_X10,
}
TIME_KEYS = {"min_run": CtrlHR.MIN_RUN_S, "min_off": CtrlHR.MIN_OFF_S}


class Station:
    """Polls the controller and keeps the trend and event history."""

    def __init__(self, host: str, port: int):
        self.client = ModbusTcpClient(host, port=port, timeout=1, retries=0)
        self.lock = threading.Lock()
        self.state: dict = {"connected": False}
        self.last_ok = 0.0
        self.trend: deque = deque(maxlen=int(TREND_SECONDS / 1))
        self.events: deque = deque(maxlen=50)
        self.prev = None
        self.hb = 0
        self.last_trend = 0.0

    # -- Modbus helpers (call with self.lock held) --
    def _ensure(self):
        if not self.client.connected:
            self.client.connect()
        if not self.client.connected:
            raise ConnectionError("controller unreachable")

    def _check(self, rr):
        if rr.isError():
            code = getattr(rr, "exception_code", None)
            raise RuntimeError(EXC_TEXT.get(code, f"controller error {rr}"))
        return rr

    def poll(self):
        with self.lock:
            try:
                self._ensure()
                self.hb = (self.hb + 1) & 0xFFFF
                self._check(self.client.write_register(CtrlHR.HMI_HEARTBEAT, self.hb))
                ir = self._check(self.client.read_input_registers(0, count=N_CTRL["n_ir"])).registers
                hr = self._check(self.client.read_holding_registers(0, count=N_CTRL["n_hr"])).registers
                di = self._check(self.client.read_discrete_inputs(0, count=N_CTRL["n_di"])).bits
                co = self._check(self.client.read_coils(0, count=N_CTRL["n_co"])).bits
            except Exception as exc:  # noqa: BLE001
                if self.state.get("connected"):
                    self._event("COMMS", f"Lost connection to controller ({exc})")
                self.client.close()
                self.state = {**self.state, "connected": False,
                              "stale_s": round(time.time() - self.last_ok, 1) if self.last_ok else None}
                return
        now = time.time()
        if not self.state.get("connected") and self.last_ok:
            self._event("COMMS", "Connection to controller restored")
        self.last_ok = now
        active, unacked = ir[CtrlIR.ALARMS_ACTIVE], ir[CtrlIR.ALARMS_UNACKED]
        level = ir[CtrlIR.LEVEL_X10] / 10
        pump_running = bool(di[CtrlDI.PUMP_RUNNING])
        s = {
            "connected": True,
            "time": now,
            "level": level,
            "level_source": "floats" if ir[CtrlIR.LEVEL_SOURCE] else "ultrasonic",
            "ultrasonic_mm": ir[CtrlIR.ULTRASONIC_MM],
            "mode": Mode(ir[CtrlIR.MODE_ACTIVE]).name if ir[CtrlIR.MODE_ACTIVE] in (0, 1, 2) else "?",
            "mode_request": Mode(hr[CtrlHR.MODE_REQUEST]).name if hr[CtrlHR.MODE_REQUEST] in (0, 1, 2) else "?",
            "local": bool(ir[CtrlIR.LOCAL]),
            "pump_state": PumpState(ir[CtrlIR.PUMP_STATE]).name,
            "pump_cmd": bool(di[CtrlDI.PUMP_CMD]),
            "pump_running": pump_running,
            "manual_run": bool(co[CtrlCO.MANUAL_RUN]),
            "valve_open": bool(di[CtrlDI.VALVE_OPEN]),
            "valve_request": bool(hr[CtrlHR.VALVE_REQUEST]),
            "floats": {"low": bool(di[CtrlDI.FLOAT_LOW_WET]), "high": bool(di[CtrlDI.FLOAT_HIGH_WET]),
                       "hh": bool(di[CtrlDI.FLOAT_HH_WET])},
            "io_ok": bool(di[CtrlDI.IO_OK]),
            "reservoir_low": bool(di[CtrlDI.RESERVOIR_LOW]),
            "outflow": ir[CtrlIR.OUTFLOW_ML_MIN],
            "starts": ir[CtrlIR.PUMP_STARTS],
            "run_s": ir[CtrlIR.PUMP_RUN_S],
            "timer_s": ir[CtrlIR.TIMER_REMAINING_S],
            "controller_heartbeat": ir[CtrlIR.HEARTBEAT],
            "interlocks": [INTERLOCK_TEXT[i] for i in Interlock if ir[CtrlIR.INTERLOCKS] >> i & 1],
            "alarms": [{"id": a.name, "text": ALARM_TEXT[a], "active": bool(active >> a & 1),
                        "unacked": bool(unacked >> a & 1)}
                       for a in Alarm if (active | unacked) >> a & 1],
            "setpoints": {k: hr[r] / 10 for k, r in SP_KEYS.items()}
                         | {k: hr[r] for k, r in TIME_KEYS.items()},
        }
        self._diff_events(s)
        if now - self.last_trend >= 1.0:
            self.last_trend = now
            self.trend.append([round(now, 1), level, int(pump_running)])
        self.state = s

    def _event(self, kind, text):
        self.events.appendleft({"t": time.time(), "kind": kind, "text": text})
        log.info("%s %s", kind, text)

    def _diff_events(self, s):
        p = self.prev
        self.prev = s
        if p is None:
            return
        if s["mode"] != p["mode"] or s["local"] != p["local"]:
            self._event("MODE", f"Mode {s['mode']} ({'LOCAL' if s['local'] else 'REMOTE'})")
        if s["pump_running"] != p["pump_running"]:
            self._event("PUMP", "Pump running" if s["pump_running"] else "Pump stopped")
        before = {a["id"]: a for a in p["alarms"]}
        for a in s["alarms"]:
            if a["active"] and not before.get(a["id"], {}).get("active"):
                self._event("ALARM", a["text"])
        now_active = {a["id"] for a in s["alarms"] if a["active"]}
        for aid, a in before.items():
            if a["active"] and aid not in now_active:
                self._event("CLEAR", a["text"])

    # -- operator commands --
    def command(self, body: dict) -> dict:
        cmd = body.get("cmd")
        try:
            with self.lock:
                self._ensure()
                c = self.client
                if cmd == "mode":
                    v = Mode[body["value"]]
                    self._check(c.write_register(CtrlHR.MODE_REQUEST, int(v)))
                    if v != Mode.MANUAL:
                        self._check(c.write_coil(CtrlCO.MANUAL_RUN, False))
                    text = f"Operator requested mode {v.name}"
                elif cmd == "pump":
                    on = bool(body["value"])
                    self._check(c.write_coil(CtrlCO.MANUAL_RUN, on))
                    text = f"Operator manual pump {'START' if on else 'STOP'}"
                elif cmd == "ack":
                    self._check(c.write_coil(CtrlCO.ACK, True))
                    text = "Operator acknowledged alarms"
                elif cmd == "reset":
                    self._check(c.write_coil(CtrlCO.RESET, True))
                    text = "Operator reset latched trips"
                elif cmd == "valve":
                    on = bool(body["value"])
                    self._check(c.write_register(CtrlHR.VALVE_REQUEST, int(on)))
                    text = f"Operator {'opened' if on else 'closed'} town supply valve"
                elif cmd == "setpoints":
                    v = body["value"]
                    regs = [int(round(float(v[k]) * 10)) for k in ("start", "stop", "hi", "lo")]
                    regs += [int(v["min_run"]), int(v["min_off"])]
                    self._check(c.write_registers(CtrlHR.START_LEVEL_X10, regs))
                    text = "Operator changed setpoints " + ", ".join(f"{k}={v[k]}" for k in
                                                                    ("start", "stop", "hi", "lo", "min_run", "min_off"))
                else:
                    return {"ok": False, "error": f"unknown command {cmd!r}"}
        except Exception as exc:  # noqa: BLE001
            self._event("REFUSED", f"{cmd}: {exc}")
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
        def log_message(self, fmt, *args):  # keep the console for events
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
                n = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self._send(400, b'{"ok":false,"error":"bad json"}', "application/json")
            result = station.command(body)
            self._send(200 if result["ok"] else 409, json.dumps(result).encode(), "application/json")
    return Handler


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--controller", default="127.0.0.1", help="controller address")
    ap.add_argument("--controller-port", type=int, default=CONTROLLER_PORT)
    ap.add_argument("--bind", default="127.0.0.1",
                    help="web server address (0.0.0.0 lets other machines open the screen; there is no login)")
    ap.add_argument("--web-port", type=int, default=8080)
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("pymodbus").setLevel(logging.CRITICAL)

    station = Station(args.controller, args.controller_port)
    threading.Thread(target=station.run, daemon=True).start()
    httpd = ThreadingHTTPServer((args.bind, args.web_port), make_handler(station))
    log.info("HMI on http://%s:%d  (controller %s:%d)", args.bind, args.web_port,
             args.controller, args.controller_port)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

"""Put PLC-100 back to the demo baseline, and check it. Run it on the HMI machine (172.16.3.20):
it is the only allowed writer, so the monitoring sensor stays quiet.

  python baseline.py check [--golden golden.json]   compare PLC-100 with the known-good file
  python baseline.py apply [--golden golden.json]   write the known-good requests and settings,
                                                    RESET, then check (REMOTE only)
  python baseline.py save FILE                      save PLC-100's current values as known-good
                                                    (after commissioning)

Why it is needed: PLC-100 keeps its requests and settings in retentive memory, so a power cycle
or a VM snapshot rollback does not undo what an attack or a rehearsal changed. Comparing the
project in the CLICK software only shows that the program is unchanged: the scenario 2 and 3
attacks change data, not the program, so a project compare would report a match.

check reads the request block (HR 1025-1063) and the PLC's shadow copy of it (HR 2025-2063),
and the station state (LOCAL, mode, latched trips). It prints a fingerprint (SHA-256) of the
settings it read and of the known-good file, for the scenario 5 line "the fingerprint matches".
Exit status 0 = baseline, 1 = differences found.

Defaults to the real PLC-100 (172.16.3.50:502); --sim uses the one-PC simulator (127.0.0.1:5020).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

from pymodbus.client import ModbusTcpClient

from tags import MW_BASE, N_CMD, N_STATUS, PLC_PORT, SHADOW_BASE, Cmd, Status

HERE = Path(__file__).resolve().parent
REAL = ("172.16.3.50", 502)
SIM = ("127.0.0.1", PLC_PORT)
LATCHED_TRIPS = (5, 6, 7, 11, 12, 13, 14)   # ALARMS2 bits that stop the pump until RESET
SETTINGS_FIRST, SETTINGS_LAST = Cmd.MIN_RUN_S, Cmd.FT101_K


def load(path: Path) -> dict[str, dict[str, int]]:
    g = json.loads(path.read_text())
    for part in ("requests", "settings"):
        for name in g[part]:
            Cmd[name]                       # unknown names fail here, before anything is written
    return {"requests": g["requests"], "settings": g["settings"]}


def fingerprint(settings: dict[str, int]) -> str:
    text = json.dumps({k: int(settings[k]) for k in sorted(settings)}, separators=(",", ":"))
    return hashlib.sha256(text.encode()).hexdigest()[:16]


class Plc:
    def __init__(self, host: str, port: int):
        self.c = ModbusTcpClient(host, port=port, timeout=3)
        if not self.c.connect():
            raise SystemExit(f"cannot reach PLC-100 at {host}:{port}")

    def read(self, start: int, count: int) -> list[int]:
        rr = self.c.read_holding_registers(start, count=count)
        if rr.isError():
            raise SystemExit(f"read of HR {start}-{start + count - 1} failed: {rr}")
        return rr.registers

    def snapshot(self):
        return (self.read(0, N_STATUS), self.read(MW_BASE, N_CMD), self.read(SHADOW_BASE, N_CMD))

    def close(self):
        self.c.close()


def check(p: Plc, golden) -> bool:
    st, mw, sh = p.snapshot()
    problems = []
    if st[Status.LOCAL]:
        problems.append("station is in LOCAL (HR 2 = 1)")
    if st[Status.MODE] != 1:
        problems.append(f"mode is {st[Status.MODE]}, not AUTO (1)")
    trips = [b for b in LATCHED_TRIPS if st[Status.ALARMS2] >> b & 1]
    if trips:
        problems.append(f"latched pump trips, ALARMS2 bits {trips}: RESET needed")
    for part in ("requests", "settings"):
        for name, want in golden[part].items():
            c = Cmd[name]
            if mw[c] != want:
                problems.append(f"HR {MW_BASE + c} {name} = {mw[c]}, known-good {want}")
    # the shadow block must match what the PLC accepted; a difference means someone wrote it
    for c in Cmd:
        if c in (Cmd.HMI_HEARTBEAT, Cmd.ACK, Cmd.RESET):
            continue
        if sh[c] != mw[c]:
            problems.append(f"shadow HR {SHADOW_BASE + c} {c.name} = {sh[c]}, request block has {mw[c]}")
    live = {name: mw[Cmd[name]] for name in golden["settings"]}
    print(f"settings fingerprint: PLC-100 {fingerprint(live)}, known-good {fingerprint(golden['settings'])}")
    for line in problems:
        print("  DIFF", line)
    print("BASELINE OK" if not problems else f"NOT AT BASELINE ({len(problems)} differences)")
    return not problems


def apply(p: Plc, golden) -> bool:
    st = p.read(0, N_STATUS)
    if st[Status.LOCAL]:
        print("PLC-100 is in LOCAL (or HOA is not in AUTO): it puts remote writes back. "
              "Switch to REMOTE and AUTO, then run apply again.")
        return False
    s = golden["settings"]
    block = p.read(MW_BASE + SETTINGS_FIRST, SETTINGS_LAST - SETTINGS_FIRST + 1)
    for name, val in s.items():
        block[Cmd[name] - SETTINGS_FIRST] = int(val)
    # one FC 16 for the settings, so the PLC checks them together (float heights must rise in order)
    p.c.write_registers(MW_BASE + SETTINGS_FIRST, block)
    for name, val in golden["requests"].items():
        p.c.write_register(MW_BASE + Cmd[name], int(val))
    p.c.write_register(MW_BASE + Cmd.RESET, 1)
    time.sleep(1.5)
    return check(p, golden)


def save(p: Plc, path: Path, template):
    _, mw, _ = p.snapshot()
    out = {"_comment": f"Saved from PLC-100 on {time.strftime('%Y-%m-%d %H:%M')} by baseline.py save",
           "requests": {k: mw[Cmd[k]] for k in template["requests"]},
           "settings": {k: mw[Cmd[k]] for k in template["settings"]}}
    out["requests"]["VENDOR_TEST"] = 0           # never save a test mode as known-good
    path.write_text(json.dumps(out, indent=2) + "\n")
    print(f"saved {path} (settings fingerprint {fingerprint(out['settings'])})")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["check", "apply", "save"])
    ap.add_argument("file", nargs="?", help="save: where to write the known-good file")
    ap.add_argument("--golden", default=str(HERE / "golden.json"))
    ap.add_argument("--sim", action="store_true", help="the one-PC simulator (127.0.0.1:5020)")
    ap.add_argument("--host")
    ap.add_argument("--port", type=int)
    a = ap.parse_args(argv)
    golden = load(Path(a.golden))
    host, port = SIM if a.sim else REAL
    p = Plc(a.host or host, a.port or port)
    try:
        if a.action == "check":
            return 0 if check(p, golden) else 1
        if a.action == "apply":
            return 0 if apply(p, golden) else 1
        if not a.file:
            ap.error("save needs a file name")
        save(p, Path(a.file), golden)
        return 0
    finally:
        p.close()


if __name__ == "__main__":
    sys.exit(main())

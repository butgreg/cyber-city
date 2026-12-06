"""Check the ladder against CLICK's rules and write the files the CLICK software needs.

    python export.py            (from water/plc/click, with requirements installed)

For each PLC it writes, under export/<plc>/:
  nicknames.csv   the address/nickname/comment table: import it in CLICK Programming
                  Software (Address Picker, Import)
  main.csv        the ladder, one row per rung, for ClickNick to paste into the CLICK
                  software (or to read while entering the rungs by hand)

PLC-200 and PLC-300 load the same tower program; only their IP addresses differ.
"""

from __future__ import annotations

import sys
from pathlib import Path

from pyrung.click import pyrung_to_ladder

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import plc100  # noqa: E402
import tower  # noqa: E402


def main() -> int:
    out = HERE / "export"
    failed = False
    for name, mod in (("plc100", plc100), ("tower", tower)):
        logic, mapping, _ = mod.build()
        report = mapping.validate(logic, mode="strict")
        summary = report.summary()
        print(f"{name}: {summary}")
        if summary.strip() != "No findings.":
            failed = True
            continue
        d = out / name
        d.mkdir(parents=True, exist_ok=True)
        n = mapping.to_nickname_file(d / "nicknames.csv")
        bundle = pyrung_to_ladder(logic, mapping)
        bundle.write(d)
        (d / "rung_sources.json").unlink(missing_ok=True)   # absolute paths of this PC
        print(f"  {n} nicknames, ladder in {d.relative_to(HERE)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

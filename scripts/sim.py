#!/usr/bin/env python3
"""Run every SPICE testbench in sim/ with ngspice and check its assertions.

A testbench is a plain ngspice netlist (sim/**/*.cir) with a .control block that runs the
analyses and prints results with `meas` (or `print name` / `echo name = value`).
Assertions live in comment lines, so the file stays a valid netlist:

    *@assert vpeak_5v < 22          (also <=, >, >=)
    *@assert t_hot between 40 50
    *@report vpeak_20v              (printed in the summary, never fails)

Results go to output/sim/<name>.log and output/sim/summary.md. Exit 1 when ngspice fails,
an asserted value is missing (a failed measure), or an assertion is false.
Exit 0 with a note when sim/ has no testbenches yet.
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIM = ROOT / "sim"
OUT = ROOT / "output" / "sim"
NGSPICE = os.environ.get("NGSPICE", "ngspice")

NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
VALUE_RE = re.compile(rf"^\s*([A-Za-z_][\w.]*)\s*=\s*({NUM})", re.M)
ASSERT_RE = re.compile(rf"^\*@assert\s+(\S+)\s+(<=|>=|<|>|between)\s+({NUM})(?:\s+({NUM}))?\s*$")
REPORT_RE = re.compile(r"^\*@report\s+(\S+)\s*$")


def check(op, v, a, b):
    return {"<": v < a, "<=": v <= a, ">": v > a, ">=": v >= a,
            "between": b is not None and a <= v <= b}[op]


def run(cir: Path):
    rel = cir.relative_to(ROOT)
    proc = subprocess.run([NGSPICE, "-b", str(cir)], cwd=cir.parent,
                          capture_output=True, text=True, timeout=600)
    log = proc.stdout + proc.stderr
    (OUT / (cir.stem + ".log")).write_text(log)
    values = {m.group(1).lower(): float(m.group(2)) for m in VALUE_RE.finditer(log)}
    rows, ok = [], True
    if proc.returncode != 0 or re.search(r"^(Error|.*fatal)", log, re.M | re.I):
        ok = False
        rows.append((str(rel), "ngspice", "", "run failed, see log", "FAIL"))
    for line in cir.read_text().splitlines():
        line = line.strip()
        m = ASSERT_RE.match(line)
        if m:
            name, op, a, b = m.group(1).lower(), m.group(2), float(m.group(3)), m.group(4)
            b = float(b) if b else None
            want = f"{op} {a:g}" + (f" and {b:g}" if b is not None else "")
            if name not in values:
                ok = False
                rows.append((str(rel), name, "missing", want, "FAIL"))
                continue
            good = check(op, values[name], a, b)
            ok &= good
            rows.append((str(rel), name, f"{values[name]:.4g}", want, "ok" if good else "FAIL"))
            continue
        m = REPORT_RE.match(line)
        if m:
            name = m.group(1).lower()
            v = values.get(name)
            rows.append((str(rel), name, "missing" if v is None else f"{v:.4g}", "report", "info"))
    return ok, rows


def main():
    benches = sorted(SIM.rglob("*.cir")) if SIM.is_dir() else []
    if not benches:
        print("sim: no testbenches in sim/, skipping")
        return 0
    if not shutil.which(NGSPICE):
        print("sim: ngspice not found. Install it (apt install ngspice / brew install ngspice) "
              "or set NGSPICE.", file=sys.stderr)
        return 127
    OUT.mkdir(parents=True, exist_ok=True)
    all_ok, table = True, []
    for cir in benches:
        ok, rows = run(cir)
        all_ok &= ok
        table += rows
    lines = ["| Testbench | Value | Result | Limit | |", "|---|---|---|---|---|"]
    lines += [f"| {t} | {n} | {v} | {w} | {s} |" for t, n, v, w, s in table]
    summary = "\n".join(lines) + "\n"
    (OUT / "summary.md").write_text(summary)
    print(summary)
    print("sim: all assertions pass" if all_ok else "sim: FAILED, logs in output/sim/")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Log the Mac's memory while simulator tests run, and stop the app when it grows without limit.

A phone ends an app that uses too much memory. The simulator does not, so one runaway screen takes the
whole Mac down and the CI log with it. This guard records where the app is stuck and stops only the app,
so the test fails with a reason.
"""
import argparse
import re
import subprocess
import time

UNITS = {"B": 1 / 1048576, "K": 1 / 1024, "M": 1, "G": 1024}


def megabytes(text):
    """`1234M+` in top's MEM column as megabytes."""
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([BKMG])[+-]?", text)
    return float(match.group(1)) * UNITS[match.group(2)] if match else 0.0


def last_sample(output):
    """The memory line and the processes (pid, megabytes, cpu, name) of the last sample top printed."""
    sample = output[output.rfind("Processes:"):]
    memory = next((line.strip() for line in sample.splitlines() if line.startswith("PhysMem:")), "")
    rows = re.findall(r"^\s*(\d+)[*+-]?\s+(\d\S*[BKMG][+-]?)\s+([\d.]+)\s+(.+?)\s*$", sample, re.MULTILINE)
    return memory, [(int(pid), megabytes(size), float(cpu), name) for pid, size, cpu, name in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", default="SimLahan")
    parser.add_argument("--limit", type=int, default=2048, help="megabytes")
    parser.add_argument("--every", type=int, default=15, help="seconds")
    args = parser.parse_args()
    while True:
        output = subprocess.run(
            ["top", "-l", "2", "-s", "2", "-o", "mem", "-n", "40", "-stats", "pid,mem,cpu,command"],
            capture_output=True, text=True, errors="replace",
        ).stdout
        memory, processes = last_sample(output)
        busiest = ", ".join(f"{name} {size:.0f}M {cpu:.0f}%" for _, size, cpu, name in processes[:5])
        print(f"[memori] {memory} | {busiest}", flush=True)
        for pid, size, _, name in processes:
            if name == args.app and size > args.limit:
                print(f"::error::{name} memakai {size:.0f} MB di simulator (batas {args.limit} MB), jadi dihentikan.", flush=True)
                stack = subprocess.run(["sample", str(pid), "2"], capture_output=True, text=True, errors="replace").stdout
                print("\n".join(stack.splitlines()[:150]), flush=True)
                subprocess.run(["kill", "-9", str(pid)], check=False)
        time.sleep(args.every)


if __name__ == "__main__":
    main()

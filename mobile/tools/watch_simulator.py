#!/usr/bin/env python3
"""Run the simulator tests and keep the Mac alive: log memory and CPU, and stop what grows without limit.

A phone ends an app that uses too much memory. The simulator does not, so one runaway process takes the
whole Mac down and the CI log with it. This wrapper writes down what is busy, records where the app is
stuck, and ends the run in time, so a failure always leaves its reason behind.

    python3 watch_simulator.py --log build/test.log --minutes 25 -- xcodebuild test-without-building ...
"""

import argparse
import os
import re
import signal
import subprocess
import sys
import threading
import time

UNITS = {"B": 1 / 1048576, "K": 1 / 1024, "M": 1, "G": 1024}


def megabytes(text):
    """`1234M+` in top's MEM column as megabytes."""
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([BKMG])[+-]?", text)
    return float(match.group(1)) * UNITS[match.group(2)] if match else 0.0


def last_sample(output):
    """The memory line and the processes (pid, megabytes, cpu, name) of the last sample top printed."""
    sample = output[output.rfind("Processes:") :]
    memory = next((line.strip() for line in sample.splitlines() if line.startswith("PhysMem:")), "")
    rows = re.findall(r"^\s*(\d+)[*+-]?\s+(\d\S*[BKMG][+-]?)\s+([\d.]+)\s+(.+?)\s*$", sample, re.MULTILINE)
    return memory, [(int(pid), megabytes(size), float(cpu), name) for pid, size, cpu, name in rows]


def say(text):
    print(f"[mesin] {text}", flush=True)


def output_of(*command):
    try:
        return subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired) as error:
        return str(error)


class Watcher:
    def __init__(self, app, app_limit, any_limit):
        self.app, self.app_limit, self.any_limit = app, app_limit, any_limit
        self.busy, self.reason = 0, ""

    def stack(self, pid):
        """Where the app spends its time, from the busiest branch down."""
        for line in output_of("sample", str(pid), "2").splitlines()[:220]:
            print(line[:220])
        sys.stdout.flush()

    def check(self, memory, processes):
        """Log one sample. Returns the reason to end the run, if any."""
        heavy = sorted(processes, key=lambda row: -row[1])[:4]
        active = sorted(processes, key=lambda row: -row[2])[:4]
        say(
            f"{memory} | memori: {', '.join(f'{name} {size:.0f}M' for _, size, _, name in heavy)}"
            f" | CPU: {', '.join(f'{name} {cpu:.0f}%' for _, _, cpu, name in active)}"
        )
        for pid, size, cpu, name in processes:
            if name == self.app:
                self.busy = self.busy + 1 if cpu > 80 else 0
                if self.busy == 4 or size > self.app_limit:
                    say(f"{name} sibuk {cpu:.0f}% dengan {size:.0f} MB; letak kodenya:")
                    self.stack(pid)
                if size > self.app_limit:
                    return f"{name} memakai {size:.0f} MB (batas {self.app_limit} MB)"
            elif size > self.any_limit:
                return f"{name} memakai {size:.0f} MB (batas {self.any_limit} MB)"
        return ""

    def app_pid(self, processes):
        return next((pid for pid, _, _, name in processes if name == self.app), None)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--app", default="SimLahan")
    parser.add_argument("--app-limit", type=int, default=2048, help="megabytes")
    parser.add_argument("--any-limit", type=int, default=3500, help="megabytes, for every other process")
    parser.add_argument("--minutes", type=float, default=25)
    parser.add_argument("--every", type=float, default=15, help="seconds")
    parser.add_argument("--log", required=True)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    test = subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True
    )

    def copy():
        with open(args.log, "w") as log:
            for line in test.stdout:
                log.write(line)
                print(line, end="", flush=True)

    printer = threading.Thread(target=copy, daemon=True)
    printer.start()
    watcher, deadline, reason = Watcher(args.app, args.app_limit, args.any_limit), time.monotonic() + args.minutes * 60, ""
    while test.poll() is None and not reason:
        memory, processes = last_sample(output_of("top", "-l", "2", "-s", "2", "-stats", "pid,mem,cpu,command"))
        reason = watcher.check(memory, processes)
        if not reason and time.monotonic() > deadline:
            reason = f"tes belum selesai setelah {args.minutes:g} menit"
            pid = watcher.app_pid(processes)
            if pid:
                watcher.stack(pid)
        if not reason:
            try:
                test.wait(args.every)
            except subprocess.TimeoutExpired:
                pass
    if reason:
        print(f"::error::Tes iPhone dihentikan: {reason}.", flush=True)
        for stop in (signal.SIGINT, signal.SIGKILL):
            try:
                os.killpg(test.pid, stop)
                test.wait(60)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                pass
    printer.join(10)
    return 1 if reason else test.returncode


if __name__ == "__main__":
    sys.exit(main())

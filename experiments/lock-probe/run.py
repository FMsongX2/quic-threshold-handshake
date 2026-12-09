#!/usr/bin/env python3
"""Runs the cells of one lock experiment in random order and appends one CSV row per cell.

    python3 run.py signer    --bench ./bench --out signer.csv
    python3 run.py table     --bench ./bench --out table.csv
    python3 run.py work      --bench ./bench --out work.csv
    python3 run.py aggregate --bench ./bench --out aggregate.csv
    python3 run.py gc        --bench ./bench --out gc.csv

signer     one FROST signer under each locking scheme and lock kind, by thread count
table      the nonce table alone under each implementation and lock kind, by thread count
work       the single-lock table with unshared work between its two operations, 1 and 8 threads
aggregate  the coordinator's aggregation of 2 and 3 signature shares, under one lock and under none
gc         the signer without an outer lock under settings of the garbage collector, on several sets of cores
share      the same signer on cores it has to itself and on cores a busy loop is pinned to as well
fast       the fastfrost signer next to the library under one lock and under the nonce-table lock
slots      the slot array of the fastfrost signer next to the locked tables
echo       what a coordinator computes per signature: aggregation under one lock, under none, and the sum of shares

Every cell is a fresh process pinned with taskset to the first cores of --cores. A repeat runs
every cell once in an order shuffled with --seed, so that slow drift of the host does not line up
with one condition. Besides the rate, a row holds the CPUs the process used, what the Go runtime
reports about its garbage collector, and the CPUs everything else on the host used during the cell
(from /proc/stat).
"""

import argparse
import csv
import os
import random
import subprocess
import sys
import time
from pathlib import Path

LOCKS = ["mutex", "tas", "ttas", "backoff"]
FIELDS = ["experiment", "variant", "lock", "threads", "work_ns", "quorum", "gogc", "competitors", "cpus", "repeat",
          "order", "per_second", "cpus_used", "gc_cycles", "gc_paused", "gc_cpus", "idle_cpus", "others_cpus",
          "load_1min", "started"]
HZ = os.sysconf("SC_CLK_TCK")


def busy_ticks() -> int:
    with open("/proc/stat") as f:
        values = [int(v) for v in f.readline().split()[1:]]
    return sum(values) - values[3] - values[4]  # all but idle and iowait


def cells(experiment: str, threads: list[int], cores: list[int], second_group: list[int]) -> list[dict]:
    out = []

    def add(variant, lock, count, work_ns=0, gogc="", cpus=None, quorum=0, competitors=0):
        out.append({"experiment": experiment, "variant": variant, "lock": lock, "threads": count, "work_ns": work_ns,
                    "quorum": quorum, "gogc": gogc, "competitors": competitors,
                    "cpus": ",".join(map(str, cpus or cores[:count]))})

    if experiment == "signer":
        for count in threads:
            for lock in LOCKS:
                add("coarse", lock, count)
                add("fine", lock, count)
            add("fine-cow", "mutex", count)
            add("fine", "mutex", count, gogc="off")
        # The same scheme on the cores of the other cache group, to tell the groups apart.
        for count in (1, len(second_group)):
            add("fine", "mutex", count, cpus=second_group[:count])
    elif experiment == "table":
        for count in threads:
            for lock in LOCKS:
                add("single", lock, count)
            for lock in ("mutex", "ttas"):
                add("striped", lock, count)
                add("striped-packed", lock, count)
            add("syncmap", "", count)
    elif experiment == "work":
        for work_ns in (0, 1_000, 10_000, 100_000):
            for count in (1, 8):
                for lock in LOCKS:
                    add("single", lock, count, work_ns=work_ns)
                add("syncmap", "", count, work_ns=work_ns)
    elif experiment == "aggregate":
        for quorum in (2, 3):
            for count in (1, 2, 4, 8):
                add("coarse", "mutex", count, quorum=quorum)
                add("fine", "mutex", count, quorum=quorum)
    elif experiment == "gc":
        # GOGC is the heap growth in percent that starts a collection; "off/1GiB" turns the growth rule off and
        # collects when the heap reaches the limit.
        half = len(second_group) // 2
        straddling = cores[len(cores) // 2 - half:len(cores) // 2 + half]
        for gogc in ("", "off"):
            add("fine", "mutex", 8, gogc=gogc)
            add("fine", "mutex", len(second_group), gogc=gogc, cpus=second_group)
            add("fine", "mutex", len(straddling), gogc=gogc, cpus=straddling)
        for cpus in (second_group[:half], second_group[half:]):
            add("fine", "mutex", len(cpus), cpus=cpus)
        for count in (12, 16):
            for gogc in ("", "400", "1600", "off"):
                add("fine", "mutex", count, gogc=gogc)
        add("fine", "mutex", 16, gogc="off/1GiB")
    elif experiment == "share":
        for competitors in (0, 1):
            for gogc in ("", "400", "off"):
                add("fine", "mutex", 8, gogc=gogc, competitors=competitors)
            for gogc in ("", "off"):
                add("fine", "mutex", 4, gogc=gogc, competitors=competitors)
    elif experiment == "fast":
        for count in threads:
            add("coarse", "mutex", count)
            add("fine", "mutex", count)
            add("fast", "", count)
            add("fast-locked", "", count)
    elif experiment == "slots":
        for count in threads:
            add("single", "mutex", count)
            add("striped", "mutex", count)
            add("slots", "", count)
            add("slots-counter", "", count)
    elif experiment == "echo":
        for count in (1, 8):
            for mode in ("coarse", "fine", "echo"):
                add(mode, "mutex", count, quorum=3)
    return out


def run_cell(bench: Path, cell: dict, seconds: float) -> dict:
    command = ["taskset", "-c", cell["cpus"], str(bench)]
    if cell["experiment"] in ("signer", "gc", "share", "fast"):
        command += ["signer", "-mode", cell["variant"]]
    elif cell["experiment"] in ("aggregate", "echo"):
        command += ["aggregate", "-mode", cell["variant"], "-quorum", str(cell["quorum"])]
    else:
        command += ["table", "-impl", cell["variant"], "-work-ns", str(cell["work_ns"])]
    command += ["-lock", cell["lock"] or "mutex", "-threads", str(cell["threads"]), "-seconds", str(seconds)]
    env = dict(os.environ)
    if cell["gogc"]:
        env["GOGC"], _, limit = cell["gogc"].partition("/")
        if limit:
            env["GOMEMLIMIT"] = limit
    # A competitor is a single-threaded busy loop pinned to the same CPUs as the cell.
    spin = ["taskset", "-c", cell["cpus"], sys.executable, "-c", "while True: pass"]
    competitors = [subprocess.Popen(spin) for _ in range(cell["competitors"])]
    load = os.getloadavg()[0]
    started, ticks = time.time(), busy_ticks()
    try:
        output = subprocess.run(command, env=env, check=True, capture_output=True, text=True).stdout
    finally:
        for process in competitors:
            process.kill()
            process.wait()
    elapsed, busy = time.time() - started, (busy_ticks() - ticks) / HZ
    measured = dict(zip(["per_second", "cpus_used", "gc_cycles", "gc_paused", "gc_cpus", "idle_cpus"],
                        output.strip().split(",")))
    # The process is busy only while it measures; setup takes the rest of the cell.
    others = max(0.0, (busy - float(measured["cpus_used"]) * seconds) / elapsed)
    return {**measured, "others_cpus": f"{others:.2f}", "load_1min": f"{load:.2f}", "started": f"{started:.0f}"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("experiment", choices=["signer", "table", "work", "aggregate", "gc", "share", "fast", "slots",
                                               "echo"])
    parser.add_argument("--bench", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--threads", default="1,2,4,8,12,16")
    parser.add_argument("--cores", default="0-15", help="first-last of the CPUs to pin to, one per physical core")
    parser.add_argument("--second-group", default="8-15", help="first-last of the cores of the second cache group")
    parser.add_argument("--seconds", type=float, default=3)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()

    def span(text):
        first, last = map(int, text.split("-"))
        return list(range(first, last + 1))

    bench = args.bench.resolve()  # a bare name would be looked up in PATH
    todo = cells(args.experiment, [int(v) for v in args.threads.split(",")], span(args.cores), span(args.second_group))
    done = set()
    if args.out.exists():
        with args.out.open(newline="") as f:
            done = {(row["repeat"], row["order"]) for row in csv.DictReader(f)}
    else:
        with args.out.open("w", newline="") as f:
            csv.DictWriter(f, FIELDS).writeheader()
    for repeat in range(1, args.repeats + 1):
        order = list(todo)
        random.Random(args.seed * 1000 + repeat).shuffle(order)
        for index, cell in enumerate(order):
            if (str(repeat), str(index)) in done:
                continue
            row = {**cell, "repeat": repeat, "order": index, **run_cell(bench, cell, args.seconds)}
            with args.out.open("a", newline="") as f:
                csv.DictWriter(f, FIELDS).writerow(row)
        print(f"repeat {repeat} done, {len(order)} cells", flush=True)


if __name__ == "__main__":
    main()

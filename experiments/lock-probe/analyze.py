#!/usr/bin/env python3
"""Summarizes the CSV files run.py wrote as Markdown tables.

    python3 analyze.py results-16core/*.csv --csv results-16core/summary.csv

A cell is one experiment, variant, lock, GOGC setting, first CPU, quorum, amount of work and number of competing busy loops at one
thread count. For every cell the script gives the mean rate over the repeats with the half width of
its 95% confidence interval (Student-t), and the speedup: the rate over the rate of the same
condition with one thread in the same repeat, again as mean and half width. Experiments whose rows
carry what the Go runtime reported get a second table with it. With --csv the summary rows are
also written to that file.
"""

import argparse
import csv
import math
import statistics
from collections import defaultdict
from pathlib import Path

# Two-sided 95% quantiles of Student's t by degrees of freedom.
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}
# Measured seconds per cell (run.py --seconds) of the runs in results-16core; rows do not carry it.
SECONDS = {"signer": 3, "gc": 3, "share": 3, "fast": 3, "table": 2, "work": 2, "aggregate": 2, "slots": 2, "echo": 2}
NAN = float("nan")


def interval(values: list[float]) -> tuple[float, float]:
    mean = statistics.fmean(values)
    if len(values) < 2:
        return mean, NAN
    return mean, T95[len(values) - 1] * statistics.stdev(values) / math.sqrt(len(values))


def condition(row: dict) -> tuple:
    """What stays the same when only the thread count changes. Runs on other cores are their own condition."""
    first_cpu = row["cpus"].split(",")[0]
    return (row["experiment"], row["variant"], row["lock"], row["work_ns"], row["gogc"], first_cpu,
            row.get("quorum", "0"), row.get("competitors", "0"))


def summarize(rows: list[dict]) -> list[dict]:
    cells = defaultdict(dict)  # (condition, threads) -> repeat -> row
    for row in rows:
        cells[(condition(row), int(row["threads"]))][row["repeat"]] = row
    out = []
    for (cond, threads), by_repeat in sorted(cells.items()):
        mine = list(by_repeat.values())
        rates = [float(r["per_second"]) for r in mine]
        base = cells.get((cond, 1), {})
        ratios = [float(r["per_second"]) / float(base[k]["per_second"]) for k, r in by_repeat.items() if k in base]
        rate, rate_half = interval(rates)
        speedup, speedup_half = interval(ratios) if ratios else (NAN, NAN)

        def mean(field: str) -> float:
            return statistics.fmean(float(r[field]) for r in mine) if mine[0].get(field) else NAN

        out.append({
            "experiment": cond[0], "variant": cond[1], "lock": cond[2], "work_ns": int(cond[3]), "gogc": cond[4],
            "first_cpu": int(cond[5]), "quorum": int(cond[6]), "competitors": int(cond[7]), "threads": threads,
            "repeats": len(rates),
            "rate": rate, "rate_half": rate_half, "rate_min": min(rates), "rate_max": max(rates),
            "speedup": speedup, "speedup_half": speedup_half, "cpus_used": mean("cpus_used"),
            "gc_per_s": mean("gc_cycles") / SECONDS[cond[0]], "gc_paused": mean("gc_paused"), "gc_cpus": mean("gc_cpus"),
            "idle_cpus": mean("idle_cpus"), "others_cpus_max": max(float(r["others_cpus"]) for r in mine),
        })
    return out


def name(s: dict) -> str:
    parts = [s["variant"]]
    if s["lock"]:
        parts.append(s["lock"])
    if s["quorum"]:
        parts.append(f"{s['quorum']} shares")
    if s["gogc"]:
        parts.append(f"GOGC={s['gogc']}")
    if s["competitors"]:
        parts.append("sharing the cores with a busy loop")
    if s["first_cpu"]:
        parts.append(f"cores from {s['first_cpu']}")
    if s["experiment"] == "work":
        parts.append(f"{s['work_ns'] / 1000:g} us")
    return ", ".join(parts)


def table(summary: list[dict], experiment: str) -> list[str]:
    rows = [s for s in summary if s["experiment"] == experiment]
    threads = sorted({s["threads"] for s in rows})
    by_name = defaultdict(dict)
    for s in rows:
        by_name[name(s)][s["threads"]] = s
    header = ["| condition | " + " | ".join(f"{t} threads" for t in threads) + " |", "| --- |" + " --- |" * len(threads)]
    lines = [f"### {experiment}", "", "Rate per second, mean ± 95% half width (speedup over one thread).", "", *header]
    for label, cells in by_name.items():
        fields = []
        for t in threads:
            s = cells.get(t)
            if s is None:
                fields.append("")
            elif math.isnan(s["speedup"]):
                fields.append(f"{s['rate']:,.0f} ± {s['rate_half']:,.0f}")
            else:
                fields.append(f"{s['rate']:,.0f} ± {s['rate_half']:,.0f} ({s['speedup']:.2f} ± {s['speedup_half']:.2f})")
        lines.append(f"| {label} | " + " | ".join(fields) + " |")
    lines += ["", "CPUs the process used, mean.", "", *header]
    for label, cells in by_name.items():
        lines.append(f"| {label} | " + " | ".join(f"{cells[t]['cpus_used']:.2f}" if t in cells else "" for t in threads) + " |")
    if not math.isnan(rows[0]["gc_paused"]):
        lines += ["", "What the Go runtime reported, mean: collections per second, share of the time every thread was "
                  "stopped, CPUs the collector used, CPUs the runtime left idle. Missing CPUs are the threads minus "
                  "the CPUs the process used.", "",
                  "| condition | threads | collections/s | stopped | collector CPUs | idle CPUs | missing CPUs |",
                  "| --- | --- | --- | --- | --- | --- | --- |"]
        for s in rows:
            lines.append(f"| {name(s)} | {s['threads']} | {s['gc_per_s']:.0f} | {s['gc_paused']:.4f} | {s['gc_cpus']:.2f} | "
                         f"{s['idle_cpus']:.2f} | {s['threads'] - s['cpus_used']:.2f} |")
    worst = max(s["others_cpus_max"] for s in rows)
    lines += ["", f"CPUs used by everything else on the host during a cell: at most {worst:.2f}.", ""]
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--csv", type=Path, help="write the summary rows here")
    args = parser.parse_args()
    rows = []
    for path in args.files:
        if path == args.csv:
            continue
        with path.open(newline="") as f:
            rows += list(csv.DictReader(f))
    summary = summarize(rows)
    for experiment in sorted({s["experiment"] for s in summary}):
        print("\n".join(table(summary, experiment)))
    if args.csv:
        with args.csv.open("w", newline="") as f:
            writer = csv.DictWriter(f, list(summary[0]))
            writer.writeheader()
            for s in summary:
                writer.writerow({k: f"{v:.4f}" if isinstance(v, float) else v for k, v in s.items()})


if __name__ == "__main__":
    main()

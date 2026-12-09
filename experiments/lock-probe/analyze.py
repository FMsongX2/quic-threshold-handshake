#!/usr/bin/env python3
"""Summarizes the CSV files run.py wrote as Markdown tables.

    python3 analyze.py results-16core/signer.csv results-16core/table.csv results-16core/work.csv

A cell is one experiment, variant, lock, GOGC setting, CPU list and amount of work at one thread
count. For every cell the script gives the mean rate over the repeats with the half width of its
95% confidence interval (Student-t), and the speedup: the rate over the rate of the same condition
with one thread in the same repeat, again as mean and half width. With --csv it also writes the
summary rows to that file.
"""

import argparse
import csv
import math
import statistics
from collections import defaultdict
from pathlib import Path

# Two-sided 95% quantiles of Student's t by degrees of freedom.
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262}


def interval(values: list[float]) -> tuple[float, float]:
    mean = statistics.fmean(values)
    if len(values) < 2:
        return mean, float("nan")
    return mean, T95[len(values) - 1] * statistics.stdev(values) / math.sqrt(len(values))


def condition(row: dict) -> tuple:
    """What stays the same when only the thread count changes. Runs on other cores are their own condition."""
    first_cpu = row["cpus"].split(",")[0]
    return row["experiment"], row["variant"], row["lock"], row["work_ns"], row["gogc"], first_cpu


def summarize(rows: list[dict]) -> list[dict]:
    cells = defaultdict(dict)  # (condition, threads) -> repeat -> row
    for row in rows:
        cells[(condition(row), int(row["threads"]))][row["repeat"]] = row
    out = []
    for (cond, threads), by_repeat in sorted(cells.items()):
        rates = [float(r["per_second"]) for r in by_repeat.values()]
        base = cells.get((cond, 1), {})
        ratios = [float(r["per_second"]) / float(base[k]["per_second"]) for k, r in by_repeat.items() if k in base]
        rate, rate_half = interval(rates)
        speedup, speedup_half = interval(ratios) if ratios else (float("nan"), float("nan"))
        out.append({
            "experiment": cond[0], "variant": cond[1], "lock": cond[2], "work_ns": int(cond[3]), "gogc": cond[4],
            "first_cpu": int(cond[5]), "threads": threads, "repeats": len(rates),
            "rate": rate, "rate_half": rate_half, "rate_min": min(rates), "rate_max": max(rates),
            "speedup": speedup, "speedup_half": speedup_half,
            "cpus_used": statistics.fmean(float(r["cpus_used"]) for r in by_repeat.values()),
            "gc_cycles": statistics.fmean(float(r["gc_cycles"]) for r in by_repeat.values()),
            "others_cpus_max": max(float(r["others_cpus"]) for r in by_repeat.values()),
        })
    return out


def name(s: dict) -> str:
    parts = [s["variant"]]
    if s["lock"]:
        parts.append(s["lock"])
    if s["gogc"]:
        parts.append(f"GOGC={s['gogc']}")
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
    lines = [f"### {experiment}", "", "Rate per second, mean ± 95% half width (speedup over one thread).", "",
             "| condition | " + " | ".join(f"{t} threads" for t in threads) + " |",
             "| --- |" + " --- |" * len(threads)]
    for label, cells in by_name.items():
        fields = []
        for t in threads:
            s = cells.get(t)
            fields.append("" if s is None else f"{s['rate']:,.0f} ± {s['rate_half']:,.0f} ({s['speedup']:.2f} ± {s['speedup_half']:.2f})")
        lines.append(f"| {label} | " + " | ".join(fields) + " |")
    lines += ["", "CPUs the process used, mean.", "",
              "| condition | " + " | ".join(f"{t} threads" for t in threads) + " |",
              "| --- |" + " --- |" * len(threads)]
    for label, cells in by_name.items():
        lines.append(f"| {label} | " + " | ".join(f"{cells[t]['cpus_used']:.2f}" if t in cells else "" for t in threads) + " |")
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

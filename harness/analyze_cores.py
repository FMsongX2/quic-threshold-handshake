#!/usr/bin/env python3
"""Summarizes the measurements written by campaigns/cores.sh.

usage: analyze_cores.py RUN_DIR [RUN_DIR ...]

Each RUN_DIR holds the stage directories rsa, frost, pool and batch. The script
writes rate-cells.csv, limits.csv and pool-cells.csv next to the first
RUN_DIR and prints them as Markdown tables.

The limit of a configuration in a run is the bracket its rate search ended
with: the largest sustained and the smallest unsustained rate. Speedup is the
sustained rate over that of the same scheme with one CPU and one process in
the same run, and efficiency is speedup over the number of CPUs.

CPU use is the CPU time of a process group divided by the time from the first
to the last signature, in CPUs. For signers it is the mean over the signers.
"""

import argparse
import json
import statistics
from pathlib import Path

from analyze import percentile, read_lines
from analyze_repeat import table, write_csv


def records(path: Path) -> list[dict]:
    return [json.loads(line) for line in read_lines(path)]


def load_cell(cell: Path) -> tuple[dict, list[dict], float]:
    """meta.json, the successful traces and the seconds from the first
    signature's start to the last one's end."""
    meta = json.loads((cell / "meta.json").read_text())
    summaries = [json.loads(path.read_text()) for path in sorted(cell.glob("sign-*.summary.json"))]
    traces = []
    for j in range(len(summaries)):
        traces += [r for r in records(cell / f"sign-{j}.jsonl") if "error" not in r]
    span = (max(s["end_unix_ns"] for s in summaries) - min(s["begin_unix_ns"] for s in summaries)) / 1e9
    return meta, traces, span


def cpu_columns(meta: dict, span: float) -> dict:
    signer = statistics.mean(meta["signer_cpu_s"])
    return {
        "signer_cpus_used": signer / span,
        "coord_cpus_used": sum(meta["coord_cpu_s"]) / span,
        "signer_cpu_ms_per_sig": 1e3 * signer / meta["signatures"],
        "coord_cpu_ms_per_sig": 1e3 * sum(meta["coord_cpu_s"]) / meta["signatures"],
    }


def rate_row(run: str, stage: str, cell: Path) -> dict:
    meta, traces, span = load_cell(cell)
    verdict = json.loads((cell / "verdict.json").read_text())
    sign_ms = [t["total_ns"] / 1e6 for t in traces]
    compute_ms = [call["compute_ns"] / 1e6 for t in traces for call in t["rounds"][-1]["calls"]]
    return {
        "run": run, "stage": stage, "scheme": meta["scheme"], "cpus": meta["cores_per_signer"],
        "processes": meta["processes_per_signer"], "rate": meta["rate"], "sustained": verdict["sustained"],
        "failed": meta["failed"], "first_2s_p50": verdict["first_2s_ms"] or float("nan"),
        "last_2s_p50": verdict["last_2s_ms"] or float("nan"), "lag_s": verdict["generator_lag_s"],
        "d_sign_p50": percentile(sign_ms, 50) if sign_ms else float("nan"),
        "d_sign_p99": percentile(sign_ms, 99) if sign_ms else float("nan"),
        "compute_p50": percentile(compute_ms, 50) if compute_ms else float("nan"),
        **cpu_columns(meta, span), "load_before": meta["loadavg_before"][0],
    }


def pool_row(run: str, cell: Path) -> dict:
    meta, traces, span = load_cell(cell)
    delays = meta["signer_delays_ms"]
    near = set(sorted(range(1, meta["n"] + 1), key=lambda i: delays[i - 1])[:meta["t"]])
    sign_ms = [t["total_ns"] / 1e6 for t in traces]
    missed = [set(t.get("pool_missed", [])) for t in traces]
    count = len(traces) or 1
    return {
        "run": run, "policy": meta["policy"], "pool": meta["commit_pool"],
        "batch": meta.get("commit_batch") or meta["commit_pool"] // 4, "burst": meta["burst"],
        "signatures": meta["signatures"], "failed": meta["failed"],
        "d_sign_p50": percentile(sign_ms, 50), "d_sign_p90": percentile(sign_ms, 90),
        "d_sign_p99": percentile(sign_ms, 99),
        "miss_any_pct": 100 * sum(1 for m in missed if m) / count,
        "miss_near_pct": 100 * sum(1 for m in missed if m & near) / count,
        "shares_per_sig": statistics.mean(t.get("hedge_shares", meta["t"]) for t in traces),
        "wave_s": (span - meta["gap_ms"] / 1e3 * meta["waves"]) / meta["waves"],
        **cpu_columns(meta, span), "load_before": meta["loadavg_before"][0],
    }


def show(path: Path, rows: list[dict], digits: dict[str, int]) -> None:
    header = list(rows[0])
    body = [[f"{row[k]:.{digits.get(k, 1)}f}" if isinstance(row[k], float) else row[k] for k in header] for row in rows]
    table(header, body)
    write_csv(path, header, body)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs", nargs="+", type=Path)
    args = parser.parse_args()
    out = args.runs[0].parent

    rates, limits, pools = [], [], []
    for run in args.runs:
        by_cell = {}
        for stage in ("rsa", "frost"):
            for meta in sorted((run / stage).glob("*/meta.json")):
                row = rate_row(run.name, stage, meta.parent)
                rates.append(row)
                by_cell[(row["scheme"], row["cpus"], row["processes"], row["rate"])] = row
            for path in sorted((run / stage).glob("*.limit.json")):
                limit = json.loads(path.read_text())
                processes = limit["cores_per_signer"] if limit["split"] else 1
                limits.append({
                    "run": run.name, "scheme": limit["scheme"], "cpus": limit["cores_per_signer"],
                    "processes": processes, "sustained": limit["sustained_rate"],
                    "unsustained": limit["unsustained_rate"],
                })
        for limit in limits:
            if limit["run"] != run.name:
                continue
            base = next(b for b in limits if b["run"] == run.name and b["scheme"] == limit["scheme"]
                        and b["cpus"] == 1 and b["processes"] == 1)
            at = by_cell[(limit["scheme"], limit["cpus"], limit["processes"], limit["sustained"])]
            speedup = limit["sustained"] / base["sustained"]
            limit.update(
                speedup=speedup, efficiency=speedup / limit["cpus"],
                speedup_low=limit["sustained"] / base["unsustained"],
                speedup_high=limit["unsustained"] / base["sustained"],
                signer_cpus_used=at["signer_cpus_used"], coord_cpus_used=at["coord_cpus_used"],
                signer_cpu_ms_per_sig=at["signer_cpu_ms_per_sig"], d_sign_p50=at["d_sign_p50"],
            )
        for stage in ("pool", "batch"):
            for meta in sorted((run / stage).glob("*/meta.json")):
                pools.append(pool_row(run.name, meta.parent))

    digits = {"signer_cpu_ms_per_sig": 4, "coord_cpu_ms_per_sig": 4, "compute_p50": 4, "d_sign_p50": 3,
              "first_2s_p50": 3, "last_2s_p50": 3, "lag_s": 3, "speedup": 2, "efficiency": 2, "speedup_low": 2,
              "speedup_high": 2, "signer_cpus_used": 2, "coord_cpus_used": 2, "load_before": 2, "wave_s": 3}
    rates.sort(key=lambda r: (r["stage"], r["cpus"], r["processes"], r["rate"], r["run"]))
    show(out / "rate-cells.csv", rates, digits)
    limits.sort(key=lambda r: (r["scheme"], r["processes"], r["cpus"], r["run"]))
    show(out / "limits.csv", limits, digits)
    if pools:
        pools.sort(key=lambda r: (r["burst"], r["pool"], -r["batch"], r["policy"], r["run"]))
        show(out / "pool-cells.csv", pools, digits)


if __name__ == "__main__":
    main()

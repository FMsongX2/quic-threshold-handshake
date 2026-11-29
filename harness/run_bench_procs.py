#!/usr/bin/env python3
"""Runs signing measurements without QUIC as plain processes on one host.

For hosts without Docker and netem. Signers and coordinators (qth-signbench)
are prebuilt binaries pinned to CPUs with taskset and talk over loopback.
There is no front server and no client: the coordinators generate the
signature requests themselves. Every cell records the CPU time each process
used.

limit  finds the signature rate a configuration sustains. Rates are offered
       for a fixed time whether or not earlier signatures finished. The rate
       grows by half until a cell is not sustained and is then bisected until
       the sustained and the unsustained rate differ by at most --tolerance.
       A signer gets --cores CPUs: one process on all of them, or with
       --split one process per CPU, each serving its own coordinators.
burst  signs in waves of --bursts signatures started at the same instant, for
       every pool size in --pools.

A cell is sustained when every signature succeeded, the generators kept their
schedule, and the median signing time of the signatures started in the last
two seconds exceeds that of the first two seconds by at most
SUSTAIN_GROWTH_MS.
"""

import argparse
import itertools
import json
import math
import os
import signal
import statistics
import sys
import time
from pathlib import Path

from run_procs import SIGNER_PORT, ensure_keys, parse_delays, spawn, wait_ready

SUSTAIN_GROWTH_MS = 50.0
EDGE_SECONDS = 2
# Seconds the last signature may start behind schedule.
GENERATOR_LAG_S = 0.3
# Traces kept per coordinator and second of a fixed-rate cell.
TRACES_PER_SECOND = 200
PORTS_PER_SIGNER = 20


def parse_config(token: str) -> dict:
    """scheme:t:n or scheme:t:n:pre"""
    parts = token.split(":")
    return {"scheme": parts[0], "t": int(parts[1]), "n": int(parts[2]), "precompute": parts[3:] == ["pre"]}


def reap(process) -> tuple[int, float]:
    """Waits for process; returns its exit code and CPU seconds (user + system)."""
    _, status, usage = os.wait4(process.pid, 0)
    process.returncode = os.waitstatus_to_exitcode(status)
    return process.returncode, usage.ru_utime + usage.ru_stime


def terminate(processes: list) -> list[float]:
    """Stops processes that still run; returns the CPU seconds of each."""
    for process in processes:
        if process.returncode is None:
            process.send_signal(signal.SIGTERM)
    return [reap(process)[1] if process.returncode is None else float("nan") for process in processes]


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def run_cell(args, cell: Path, config: dict, policy: str, delays: list[float], cores: int, split: bool,
             pool: int, generator: list[str], signatures: int, extra: dict) -> dict:
    """Starts the signers, runs the coordinators to their end and writes
    meta.json, which is returned. A cell that already has one is not rerun."""
    meta_path = cell / "meta.json"
    if meta_path.exists():
        print(f"skip {cell.name}", flush=True)
        return json.loads(meta_path.read_text())
    cell.mkdir(parents=True, exist_ok=True)
    keys = ensure_keys(args, config)
    groups = [group.split(",") for group in args.signer_groups.split(";")]
    coordinator_cpus = args.coord_cpus.split(";")
    if config["n"] > len(groups) or any(cores > len(group) for group in groups[:config["n"]]):
        raise ValueError(f"{config['n']} signers with {cores} CPUs each do not fit --signer-groups")
    if split and len(coordinator_cpus) % cores:
        raise ValueError("--split needs a number of coordinators divisible by the CPUs per signer")
    backends = cores if split else 1
    meta = {
        **config, "policy": policy, "transport": args.transport, "signer_delays_ms": delays,
        "cores_per_signer": cores, "split": split, "processes_per_signer": backends,
        "signer_groups": [group[:cores] for group in groups[:config["n"]]], "coord_cpus": coordinator_cpus,
        "commit_pool": pool, "commit_batch": args.commit_batch, "signatures": signatures, "commit": args.commit,
        "started_unix": time.time(), "loadavg_before": os.getloadavg(), **extra,
    }
    signers, coordinators = [], []
    try:
        for i, delay in enumerate(delays):
            for b in range(backends):
                cpus = groups[i][b] if split else ",".join(groups[i][:cores])
                addr = f"127.0.0.1:{SIGNER_PORT + PORTS_PER_SIGNER * i + b}"
                log = cell / f"signer-{i + 1}-{b}.log"
                process = spawn(cpus, [
                    str(args.bin / "signer"), "-share", str(keys / f"share-{i + 1}.json"), "-listen", addr,
                    "-tls-listen", "", "-quic-listen", addr, "-reply-delay", f"{delay}ms",
                ], log)
                signers.append(process)
                wait_ready(process, log)
        kind, _, conns = args.transport.partition(":")
        share = [signatures // len(coordinator_cpus)] * len(coordinator_cpus)
        share[0] += signatures - sum(share)
        loads = time.time()
        for j, cpus in enumerate(coordinator_cpus):
            addrs = ",".join(
                f"127.0.0.1:{SIGNER_PORT + PORTS_PER_SIGNER * i + j % backends}" for i in range(config["n"]))
            coordinators.append(spawn(cpus, [
                str(args.bin / "signbench"), "-public", str(keys / "public.json"), "-signers", addrs,
                "-policy", policy, "-transport", kind, "-signer-conns", conns or "1",
                *(["-precompute"] if config["precompute"] else []), *(["-commit-pool", str(pool)] if pool else []),
                *(["-commit-batch", str(args.commit_batch)] if args.commit_batch else []),
                "-n", str(share[j]), "-out", str(cell / f"sign-{j}.jsonl"),
                "-summary", str(cell / f"sign-{j}.summary.json"), *generator,
            ], cell / f"coord-{j}.log"))
        results = [reap(process) for process in coordinators]
        meta["load_wall_s"] = time.time() - loads
        meta["coord_exit"] = [code for code, _ in results]
        meta["coord_cpu_s"] = [cpu for _, cpu in results]
    finally:
        terminate(coordinators)
        cpu = terminate(signers)
    meta["signer_cpu_s"] = [sum(cpu[i * backends:(i + 1) * backends]) for i in range(config["n"])]
    summaries = [json.loads(path.read_text()) for path in sorted(cell.glob("sign-*.summary.json"))]
    meta["failed"] = sum(s["failed"] for s in summaries) if len(summaries) == len(coordinator_cpus) else signatures
    meta.update(duration_s=time.time() - meta["started_unix"], loadavg_after=os.getloadavg())
    meta_path.write_text(json.dumps(meta, indent=2) + "\n")
    print(f"done {cell.name} failed={meta['failed']} {meta['duration_s']:.1f}s", flush=True)
    time.sleep(1)
    return meta


def judge(cell: Path, meta: dict) -> dict:
    """Applies the sustained criterion to a fixed-rate cell."""
    seconds = meta["seconds"]
    first, last, lag = [], [], 0.0
    for path in sorted(cell.glob("sign-*.summary.json")):
        summary = json.loads(path.read_text())
        planned = (summary["signatures"] - 1) / meta["rate_per_coordinator"]
        lag = max(lag, summary["last_start_ns"] / 1e9 - planned)
        for record in read_jsonl(path.with_name(path.name.replace(".summary.json", ".jsonl"))):
            if "error" in record:
                continue
            at = (record["start_unix_ns"] - summary["begin_unix_ns"]) / 1e9
            if at < EDGE_SECONDS:
                first.append(record["total_ns"] / 1e6)
            elif at >= seconds - EDGE_SECONDS:
                last.append(record["total_ns"] / 1e6)
    growth = statistics.median(last) - statistics.median(first) if first and last else float("inf")
    return {
        "sustained": meta["failed"] == 0 and lag <= GENERATOR_LAG_S and growth <= SUSTAIN_GROWTH_MS,
        "first_2s_ms": statistics.median(first) if first else None,
        "last_2s_ms": statistics.median(last) if last else None, "generator_lag_s": lag,
    }


def find_limit(args) -> None:
    config = parse_config(args.config)
    delays = parse_delays(args.delays, config["n"])
    coordinators = len(args.coord_cpus.split(";"))
    for cores in [int(v) for v in args.cores.split(",")]:
        mode = "split" if args.split else "one"
        name = f"{config['scheme']}{'-pre' if config['precompute'] else ''}_t{config['t']}n{config['n']}_{args.policy}_c{cores}_{mode}"

        def probe(rate: int) -> bool:
            per = rate / coordinators
            generator = ["-rate", f"{per:g}", "-trace-every", str(max(1, round(per / TRACES_PER_SECOND)))]
            cell = args.out / args.stage / f"{name}_r{rate}"
            meta = run_cell(args, cell, config, args.policy, delays, cores, args.split, args.commit_pool, generator,
                            rate * args.seconds, {"rate": rate, "rate_per_coordinator": per, "seconds": args.seconds})
            verdict = judge(cell, meta)
            (cell / "verdict.json").write_text(json.dumps(verdict, indent=2) + "\n")
            return verdict["sustained"]

        def snap(rate: float) -> int:
            return max(coordinators, round(rate / coordinators) * coordinators)

        low, high, rate = 0, 0, snap(args.start_rate * cores)
        for _ in range(12):  # grow or shrink by half until the limit is bracketed
            if probe(rate):
                low = rate
                if high:
                    break
                rate = snap(rate * 1.5)
            else:
                high = rate
                if low:
                    break
                rate = snap(rate / 1.5)
        while low and high and high / low > 1 + args.tolerance:
            rate = snap(math.sqrt(low * high))
            if rate in (low, high):
                break
            if probe(rate):
                low = rate
            else:
                high = rate
        result = {**config, "policy": args.policy, "cores_per_signer": cores, "split": args.split,
                  "sustained_rate": low, "unsustained_rate": high}
        (args.out / args.stage / f"{name}.limit.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result), flush=True)


def run_bursts(args) -> None:
    config = parse_config(args.config)
    delays = parse_delays(args.delays, config["n"])
    matrix = itertools.product(args.policies.split(","), [int(v) for v in args.pools.split(",")],
                               [int(v) for v in args.bursts.split(",")])
    for policy, pool, burst in matrix:
        name = f"{config['scheme']}{'-pre' if config['precompute'] else ''}_t{config['t']}n{config['n']}_{policy}_pool{pool}{f'_batch{args.commit_batch}' if args.commit_batch else ''}_burst{burst}"
        generator = ["-burst", str(burst), "-gap", f"{args.gap_ms}ms"]
        run_cell(args, args.out / args.stage / name, config, policy, delays, 1, False, pool, generator,
                 burst * args.waves, {"burst": burst, "waves": args.waves, "gap_ms": args.gap_ms})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["limit", "burst"])
    parser.add_argument("--bin", required=True, type=Path, help="directory with the dealer, signer and signbench binaries")
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--keys", required=True, type=Path, help="directory for dealt keys; kept apart from the results")
    parser.add_argument("--stage", required=True, help="subdirectory of OUT for the cells")
    parser.add_argument("--commit", default="", help="commit the binaries were built from, recorded in meta.json")
    parser.add_argument("--config", required=True, help="scheme:t:n[:pre]")
    parser.add_argument("--transport", default="quic:4", help="signer transport and connections per signer, as kind:count")
    parser.add_argument("--delays", default="0", help="signer reply delays in ms; a/b/c gives one value per signer")
    parser.add_argument("--signer-groups", required=True, help="CPUs of each signer in ID order: groups separated by semicolons, CPUs by commas")
    parser.add_argument("--coord-cpus", required=True, help="taskset CPU list of each coordinator process, separated by semicolons")
    parser.add_argument("--commit-pool", type=int, default=0, help="precomputed FROST commitments per signer; 0 means the default (limit)")
    parser.add_argument("--commit-batch", type=int, default=0, help="FROST commitments per refill request; 0 means a quarter of the pool")
    parser.add_argument("--policy", default="fixed", help="selection policy (limit)")
    parser.add_argument("--cores", default="1", help="CPUs per signer, comma separated (limit)")
    parser.add_argument("--split", action="store_true", help="one signer process per CPU instead of one process on all of them (limit)")
    parser.add_argument("--start-rate", type=float, default=200, help="first offered rate per CPU of a signer, signatures per second (limit)")
    parser.add_argument("--seconds", type=int, default=10, help="length of the offered load (limit)")
    parser.add_argument("--tolerance", type=float, default=0.06, help="relative distance between the sustained and the unsustained rate at which the search stops (limit)")
    parser.add_argument("--policies", default="fastest,hedge", help="comma separated (burst)")
    parser.add_argument("--pools", default="256", help="precomputed FROST commitments per signer, comma separated (burst)")
    parser.add_argument("--bursts", default="100", help="signatures per wave, comma separated (burst)")
    parser.add_argument("--waves", type=int, default=30, help="waves per cell (burst)")
    parser.add_argument("--gap-ms", type=float, default=100, help="pause between waves (burst)")
    args = parser.parse_args()
    if args.mode == "limit" and args.seconds <= 2 * EDGE_SECONDS:
        parser.error(f"--seconds must exceed {2 * EDGE_SECONDS}: the criterion compares the first and the last {EDGE_SECONDS} seconds")
    args.bin, args.out, args.keys = args.bin.resolve(), args.out.resolve(), args.keys.resolve()
    (args.out / args.stage).mkdir(parents=True, exist_ok=True)
    (args.out / f"run-{int(time.time())}.json").write_text(json.dumps({"argv": sys.argv[1:]}, indent=2) + "\n")
    find_limit(args) if args.mode == "limit" else run_bursts(args)


if __name__ == "__main__":
    main()

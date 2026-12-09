#!/usr/bin/env python3
"""Draws the figures of the course report from the measurement summaries.

usage: figures.py

Reads experiments/lock-probe/results-16core/summary.csv, the limits-summary.csv
of results/2026-12-09-frost-fast and results/2026-12-09-frost-lock,
results/2026-12-09-frost-fast/rate-cells.csv and results/geo/E1/table.csv, and
writes PNG files to report/figures/.
"""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch, Rectangle

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "report" / "figures"
BLUE, ORANGE, GREEN, PINK, GREY = "#0072B2", "#D55E00", "#009E73", "#CC79A7", "#7F7F7F"
LOCKED, PARALLEL, ATOMIC, CHANGED = "#F4B183", "#E7E6E6", "#A9D18E", "#FCE5CD"
LOCKS = [("mutex", "sync.Mutex", BLUE), ("tas", "TAS", ORANGE), ("ttas", "TTAS", GREEN), ("backoff", "Backoff", PINK)]

plt.rcParams.update({
    "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8, "legend.fontsize": 7,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.linewidth": 0.6, "lines.linewidth": 1.2,
    "lines.markersize": 4, "axes.grid": True, "grid.linewidth": 0.3, "grid.alpha": 0.6,
    "legend.frameon": False, "savefig.bbox": "tight", "savefig.pad_inches": 0.03, "savefig.dpi": 300,
})


def rows(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def one(table: list[dict], **want) -> dict:
    found = [r for r in table if all(r[k] == str(v) for k, v in want.items())]
    if len(found) != 1:
        raise SystemExit(f"expected one row for {want}, found {len(found)}")
    return found[0]


def canvas(width: float, height: float, xmax: float, ymax: float):
    fig, ax = plt.subplots(figsize=(width, height))
    ax.set_xlim(0, xmax)
    ax.set_ylim(0, ymax)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, text, color="#F2F2F2", size=7.0):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3", linewidth=0.7, edgecolor="black",
                                facecolor=color))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size)


def arrow(ax, x1, y1, x2, y2, style="<->"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style, mutation_scale=7, linewidth=0.7))


def system() -> None:
    fig, ax = canvas(6.2, 1.9, 100, 30)
    box(ax, 1, 10, 12, 10, "client")
    box(ax, 27, 4, 26, 22, "", "#FFFFFF")
    ax.text(40, 23.2, "front server (one process)", ha="center", va="center", fontsize=7)
    box(ax, 29, 13, 22, 7, "QUIC / TLS 1.3")
    box(ax, 29, 5.5, 22, 6, "coordinator\ncombines t shares", CHANGED)
    for i, y in enumerate((21, 12, 3)):
        box(ax, 72, y, 26, 6.5, ("signer 1", "signer 2", "signer n")[i] + ": key share\nnonce table", CHANGED)
    arrow(ax, 13.5, 15, 26.5, 15)
    ax.text(20, 16.3, "handshake", ha="center", va="bottom", fontsize=6.5)
    for y in (24.2, 15.2, 6.2):
        arrow(ax, 51.8, 8.5, 71.5, y)
    ax.text(61.5, 19.5, "commitments,\nmessage", ha="center", va="center", fontsize=6.5)
    ax.text(61.5, 3.2, "signature shares", ha="center", va="center", fontsize=6.5)
    fig.savefig(OUT / "system.png")
    plt.close(fig)


def structures() -> None:
    """One Sign call in each of the three structures. The long segments are to scale."""
    fig, ax = canvas(6.4, 1.75, 112, 30)
    scale = 70 / 117  # drawing units per microsecond
    start, short = 25, 7

    def segment(x, y, w, color, text, size=6.3):
        ax.add_patch(Rectangle((x, y), w, 5, linewidth=0.7, edgecolor="black", facecolor=color))
        ax.text(x + w / 2, y + 2.5, text, ha="center", va="center", fontsize=size)

    ax.text(0, 24.5, "global lock\n(original)", va="center", fontsize=7)
    segment(start, 22, short + 117 * scale, LOCKED, "the whole call under the lock: about 117 µs")
    ax.text(0, 15.5, "lock on nonce\ntable only", va="center", fontsize=7)
    segment(start, 13, short, LOCKED, "take")
    segment(start + short, 13, 117 * scale, PARALLEL,
            "group commitment and signature share: about 117 µs, uses the heap")
    ax.text(0, 6.5, "fastfrost\n(this work)", va="center", fontsize=7)
    segment(start, 4, short, ATOMIC, "CAS")
    segment(start + short, 4, 55 * scale, PARALLEL, "about 55 µs, no heap")
    ax.legend(handles=[Patch(facecolor=LOCKED, edgecolor="black", linewidth=0.7, label="under a lock: one thread at a time"),
                       Patch(facecolor=ATOMIC, edgecolor="black", linewidth=0.7, label="one compare-and-swap"),
                       Patch(facecolor=PARALLEL, edgecolor="black", linewidth=0.7, label="no shared state: threads run in parallel")],
              loc="lower center", bbox_to_anchor=(0.5, -0.12), ncols=3, columnspacing=1.2, handlelength=1.4)
    fig.savefig(OUT / "structures.png")
    plt.close(fig)


def slots() -> None:
    fig, ax = canvas(6.4, 2.25, 104, 36)
    box(ax, 1, 20, 17, 8, "shared counter\nnext += 64")
    box(ax, 25, 26, 24, 5.5, "thread A\nnumbers 65 to 128")
    box(ax, 25, 16, 24, 5.5, "thread B\nnumbers 129 to 192")
    arrow(ax, 18.8, 25.5, 24.3, 28.5, "->")
    arrow(ax, 18.8, 22.5, 24.3, 19, "->")
    ax.text(1, 31, "one atomic add\nper 64 commitments", fontsize=6.3, va="bottom")

    ax.text(80, 33.5, "slot array: W slots, no lock", ha="center", fontsize=7)
    x = 58.0
    for text, width in (("0", 6), ("1", 6), ("...", 6), ("id mod W", 12), ("...", 6), ("W - 1", 8)):
        ax.add_patch(Rectangle((x, 26), width, 5.5, linewidth=0.7, edgecolor="black",
                               facecolor=CHANGED if text == "id mod W" else "#FFFFFF"))
        ax.text(x + width / 2, 28.75, text, ha="center", va="center", fontsize=6.3)
        x += width
    arrow(ax, 49.8, 28.75, 57.5, 28.75, "->")
    arrow(ax, 49.8, 18.75, 57.5, 27, "->")
    ax.text(53.5, 30, "Commit", ha="center", fontsize=6.3)

    ax.plot([76, 58], [26, 21.5], color="black", linewidth=0.5, linestyle=":")
    ax.plot([88, 102], [26, 21.5], color="black", linewidth=0.5, linestyle=":")
    ax.add_patch(Rectangle((58, 15.5), 22, 6, linewidth=0.7, edgecolor="black", facecolor=CHANGED))
    ax.text(69, 18.5, "state (one word)\nnumber << 1 | used", ha="center", va="center", fontsize=6.3)
    ax.add_patch(Rectangle((80, 15.5), 22, 6, linewidth=0.7, edgecolor="black", facecolor="#FFFFFF"))
    ax.text(91, 18.5, "tag (one word)\ncommitment hash", ha="center", va="center", fontsize=6.3)

    ax.text(1, 9.5, "Commit(id):  store the tag, then store state = (id, unused). The nonces are derived from id and are not stored.",
            fontsize=6.5, va="center")
    ax.text(1, 5.5, "Sign(id):  compare the tag, then CAS state from (id, unused) to (id, used). "
            "Of the calls that present the same commitment, one succeeds.", fontsize=6.5, va="center")
    ax.text(1, 1.5, "A slot is reused by number id + W. The state of the old number never comes back, "
            "so the CAS of a late Sign fails.", fontsize=6.5, va="center")
    fig.savefig(OUT / "slots.png")
    plt.close(fig)


def lock_kinds(summary: list[dict]) -> None:
    fig, (ax, bx, cx) = plt.subplots(1, 3, figsize=(6.5, 2.25))
    threads = [1, 2, 4, 8]
    for lock, label, color in LOCKS:
        ax.plot(range(len(threads)), [float(one(summary, experiment="table", variant="single", lock=lock,
                                                  threads=t)["rate"]) / 1e6 for t in threads],
                color=color, marker="o")
    ax.set_yscale("log")
    ax.set_yticks([2, 5, 10, 20, 30], ["2", "5", "10", "20", "30"])
    ax.minorticks_off()
    ax.set_xticks(range(len(threads)), threads)
    ax.set_xlabel("threads")
    ax.set_ylabel("pairs per second (millions)")
    ax.set_title("(a) table only, one lock")

    layouts = [("single", "one lock"), ("striped", "64 locks,\npadded"), ("striped-packed", "64 locks,\nadjacent")]
    for i, (lock, label, color) in enumerate(l for l in LOCKS if l[0] in ("mutex", "ttas")):
        cells = [one(summary, experiment="table", variant=v, lock=lock, threads=8) for v, _ in layouts]
        bx.bar([x + (i - 0.5) * 0.36 for x in range(len(layouts))], [float(r["rate"]) / 1e6 for r in cells],
               yerr=[float(r["rate_half"]) / 1e6 for r in cells], width=0.36, color=color, capsize=2)
    bx.set_xticks(range(len(layouts)), [l[1] for l in layouts])
    bx.grid(axis="x", visible=False)
    bx.set_ylabel("pairs per second (millions)")
    bx.set_title("(b) table only, 8 threads")

    work = [0, 1_000, 10_000, 100_000]
    for i, (lock, label, color) in enumerate(LOCKS):
        cx.bar([x + (i - 1.5) * 0.2 for x in range(len(work))],
               [float(one(summary, experiment="work", variant="single", lock=lock, work_ns=w, threads=8)["speedup"])
                for w in work], width=0.2, color=color)
    cx.axhline(8, color="black", linestyle=":", linewidth=0.7)
    cx.set_xticks(range(len(work)), ["0", "1 µs", "10 µs", "100 µs"])
    cx.grid(axis="x", visible=False)
    cx.set_xlabel("work between the two operations")
    cx.set_ylabel("speedup at 8 threads")
    cx.set_title("(c) table and unshared work")

    fig.legend(handles=[Patch(facecolor=color, label=label) for _, label, color in LOCKS], loc="upper center",
               ncols=4, columnspacing=1.2, handlelength=1.2)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(OUT / "lockkinds.png")
    plt.close(fig)


def collection(summary: list[dict]) -> None:
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(6.4, 2.0))
    threads = [1, 2, 4, 8, 12, 16]
    fine = [one(summary, experiment="fast", variant="fine", threads=t) for t in threads]
    ax.plot(threads, threads, color="black", linestyle=":", linewidth=0.7, label="CPUs given")
    used, = ax.plot(threads, [float(r["cpus_used"]) for r in fine], color=BLUE, marker="o", label="CPUs used")
    ax.set_xticks(threads)
    ax.set_xlabel("threads (one per core)")
    ax.set_ylabel("CPUs")
    ax.set_ylim(0, 21)
    right = ax.twinx()
    cycles, = right.plot(threads, [float(r["gc_per_s"]) for r in fine], color=ORANGE, marker="^",
                         label="collections per second")
    right.set_ylabel("collections per second")
    right.set_ylim(0, 520)
    right.grid(visible=False)
    ax.legend(handles=[ax.lines[0], used, cycles], loc="upper left")
    ax.set_title("(a) lock on nonce table only")

    settings = [("", "default", GREY), ("400", "GOGC\n400", BLUE), ("1600", "GOGC\n1600", GREEN), ("off", "off", ORANGE)]
    for i, (gogc, label, color) in enumerate(settings):
        row = one(summary, experiment="gc", gogc=gogc, threads=16, first_cpu=0, competitors=0)
        rate, half = float(row["rate"]) / 1e3, float(row["rate_half"]) / 1e3
        bx.bar(i, rate, yerr=half, color=color, capsize=2)
        bx.text(i, rate + half, f"{rate:.1f}", ha="center", va="bottom", fontsize=6)
    bx.set_xticks(range(len(settings)), [s[1] for s in settings])
    bx.grid(axis="x", visible=False)
    bx.set_xlabel("collector setting")
    bx.margins(y=0.1)
    bx.set_ylabel("signatures per second (thousands)")
    bx.set_title("(b) the same structure, 16 threads")
    fig.tight_layout()
    fig.savefig(OUT / "collection.png")
    plt.close(fig)


def slot_rates(summary: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(4.4, 1.9))
    threads = [1, 2, 4, 8, 12, 16]
    series = [("single", "mutex", "map, one lock", GREY, "s"), ("striped", "mutex", "map, 64 locks", BLUE, "o"),
              ("slots-counter", "", "slot array, shared counter", GREEN, "v"),
              ("slots", "", "slot array, numbers in blocks of 64", ORANGE, "^")]
    for variant, lock, label, color, marker in series:
        points = [one(summary, experiment="slots", variant=variant, lock=lock, threads=t) for t in threads]
        ax.errorbar(threads, [float(r["rate"]) / 1e6 for r in points],
                    yerr=[float(r["rate_half"]) / 1e6 for r in points], label=label, color=color, marker=marker,
                    capsize=2)
    ax.set_xticks(threads)
    ax.set_ylim(bottom=0)
    ax.set_xlabel("threads (one per core)")
    ax.set_ylabel("pairs per second (millions)")
    ax.legend(loc="center left", bbox_to_anchor=(1.0, 0.5))
    fig.savefig(OUT / "slotrates.png")
    plt.close(fig)


def scaling(summary: list[dict]) -> None:
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(6.4, 2.5), gridspec_kw={"width_ratios": [1, 1]})
    series = [("coarse", "one global lock (original)", GREY, "s"), ("fine", "lock on nonce table only", BLUE, "o"),
              ("fast", "fastfrost (this work)", ORANGE, "^")]
    threads = [1, 2, 4, 8, 12, 16]
    for variant, label, color, marker in series:
        points = [one(summary, experiment="fast", variant=variant, threads=t) for t in threads]
        ax.errorbar(threads, [float(r["rate"]) / 1e3 for r in points],
                    yerr=[float(r["rate_half"]) / 1e3 for r in points], label=label, color=color, marker=marker,
                    capsize=2)
        if variant != "coarse":
            base = float(points[0]["rate"]) / 1e3
            ax.plot(threads, [base * t for t in threads], color=color, linestyle=":", linewidth=0.7)
    ax.set_xticks(threads)
    ax.set_xlabel("threads (one per core)")
    ax.set_ylabel("signatures per second (thousands)")
    ax.legend(loc="upper left")
    ax.set_title("(a) one signer")

    steps = [("coarse", "global lock\n(original)", GREY), ("fine", "nonce table\nlock", BLUE),
             ("fast-locked", "no heap, new\narithmetic", GREEN), ("fast", "lock-free\nmark", ORANGE)]
    previous = None
    for i, (variant, label, color) in enumerate(steps):
        row = one(summary, experiment="fast", variant=variant, threads=16)
        rate, half = float(row["rate"]) / 1e3, float(row["rate_half"]) / 1e3
        bx.bar(i, rate, yerr=half, color=color, capsize=2)
        text = f"{rate:.1f}" if previous is None else f"{rate:.1f}\n×{rate / previous:.2f}"
        bx.text(i, rate + half + 3, text, ha="center", va="bottom", fontsize=6.5)
        previous = rate
    bx.set_ylim(0, 330)
    bx.set_xticks(range(len(steps)), [s[1] for s in steps], fontsize=6.3)
    bx.grid(axis="x", visible=False)
    bx.set_title("(b) 16 threads, one change at a time")
    fig.tight_layout()
    fig.savefig(OUT / "scaling.png")
    plt.close(fig)


def service(limits: list[dict], earlier: list[dict]) -> None:
    fig, axes = plt.subplots(1, 4, figsize=(6.6, 2.3))
    cpus = [1, 2, 4]
    signer = [("one global lock", earlier, "base-coarse", GREY, "s"), ("fine", limits, "base-fine", BLUE, "o"),
              ("fast", limits, "base-fast", ORANGE, "^")]
    for label, table, stage, color, marker in signer:
        points = [one(table, stage=stage, cpus=c, layout="one") for c in cpus]
        axes[0].errorbar(cpus, [float(r["sustained_mean"]) / 1e3 for r in points],
                         yerr=[float(r["sustained_ci95"]) / 1e3 for r in points], label=label, color=color,
                         marker=marker, capsize=2)
    axes[0].set_xticks(cpus)
    axes[0].set_xlabel("signer CPUs")
    axes[0].legend(loc="upper left", handlelength=1.4, fontsize=6, borderaxespad=0.2)
    axes[0].set_title("(a) one signer process,\n(2, 2) signatures")

    modes = [("coarse", GREY), ("fine", BLUE), ("fast-signer", GREEN), ("fast", ORANGE)]
    stages = [("onecoord", "(b) one coordinator,\n(2, 2) signatures"), ("coord", "(c) one coordinator,\n(3, 5) signatures"),
              ("front", "(d) one front server,\n(3, 5) handshakes")]
    for ax, (stage, title) in zip(axes[1:], stages):
        for i, (mode, color) in enumerate(modes):
            row = one(limits, stage=f"{stage}-{mode}")
            rate, half = float(row["sustained_mean"]) / 1e3, float(row["sustained_ci95"]) / 1e3
            ax.bar(i, rate, yerr=half, color=color, capsize=2)
            ax.text(i, rate + half, f"{rate:.1f}", ha="center", va="bottom", fontsize=6)
        ax.set_xticks(range(len(modes)), [m[0] for m in modes], rotation=30, ha="right", rotation_mode="anchor")
        ax.set_title(title)
        ax.grid(axis="x", visible=False)
        ax.margins(y=0.12)
    axes[0].set_ylabel("sustained rate per second (thousands)")
    fig.tight_layout(w_pad=0.6)
    fig.savefig(OUT / "service.png")
    plt.close(fig)


def placement(table: list[dict]) -> None:
    """Connection time by user location: one key server against the split key (quic-go)."""
    fig, ax = plt.subplots(figsize=(4.6, 1.55))
    names = {"Canada Central": "Canada", "East US": "East US", "West US 2": "West US", "North Europe": "N. Europe",
             "France Central": "France", "Germany West Central": "Germany", "Japan East": "Japan",
             "Korea Central": "Korea", "Southeast Asia": "SE Asia"}
    series = [("일반 서버", "ed25519", "key in one region (Canada)", GREY),
              ("쪼갬 t=3", "frost-pre", "key split, 3 of 9 signers (FROST)", BLUE)]
    cells = {label: {r["사용자 위치"]: float(r["연결 시간 중앙값(ms)"]) for r in table
                     if r["구현체"] == "quic-go" and r["구성"] == kind and r["서명 방식"] == scheme}
             for kind, scheme, label, _ in series}
    order = sorted(names, key=lambda place: cells[series[0][2]][place])
    for i, (_, _, label, color) in enumerate(series):
        if set(cells[label]) != set(names):
            raise SystemExit(f"expected nine user locations for {label}")
        values = [cells[label][place] for place in order]
        ax.bar([x + (i - 0.5) * 0.38 for x in range(len(order))], values, width=0.38, color=color,
               label=f"{label}, mean {sum(values) / len(values):.1f} ms")
    ax.set_xticks(range(len(order)), [names[place] for place in order], rotation=30, ha="right", rotation_mode="anchor")
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("connection time (ms)")
    ax.legend(loc="center left", bbox_to_anchor=(1.0, 0.5))
    fig.savefig(OUT / "placement.png")
    plt.close(fig)


def latency(cells: list[dict]) -> None:
    """Handshake time against the arrival rate; hollow markers are rates that were not sustained."""
    fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.3), sharex=True, sharey=True)
    modes = [("coarse", GREY, "s"), ("fine", BLUE, "o"), ("fast-signer", GREEN, "v"), ("fast", ORANGE, "^")]
    for ax, (column, title) in zip(axes, (("request_p50", "(a) median"), ("request_p99", "(b) 99th percentile"))):
        for mode, color, marker in modes:
            points = sorted((float(r["rate"]) / 1e3, float(r[column]), r["sustained"] == "True")
                            for r in cells if r["stage"] == f"front-{mode}")
            ax.plot([p[0] for p in points], [p[1] for p in points], color=color, linewidth=0.6)
            held = [p for p in points if p[2]]
            lost = [p for p in points if not p[2]]
            ax.plot([p[0] for p in held], [p[1] for p in held], color=color, marker=marker, markersize=3,
                    linestyle="none", label=mode)
            ax.plot([p[0] for p in lost], [p[1] for p in lost], color=color, marker=marker, markersize=3,
                    linestyle="none", markerfacecolor="white", markeredgewidth=0.6)
        ax.set_yscale("log")
        ax.set_yticks([20, 50, 100, 1000, 10000], ["20", "50", "100", "1,000", "10,000"])
        ax.minorticks_off()
        ax.set_xlabel("handshakes offered per second (thousands)")
        ax.set_title(title)
    axes[0].set_ylabel("handshake time (ms)")
    axes[0].legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(OUT / "latency.png")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    summary = rows(ROOT / "experiments" / "lock-probe" / "results-16core" / "summary.csv")
    limits = rows(ROOT / "results" / "2026-12-09-frost-fast" / "limits-summary.csv")
    earlier = rows(ROOT / "results" / "2026-12-09-frost-lock" / "limits-summary.csv")
    placement(rows(ROOT / "results" / "geo" / "E1" / "table.csv"))
    system()
    structures()
    slots()
    lock_kinds(summary)
    collection(summary)
    slot_rates(summary)
    scaling(summary)
    service(limits, earlier)
    latency(rows(ROOT / "results" / "2026-12-09-frost-fast" / "rate-cells.csv"))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Draws the figures of the course report from the measurement summaries.

usage: figures.py

Reads experiments/lock-probe/results-16core/summary.csv and
results/2026-12-09-frost-fast/limits-summary.csv, and writes PNG files to
report/figures/.
"""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "report" / "figures"
BLUE, ORANGE, GREEN, PINK, GREY = "#0072B2", "#D55E00", "#009E73", "#CC79A7", "#7F7F7F"

plt.rcParams.update({
    "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8, "legend.fontsize": 7,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.linewidth": 0.6, "lines.linewidth": 1.2,
    "lines.markersize": 4, "axes.grid": True, "grid.linewidth": 0.3, "grid.alpha": 0.6,
    "legend.frameon": False, "savefig.bbox": "tight", "savefig.pad_inches": 0.03, "savefig.dpi": 300,
})


def rows(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def system() -> None:
    fig, ax = plt.subplots(figsize=(6.2, 1.9))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 30)
    ax.axis("off")

    def box(x, y, w, h, text, color="#F2F2F2"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3", linewidth=0.7, edgecolor="black",
                                    facecolor=color))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=7)

    def arrow(x1, y1, x2, y2, text="", dy=1.3):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="<->", mutation_scale=7, linewidth=0.7))
        if text:
            ax.text((x1 + x2) / 2, (y1 + y2) / 2 + dy, text, ha="center", va="bottom", fontsize=6.5)

    box(1, 10, 12, 10, "client")
    box(27, 4, 26, 22, "", "#FFFFFF")
    ax.text(40, 23.2, "front server (one process)", ha="center", va="center", fontsize=7)
    box(29, 13, 22, 7, "QUIC / TLS 1.3")
    box(29, 5.5, 22, 6, "coordinator\ncombines t shares", "#FCE5CD")
    for i, y in enumerate((21, 12, 3)):
        box(72, y, 26, 6.5, ("signer 1", "signer 2", "signer n")[i] + ": key share\nnonce table", "#FCE5CD")
    arrow(13.5, 15, 26.5, 15, "handshake")
    for y in (24.2, 15.2, 6.2):
        arrow(51.8, 8.5, 71.5, y, "")
    ax.text(61.5, 19.5, "commitments,\nmessage", ha="center", va="center", fontsize=6.5)
    ax.text(61.5, 3.2, "signature shares", ha="center", va="center", fontsize=6.5)
    fig.savefig(OUT / "system.png")
    plt.close(fig)


def scaling(summary: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(3.6, 2.5))
    series = [("coarse", "one global lock (original)", GREY, "s"), ("fine", "lock on nonce table only", BLUE, "o"),
              ("fast", "fastfrost (this work)", ORANGE, "^")]
    threads = [1, 2, 4, 8, 12, 16]
    for variant, label, color, marker in series:
        points = {int(r["threads"]): r for r in summary if r["experiment"] == "fast" and r["variant"] == variant}
        ax.errorbar(threads, [float(points[t]["rate"]) / 1e3 for t in threads],
                    yerr=[float(points[t]["rate_half"]) / 1e3 for t in threads], label=label, color=color,
                    marker=marker, capsize=2)
        if variant != "coarse":
            base = float(points[1]["rate"]) / 1e3
            ax.plot(threads, [base * t for t in threads], color=color, linestyle=":", linewidth=0.7)
    ax.set_xticks(threads)
    ax.set_xlabel("threads (one per core)")
    ax.set_ylabel("signatures per second (thousands)")
    ax.legend(loc="upper left")
    fig.savefig(OUT / "scaling.png")
    plt.close(fig)


def lock_kinds(summary: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(3.4, 1.9))
    locks = [("mutex", "sync.Mutex", BLUE), ("tas", "TAS", ORANGE), ("ttas", "TTAS", GREEN), ("backoff", "Backoff", PINK)]
    work = [0, 1_000, 10_000, 100_000]
    for i, (lock, label, color) in enumerate(locks):
        values = []
        for w in work:
            row = next(r for r in summary if r["experiment"] == "work" and r["variant"] == "single"
                       and r["lock"] == lock and int(r["work_ns"]) == w and int(r["threads"]) == 8)
            values.append(float(row["speedup"]))
        ax.bar([x + (i - 1.5) * 0.2 for x in range(len(work))], values, width=0.2, label=label, color=color)
    ax.axhline(8, color="black", linestyle=":", linewidth=0.7)
    ax.set_xticks(range(len(work)), ["0", "1 us", "10 us", "100 us"])
    ax.set_xlabel("work between the two table operations")
    ax.set_ylabel("speedup at 8 threads")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncols=4, columnspacing=1.0, handlelength=1.2)
    fig.savefig(OUT / "lockkinds.png")
    plt.close(fig)


def service(limits: list[dict]) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(6.4, 2.3))
    modes = [("coarse", "coarse", GREY), ("fine", "fine", BLUE), ("fast-signer", "fast-signer", GREEN),
             ("fast", "fast", ORANGE)]
    stages = [("onecoord", "(a) FROST (2, 2) signatures,\none coordinator process"),
              ("coord", "(b) FROST (3, 5) signatures,\none coordinator process"),
              ("front", "(c) FROST (3, 5) handshakes,\none front server")]
    for ax, (stage, title) in zip(axes, stages):
        for i, (mode, label, color) in enumerate(modes):
            row = next(r for r in limits if r["stage"] == f"{stage}-{mode}")
            ax.bar(i, float(row["sustained_mean"]) / 1e3, yerr=float(row["sustained_ci95"]) / 1e3, color=color,
                   capsize=2, label=label)
            top = (float(row["sustained_mean"]) + float(row["sustained_ci95"])) / 1e3
            ax.text(i, top, f"{float(row['sustained_mean']) / 1e3:.1f}", ha="center", va="bottom", fontsize=6)
        ax.set_xticks(range(len(modes)), [m[1] for m in modes], rotation=20)
        ax.set_title(title)
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("sustained rate per second (thousands)")
    fig.tight_layout()
    fig.savefig(OUT / "service.png")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    summary = rows(ROOT / "experiments" / "lock-probe" / "results-16core" / "summary.csv")
    limits = rows(ROOT / "results" / "2026-12-09-frost-fast" / "limits-summary.csv")
    system()
    scaling(summary)
    lock_kinds(summary)
    service(limits)


if __name__ == "__main__":
    main()

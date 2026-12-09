#!/usr/bin/env bash
# Measurements of 2026-12-09 on the scope of the lock around the frost
# library (harness/run_bench_procs.py --frost-lock). Every stage is measured
# with the process-wide lock (coarse) and without it (fine).
#
# base       signature rate one FROST (2, 2) signer sustains as one process
#            with 1, 2 and 4 CPUs; with the coarse lock also as one process
#            per CPU that every coordinator uses. Eight coordinator processes.
# onecoord   the same signers as four processes each, behind one coordinator
#            process with eight cores: the rate one coordinator sustains.
# coord      signature rate of FROST (3, 5) under the fastest policy with one
#            coordinator process. Signers have two CPUs: two processes, and
#            with the fine lock also one process.
# front      the same as handshake rates behind a quic-go front server.
#
# usage: locks.sh BIN_DIR RESULTS_ROOT KEYS_DIR COMMIT [RUN ...]
# Run from the directory that holds harness/. A run is named runN; N seeds
# the first rate of every search. Cells that already have a meta.json are
# skipped, so the script can be restarted.
#
# CPUs are those of a 16-core host whose CPU k and k + 16 share a core, laid
# out as in scaling.sh.
set -u
BIN=${1:?binary directory}
ROOT=${2:?results root}
KEYS=${3:?keys directory}
COMMIT=${4:?commit}
shift 4
RUNS=${*:-run1 run2 run3 run4 run5}
COORDS="8,24;9,25;10,26;11,27;12,28;13,29;14,30;15,31"
PAIR="0,1,2,3;4,5,6,7"
FIVE="0,1;2,3;4,5;6,7;8,9"
TWO="--config frost:2:2:pre --commit-pool 1024 --signer-groups $PAIR"
REGIONS="--config frost:3:5:pre --delays 5/5/20/20/80 --commit-pool 4096 --commit-batch 512 --signer-groups $FIVE"

for run in $RUNS; do
  D="$ROOT/2026-12-09-frost-lock/$run"
  limit() {
    python3 harness/run_bench_procs.py limit "$@" --bin "$BIN" --out "$D" --keys "$KEYS" --commit "$COMMIT" \
      --seed "${run#run}" --tolerance 0.04
  }
  for lock in coarse fine; do
    echo "== $run $lock $(date +%T)"
    base() { limit --stage "base-$lock" --frost-lock "$lock" $TWO --coord-cpus "$COORDS" "$@"; }
    if [ "$lock" = coarse ]; then
      base --cores 1,2,4 --start-rate 6000 --absolute-start
      base --cores 4 --start-rate 5000 --layout routed
    else
      base --cores 1,2,4 --start-rate 6000
    fi

    limit --stage "onecoord-$lock" --frost-lock "$lock" $TWO --coord-cpus "8-15,24-31" --cores 4 --layout routed \
      --start-rate 10000 --absolute-start

    coord() {
      limit --stage "coord-$lock" --frost-lock "$lock" $REGIONS --coord-cpus "10-15,26-31" --policy fastest \
        --cores 2 --start-rate 3000 "$@"
    }
    coord --layout routed
    [ "$lock" = fine ] && coord

    front() {
      limit --stage "front-$lock" --frost-lock "$lock" $REGIONS --front --server-cpus "10-12,26-28" \
        --client-cpus "13-15,29-31" --policy fastest --cores 2 --start-rate 1500 "$@"
    }
    front --layout routed
    [ "$lock" = fine ] && front
  done
done
echo "== locks finished $(date +%T)"

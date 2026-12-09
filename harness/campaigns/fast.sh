#!/usr/bin/env bash
# Measurements of 2026-12-09 on the fastfrost signer and on coordinators that
# take the group commitment from the signers (harness/run_bench_procs.py
# --frost-impl). Four modes:
#
# coarse       the frost library behind one process-wide lock, the state
#              before 2026-12-09. Signers that have several CPUs run one
#              process per CPU.
# fine         the patched library, no outer lock. One process per signer.
# fast-signer  fastfrost signers, coordinators as in fine.
# fast         fastfrost signers, and coordinators that build the signature
#              from the group commitment the signers report.
#
# base       signature rate one FROST (2, 2) signer sustains with 1, 2 and 4
#            CPUs. Eight coordinator processes.
# onecoord   the same signers with 4 CPUs behind one coordinator process with
#            eight cores.
# coord      signature rate of FROST (3, 5) under the fastest policy with one
#            coordinator process. Signers have two CPUs.
# front      the same as handshake rates behind a quic-go front server.
#
# usage: fast.sh BIN_DIR RESULTS_ROOT KEYS_DIR COMMIT [RUN ...]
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
  D="$ROOT/2026-12-09-frost-fast/$run"
  limit() {
    python3 harness/run_bench_procs.py limit "$@" --bin "$BIN" --out "$D" --keys "$KEYS" --commit "$COMMIT" \
      --seed "${run#run}" --tolerance 0.04
  }
  for mode in coarse fine fast-signer fast; do
    echo "== $run $mode $(date +%T)"
    case $mode in
      coarse) FLAGS="--frost-lock coarse --frost-impl library"; LAYOUT="--layout routed"; START=5000 ;;
      fine) FLAGS="--frost-lock fine --frost-impl library"; LAYOUT=""; START=6000 ;;
      *) FLAGS="--frost-lock fine --frost-impl $mode"; LAYOUT=""; START=9000 ;;
    esac

    base() { limit --stage "base-$mode" $FLAGS $TWO --coord-cpus "$COORDS" "$@"; }
    case $mode in
      coarse) base --cores 1 --start-rate 6000 ;;
      fine | fast) base --cores 1,2,4 --start-rate $START ;;
    esac

    limit --stage "onecoord-$mode" $FLAGS $TWO $LAYOUT --coord-cpus "8-15,24-31" --cores 4 --start-rate $START

    limit --stage "coord-$mode" $FLAGS $REGIONS $LAYOUT --coord-cpus "10-15,26-31" --policy fastest --cores 2 \
      --start-rate $((START / 2))

    limit --stage "front-$mode" $FLAGS $REGIONS $LAYOUT --front --server-cpus "10-12,26-28" \
      --client-cpus "13-15,29-31" --policy fastest --cores 2 --start-rate $((START / 4))
  done
done
echo "== fast finished $(date +%T)"

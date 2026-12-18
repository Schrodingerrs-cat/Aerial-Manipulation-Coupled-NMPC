#!/bin/bash
# PC evaluation chain, 2026-12-09: wait for the running retrained-hybrid batch, rerun its 6 conditions cut by the wall-clock guard on Turing, then evaluate R32. One batch at a time so the PC is not overloaded (21 workers on 24 cores).
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
PY=/home/pinaka/arm_optimal/venv_am3/bin/python
B=results/am3_write/bench
HYB=NDAL:results/am3_rl/2026-12-08_1737_L9W22_nofs_mo_joint_k10_fromL9W22_s0/model_final.zip
R32=results/am3_rl/2026-12-08_2038_R32_nofs_k10_measobs_lab_fromR21_s0/model_final.zip

run() {   # run <ctrl> <name> <conditions...>
  ctrl=$1; name=$2; shift 2
  for c in "$@"; do echo $c; done | xargs -P 7 -I{} bash -c 'c={}; if [ $c = nominal ]; then a=""; l=lab; else a="--case $c"; l=lab_$c; fi; '"$PY"' scripts/am3_write_bench.py '"$ctrl"' --noise lab --procs 3 --fsense mo_joint_k10 $a --name '"$name"' > '"$B"'/'"$name"'_${l}.pc.log 2>&1'
}

while pgrep -f "am3_write_bench[.]py NDAL" >/dev/null; do sleep 60; done
echo "$(date +%H:%M) hybrid first batch done; rerunning 6 conditions"
run $HYB 2026-12-08_2242_nofs_HYBr gust_y kf85 kf90 motor_lag3 payload100g payload200g
echo "$(date +%H:%M) hybrid done: $(ls $B/2026-12-08_2242_nofs_HYBr*.json | wc -l) of 20"
run $R32 2026-12-08_2302_nofs_R32 nominal payload100g payload200g motor_slow motor_lag15 motor_lag3 kf90 kf85 damping3x gust_y wind_sine wall_soft wall_stiff wall_slippery wall_grippy approach_fast combo wall_k02 wall_k6 wall_k10
echo "$(date +%H:%M) R32 done: $(ls $B/2026-12-08_2302_nofs_R32*.json | wc -l) of 20"

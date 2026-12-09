#!/usr/bin/env bash
# second local part of the sensorless table (same settings and name stamp as am3_sensorless_table_local.sh): NDF, NDAWF, L9W22 x 20 conditions x 15 runs
cd /home/pinaka/arm_optimal/Aerial-Manipulation-Coupled-NMPC/Code
export ACADOS_SOURCE_DIR=$PWD/third_party/acados LD_LIBRARY_PATH=$PWD/third_party/acados/lib OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONPATH=.:scripts
RL=results/am3_rl
CASES="nominal payload100g payload200g motor_slow motor_lag15 motor_lag3 kf90 kf85 damping3x gust_y wind_sine wall_soft wall_stiff wall_slippery wall_grippy approach_fast combo wall_k02 wall_k6 wall_k10"
for spec in "L9W22|NDFL:$RL/2026-11-23_1827_L9W_lag22_lab_fromL9W_s0/model_final.zip|" "NDF|NDF:0.5,f|" "NDAWF|NDAW|--force 0.6"; do
  IFS='|' read n ctrl x <<< "$spec"; for c in $CASES; do f=results/am3_write/bench/2026-12-08_1838_nofs_${n}_lab$([ $c = nominal ] || echo _$c).json; [ -f $f ] || echo "$n $ctrl $c $x" | sed 's/ *$//'; done   # no trailing blank (xargs -L would join lines); finished conditions are skipped
done | tee /dev/stderr | xargs -P 3 -L 1 bash -c 'n=$0; ctrl=$1; c=$2; shift 2; T=2026-12-08_1838; if [ $c = nominal ]; then a=""; l=${T}_nofs_${n}_lab; else a="--case $c"; l=${T}_nofs_${n}_lab_$c; fi; /home/pinaka/arm_optimal/venv_am3/bin/python scripts/am3_write_bench.py "$ctrl" --noise lab --procs 7 --fsense mo_joint_k10 $a "$@" --name ${T}_nofs_$n > results/am3_write/bench/$l.log 2>&1'
echo "local table 2 finished $(date)"

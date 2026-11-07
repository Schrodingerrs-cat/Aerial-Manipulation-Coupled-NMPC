#!/bin/bash
# Audit gates E3/E4 (2026-11-06): run the existing independent check scripts on an Intel node and archive their output and exit codes.  A script file is not evidence; its logged result is.
#SBATCH --job-name=ocrl_e34
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=06:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
hostname; lscpu | grep "Model name"; date -Is
mkdir -p results/audit_e34
for s in am3_check_pred am3_check_rollout am3_check_parity am3_check_task am3_check_eval am3_feasibility; do
  echo "#### $s start $(date -Is)"; sha256sum scripts/$s.py
  python scripts/$s.py > results/audit_e34/$s.out 2>&1; rc=$?; echo "#### $s exit $rc"; grep -v -i "warn\|acados\|OCP\|reuse" results/audit_e34/$s.out | tail -40
done
date -Is

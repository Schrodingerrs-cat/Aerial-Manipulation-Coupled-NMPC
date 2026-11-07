#!/bin/bash
# Audit gates E3/E4 (2026-11-06): run the existing independent check scripts on an Intel node and archive their output and exit codes.  A script file is not evidence; its logged result is.
#SBATCH --job-name=ocrl_tim
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --exclusive
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=06:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
hostname; lscpu | grep "Model name"; date -Is
mkdir -p results/audit_e34
echo "#### am3_timing start $(date -Is)"; sha256sum scripts/am3_timing.py; python scripts/am3_timing.py > results/audit_e34/am3_timing.out 2>&1; echo "#### am3_timing exit $?"; grep -v -i "warn|acados|OCP|reuse" results/audit_e34/am3_timing.out | tail -40
date -Is

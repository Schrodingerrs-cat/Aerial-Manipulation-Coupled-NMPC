#!/bin/bash
# Task-aware time-varying correction oracle (full episodes, 3 noise seeds).  Usage: IDS=a,b,c TAG=x sbatch scripts/turing/e10_oracle2.sbatch
#SBATCH --job-name=ocrl_e10
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=48G
#SBATCH --time=10:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
sha256sum scripts/am3_e10_oracle2.py ocrl/am3_ctrl_corr.py ocrl/am3_nmpc.py ocrl/am3_pred.py config/am3_acceptance_v2.json
python scripts/am3_e10_oracle2.py $TAG $IDS --workers 16 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"

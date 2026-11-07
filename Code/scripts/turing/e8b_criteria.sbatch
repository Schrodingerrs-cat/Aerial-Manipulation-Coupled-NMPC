#!/bin/bash
#SBATCH --job-name=ocrl_e8b
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=5
#SBATCH --mem=48G
#SBATCH --time=01:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
sha256sum scripts/am3_e8b_criteria.py ocrl/am3_ctrl_corr.py ocrl/am3_nmpc.py
python scripts/am3_e8b_criteria.py 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"

#!/bin/bash
#SBATCH --job-name=ocrl_rgrid
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=16
#SBATCH --mem=32G
#SBATCH --time=03:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python scripts/am3_reward_grid.py --workers 16 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"

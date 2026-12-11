#!/bin/bash
#SBATCH --job-name=ocrl_e22
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:20:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1
python scripts/am3_e22_curved_wall_check.py 2>&1 | grep -v -i -E "warn|acados|OCP|reuse"

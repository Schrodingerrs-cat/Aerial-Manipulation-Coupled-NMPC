#!/bin/bash
#SBATCH --job-name=ocrl_e6
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:20:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1
sha256sum scripts/am3_e6_projection.py ocrl/am3_plant.py
python scripts/am3_e6_projection.py 2>&1 | grep -v -i "warn\|acados\|OCP\|reuse"

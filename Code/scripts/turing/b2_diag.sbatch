#!/bin/bash
#SBATCH --nodes=1
#SBATCH --constraint=Intel
#SBATCH --cpus-per-task=6
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=%x_%j.log
source ~/miniconda3/etc/profile.d/conda.sh; conda activate ocrl; cd ~/project_OCRL/Code
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python scripts/am3_b2_diag.py results/am3_biasB/b1_v2/model.npz $IDS 2>&1 | grep -v -i -E "acados|OCP|reuse|warn"
